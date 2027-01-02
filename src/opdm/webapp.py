"""Loopback-only local browser interface for ATHENA."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import parse_qs, urlparse

from opdm.archive.query import get_stats, search_memories
from opdm.archive.review import list_review_queue, review_memory
from opdm.archive.revisions import revise_memory, list_potential_conflicts
from uuid import uuid4
from opdm.cognitive.report import build_report_from_database
from opdm.ingestion.common import ingest_file, IngestionBatch, commit_candidates_to_archive
from opdm.interview.engine import (
    new_session as new_interview_session,
    get_progress,
    select_next_question,
    record_answer,
    update_dimension,
    load_session as load_interview_session,
    save_session as save_interview_session,
    STATUSES,
)
from opdm.thinking_partner.context import load_approved_records
from opdm.thinking_partner.provider import ask_with_provider
from opdm.thinking_partner.openai_compatible import OpenAICompatibleProvider
from opdm.thinking_partner.session import (
    append_turn, create_session, history_for_prompt, load_session, save_session,
)

_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ATHENA — Personal Intelligence</title>
<style>
:root{font-family:system-ui,-apple-system,sans-serif;color:#172033;background:#f4f6fa}
body{max-width:900px;margin:32px auto;padding:0 18px}
header{margin-bottom:24px}h1{margin-bottom:4px}small,.muted{color:#667085}
.card{background:#fff;border:1px solid #e3e7ef;border-radius:14px;padding:18px;margin:16px 0}
input,textarea,button,select{font:inherit}input[type=search],textarea,select{box-sizing:border-box;width:100%;padding:12px;border:1px solid #cbd2df;border-radius:8px;margin:8px 0}
textarea{min-height:90px}button{background:#253b68;color:#fff;border:0;border-radius:8px;padding:10px 16px;cursor:pointer}
button:disabled{opacity:.5}.result{white-space:pre-wrap;overflow-wrap:anywhere;background:#f7f8fb;padding:12px;border-radius:8px;margin-top:12px}
.row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.warning{color:#9a3412}.stats{font-size:1.7rem;font-weight:650}
label{display:block;margin:10px 0}footer{margin:30px 0;color:#667085;font-size:.9rem}
</style>
</head>
<body>
<header><h1>ATHENA</h1><div class="muted">Personal Intelligence · Local-first</div></header>
<section class="card"><h2>本地档案</h2><div id="stats" class="stats">正在读取…</div><div class="muted">只读取本机 SQLite 档案，不会上传。</div></section>
<section class="card"><h2>记忆搜索</h2><input id="query" type="search" placeholder="搜索已确认的个人记忆"><button id="search">搜索</button><div id="results" class="result" hidden></div></section>
<section class="card"><h2>潜在记忆冲突</h2><button id="load-conflicts">检查同类且时间重叠的记录</button><div id="conflicts" class="result" hidden></div><div class="muted">这里只提示可能需要人工比较的记录，不代表系统已判定它们互相矛盾。</div></section>\n<section class="card"><h2>记忆审核工作台</h2><select id="review-select" hidden></select><div id="review-queue" class="result">正在读取待审核记忆…</div><div id="review-controls" hidden><label>确认类型<select id="review-type"><option value="confirmed_fact">确认事实</option><option value="personal_opinion">确认本人观点</option></select></label><input id="review-reason" placeholder="审核原因（可选）"><label>创建修订版本（填写 JSON 字段变更，例如 {"content":"修订后的内容"}）<textarea id="review-changes" placeholder='{"content":"修订后的内容"}'></textarea></label><button id="review-revise">创建待审核修订版本</button><div class="row"><button id="review-confirm">确认</button><button id="review-clarify">需要澄清</button><button id="review-reject">拒绝</button></div></div><div id="review-status" class="muted"></div></section>\n<section class="card"><h2>人生访谈</h2><div id="interview-progress" class="muted">正在读取访谈进度…</div><button id="next-question">获取下一个问题</button><div id="interview-question" class="result" hidden></div>
<textarea id="interview-answer" placeholder="输入你的回答…"></textarea><label><input id="prompted" type="checkbox"> 这是在追问提示后给出的回答</label><button id="save-answer">保存为待审核候选</button><div id="interview-status" class="muted"></div></section>
<section class="card"><h2>数字痕迹导入预览</h2><select id="source-type"><option value="weibo">微博</option><option value="wechat_moments">微信朋友圈</option></select><input id="source-file" type="file" accept=".json,.jsonl,.ndjson"><label><input id="source-consent" type="checkbox"> 我确认有权处理所选文件中的内容</label><button id="preview-import">预览导入</button><button id="commit-import" hidden>将预览内容写入待审核档案</button><div id="import-preview" class="result" hidden></div></section>
<section class="card"><h2>个人认知报告</h2><button id="build-report">读取认知报告</button><div id="report" class="result" hidden></div></section>
<section class="card"><h2>AI 思考伙伴</h2><p class="muted">只检索已确认且当前有效的事实和本人观点。模型调用前需要明确授权。</p>
<textarea id="question" placeholder="输入你想讨论的问题…"></textarea>
<label><input id="consent" type="checkbox"> 我明确同意将本次问题、检索到的个人记忆片段及最近对话发送到已配置的模型服务。</label>
<div class="row"><button id="ask">发送问题</button><span id="chat-status" class="muted"></span></div>
<div id="answer" class="result" hidden></div></section>
<footer>本地服务仅绑定回环地址。请勿把此页面转发到公网或局域网。访谈、导入和聊天数据保存在本机指定文件或数据库中。</footer>
<script>
const $=id=>document.getElementById(id);
async function api(url,options){const r=await fetch(url,options);const data=await r.json();if(!r.ok)throw new Error(data.error||("HTTP "+r.status));return data}
async function loadStats(){try{const s=await api("/api/status");$("stats").textContent=s.total_memories+" 条记忆"}catch(e){$("stats").textContent="读取失败："+e.message}}
function selectedReview(){const rows=window.reviewRows||[];return rows.find(x=>x.memory_id===$("review-select").value)}
function renderSelectedReview(){const item=selectedReview();if(!item){$("review-queue").textContent="当前没有待审核记忆";return}$("review-queue").textContent=JSON.stringify(item,null,2);$("review-confirm").disabled=item.memory_type==="ai_observation";$("review-confirm").title=item.memory_type==="ai_observation"?"AI 观察不能直接确认为事实或观点":""}
$("load-conflicts").onclick=async()=>{try{const rows=await api("/api/conflicts");$("conflicts").hidden=false;$("conflicts").textContent=rows.length?JSON.stringify(rows,null,2):"没有发现同类别且已知时间范围重叠的记录"}catch(e){$("conflicts").hidden=false;$("conflicts").textContent=e.message}};\nasync function loadReviewQueue(){try{const rows=await api("/api/review-queue");window.reviewRows=rows;const select=$("review-select");select.innerHTML="";for(const item of rows){const option=document.createElement("option");option.value=item.memory_id;option.textContent=item.title+" · "+item.memory_id;select.appendChild(option)}select.hidden=!rows.length;$("review-controls").hidden=!rows.length;select.onchange=renderSelectedReview;if(rows.length)renderSelectedReview();else $("review-queue").textContent="当前没有待审核记忆"}catch(e){$("review-queue").textContent=e.message}}
async function decideReview(decision){const item=selectedReview();if(!item)return;try{const result=await api("/api/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({memory_id:item.memory_id,decision,expected_status:item.status,memory_type:decision==="confirm"?$("review-type").value:undefined,reason:$("review-reason").value})});$("review-status").textContent="已处理："+result.memory_id+" → "+result.status;loadReviewQueue();loadStats()}catch(e){$("review-status").textContent=e.message}}\n$("review-revise").onclick=async()=>{const item=selectedReview();if(!item)return;try{const changes=JSON.parse($("review-changes").value);const result=await api("/api/revise",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({memory_id:item.memory_id,expected_updated_at:item.updated_at,changes,reason:$("review-reason").value})});$("review-status").textContent="已创建修订候选："+result.new_memory_id;$("review-changes").value="";loadReviewQueue();loadStats()}catch(e){$("review-status").textContent=e.message}};\n$("review-confirm").onclick=()=>decideReview("confirm");$("review-clarify").onclick=()=>decideReview("clarify");$("review-reject").onclick=()=>decideReview("reject");
async function loadProgress(){try{const p=await api("/api/interview/progress");$("interview-progress").textContent="已完成 "+p.completed+" / "+p.total_dimensions+" 个维度；已提问 "+p.questions_asked+" 次"}catch(e){$("interview-progress").textContent=e.message}}
let currentQuestion=null;
$("search").onclick=async()=>{try{const q=$("query").value.trim();const rows=await api("/api/search?q="+encodeURIComponent(q));$("results").hidden=false;$("results").textContent=JSON.stringify(rows,null,2)}catch(e){$("results").hidden=false;$("results").textContent=e.message}};
$("next-question").onclick=async()=>{try{currentQuestion=await api("/api/interview/next");$("interview-question").hidden=false;$("interview-question").textContent=currentQuestion.question||"当前没有待提问维度";}catch(e){$("interview-status").textContent=e.message}};
$("save-answer").onclick=async()=>{if(!currentQuestion||!currentQuestion.question_id){$("interview-status").textContent="请先获取一个问题";return}
try{const result=await api("/api/interview/answer",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({dimension_id:currentQuestion.dimension_id,question_id:currentQuestion.question_id,answer:$("interview-answer").value,prompted:$("prompted").checked})});$("interview-status").textContent="已保存待审核候选："+result.candidate.candidate_id;$("interview-answer").value="";currentQuestion=null;loadProgress()}catch(e){$("interview-status").textContent=e.message}};
let pendingImport=null;
$("preview-import").onclick=async()=>{const f=$("source-file").files[0];if(!f){$("import-preview").hidden=false;$("import-preview").textContent="请先选择文件";return}
if(!$("source-consent").checked){$("import-preview").hidden=false;$("import-preview").textContent="请确认你有权处理该文件";return}
try{const content=await f.text();const result=await api("/api/ingest-preview",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({source_type:$("source-type").value,filename:f.name,content,authorization_confirmed:true})});pendingImport={source_type:$("source-type").value,filename:f.name,content,authorization_confirmed:true};$("import-preview").hidden=false;$("import-preview").textContent=JSON.stringify(result,null,2);$("commit-import").hidden=false}catch(e){$("import-preview").hidden=false;$("import-preview").textContent=e.message}};
$("commit-import").onclick=async()=>{if(!pendingImport)return;try{const result=await api("/api/ingest-commit",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...pendingImport,confirm_import_commit:true})});$("import-preview").textContent=JSON.stringify(result,null,2);$("commit-import").hidden=true;loadStats()}catch(e){$("import-preview").textContent=e.message}};
$("build-report").onclick=async()=>{try{const report=await api("/api/cognitive-report");$("report").hidden=false;$("report").textContent=JSON.stringify(report,null,2)}catch(e){$("report").hidden=false;$("report").textContent=e.message}};
$("ask").onclick=async()=>{const q=$("question").value.trim();if(!q){$("chat-status").textContent="请先输入问题";return}
$("ask").disabled=true;$("chat-status").textContent="处理中…";$("answer").hidden=true;
try{const result=await api("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:q,allow_model_processing:$("consent").checked})});
$("answer").hidden=false;$("answer").textContent=result.answer+"\n\n证据："+result.citations.map(x=>x.memory_id).join(", ")+"\n引用检查："+(result.citation_validation_passed?"通过":"存在未检索到的引用");
$("chat-status").textContent="完成";$("question").value=""
}catch(e){$("chat-status").textContent=e.message}finally{$("ask").disabled=false}};
loadStats();loadProgress();loadReviewQueue();
</script></body></html>"""


def create_server(
    db_path: str,
    session_path: str,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    provider_factory=None,
    interview_session_path: str | None = None,
) -> ThreadingHTTPServer:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("ATHENA local web UI must bind to a loopback host only")
    bind_host = "127.0.0.1" if host == "localhost" else host
    if not Path(db_path).expanduser().is_file():
        raise FileNotFoundError(f"Database not found: {db_path}")
    session_file = Path(session_path).expanduser()
    if not session_file.exists():
        save_session(create_session(), session_file, overwrite=False)
    interview_file = (
        Path(interview_session_path).expanduser()
        if interview_session_path
        else session_file.with_name("athena.interview-session.json")
    )
    if not interview_file.exists():
        save_interview_session(new_interview_session(), interview_file, overwrite=False)

    def make_provider():
        if provider_factory is not None:
            return provider_factory()
        base_url = os.environ.get("ATHENA_LLM_BASE_URL")
        model = os.environ.get("ATHENA_LLM_MODEL")
        if not base_url or not model:
            raise ValueError("Configure ATHENA_LLM_BASE_URL and ATHENA_LLM_MODEL before using AI chat")
        return OpenAICompatibleProvider(base_url=base_url, model=model, allow_model_processing=True)

    class Handler(BaseHTTPRequestHandler):
        server_version = "ATHENA-Local/0.2"

        def _send(self, status: int, payload, content_type: str = "application/json; charset=utf-8"):
            body = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'")
            self.end_headers()
            self.wfile.write(body)

        def _is_local_request(self) -> bool:
            port = self.server.server_port
            allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            if self.headers.get("Host", "") not in allowed_hosts:
                return False
            origin = self.headers.get("Origin")
            if origin:
                parsed_origin = urlparse(origin)
                if parsed_origin.scheme != "http" or parsed_origin.netloc not in allowed_hosts:
                    return False
            return True

        def _json_body(self, max_bytes: int = 32768):
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > max_bytes:
                raise ValueError(f"Request body must be between 1 and {max_bytes} bytes")
            try:
                value = json.loads(self.rfile.read(length))
            except json.JSONDecodeError as exc:
                raise ValueError("Request body must be valid JSON") from exc
            if not isinstance(value, dict):
                raise ValueError("Request body must be a JSON object")
            return value

        def do_GET(self):
            if not self._is_local_request():
                return self._send(403, {"error": "Host or Origin is not a permitted local origin"})
            parsed = urlparse(self.path)
            if parsed.path == "/":
                return self._send(200, _HTML, "text/html; charset=utf-8")
            if parsed.path == "/api/status":
                try:
                    return self._send(200, get_stats(db_path))
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            if parsed.path == "/api/search":
                query = parse_qs(parsed.query).get("q", [""])[0]
                if not query.strip():
                    return self._send(400, {"error": "Search query is required"})
                try:
                    return self._send(200, search_memories(db_path, query, status="confirmed", limit=50))
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            if parsed.path == "/api/conflicts":
                try:
                    return self._send(200, list_potential_conflicts(db_path))
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            if parsed.path == "/api/review-queue":
                try:
                    return self._send(200, list_review_queue(db_path))
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            if parsed.path == "/api/interview/progress":
                try:
                    return self._send(200, get_progress(load_interview_session(interview_file)))
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            if parsed.path == "/api/interview/next":
                try:
                    return self._send(200, select_next_question(load_interview_session(interview_file)) or {})
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            if parsed.path == "/api/cognitive-report":
                try:
                    return self._send(200, build_report_from_database(db_path))
                except Exception as exc:
                    return self._send(400, {"error": str(exc)})
            return self._send(404, {"error": "Not found"})

        def do_POST(self):
            if not self._is_local_request():
                return self._send(403, {"error": "Host or Origin is not a permitted local origin"})
            parsed = urlparse(self.path)
            try:
                if parsed.path == "/api/revise":
                    body = self._json_body()
                    result = revise_memory(
                        db_path,
                        body.get("memory_id", ""),
                        revision_id="REV-" + uuid4().hex,
                        expected_updated_at=body.get("expected_updated_at"),
                        changes=body.get("changes"),
                        reason=body.get("reason"),
                    )
                    return self._send(200, result)
                if parsed.path == "/api/review":
                    body = self._json_body()
                    result = review_memory(
                        db_path,
                        body.get("memory_id", ""),
                        decision=body.get("decision", ""),
                        expected_status=body.get("expected_status", ""),
                        memory_type=body.get("memory_type"),
                        reason=body.get("reason"),
                    )
                    return self._send(200, result)
                if parsed.path == "/api/interview/answer":
                    body = self._json_body()
                    state = load_interview_session(interview_file)
                    updated, candidate = record_answer(
                        state,
                        dimension_id=body.get("dimension_id", ""),
                        question_id=body.get("question_id", ""),
                        answer=body.get("answer", ""),
                        prompted=body.get("prompted", False),
                        event_date_start=body.get("event_date_start"),
                        event_date_end=body.get("event_date_end"),
                    )
                    save_interview_session(updated, interview_file, overwrite=True)
                    return self._send(200, {"candidate": candidate, "progress": get_progress(updated)})
                if parsed.path == "/api/interview/status":
                    body = self._json_body()
                    if body.get("status") not in STATUSES:
                        raise ValueError("Unknown interview status")
                    state = load_interview_session(interview_file)
                    updated = update_dimension(
                        state, body.get("dimension_id", ""), body["status"], reason=body.get("reason")
                    )
                    save_interview_session(updated, interview_file, overwrite=True)
                    return self._send(200, get_progress(updated))
                if parsed.path == "/api/ingest-preview":
                    body = self._json_body(max_bytes=5 * 1024 * 1024)
                    if body.get("authorization_confirmed") is not True:
                        return self._send(403, {"error": "Explicit source authorization confirmation is required"})
                    source_type = body.get("source_type")
                    suffix = Path(str(body.get("filename") or "export.json")).suffix.lower()
                    if suffix not in {".json", ".jsonl", ".ndjson"}:
                        raise ValueError("Only JSON, JSONL and NDJSON files are supported")
                    raw_text = body.get("content")
                    if not isinstance(raw_text, str) or not raw_text.strip():
                        raise ValueError("File content is empty")
                    with tempfile.TemporaryDirectory(prefix="athena-ingest-preview-") as folder:
                        source = Path(folder) / ("source" + suffix)
                        source.write_text(raw_text, encoding="utf-8")
                        batch = ingest_file(source, source_type=source_type, authorization_confirmed=True)
                    return self._send(200, {
                        "source_type": batch.source_type,
                        "candidate_count": len(batch.records),
                        "review_status": "pending_review",
                        "records": batch.records,
                    })
                if parsed.path == "/api/ingest-commit":
                    body = self._json_body(max_bytes=5 * 1024 * 1024)
                    if body.get("authorization_confirmed") is not True:
                        return self._send(403, {"error": "Explicit source authorization confirmation is required"})
                    if body.get("confirm_import_commit") is not True:
                        return self._send(403, {"error": "Explicit import commit confirmation is required"})
                    suffix = Path(str(body.get("filename") or "export.json")).suffix.lower()
                    if suffix not in {".json", ".jsonl", ".ndjson"}:
                        raise ValueError("Only JSON, JSONL and NDJSON files are supported")
                    raw_text = body.get("content")
                    if not isinstance(raw_text, str) or not raw_text.strip():
                        raise ValueError("File content is empty")
                    with tempfile.TemporaryDirectory(prefix="athena-ingest-commit-") as folder:
                        source = Path(folder) / ("source" + suffix)
                        source.write_text(raw_text, encoding="utf-8")
                        batch = ingest_file(source, source_type=body.get("source_type"), authorization_confirmed=True)
                    result = commit_candidates_to_archive(db_path, batch)
                    return self._send(200, result)
                if parsed.path == "/api/chat":
                    body = self._json_body()
                    question = body.get("question")
                    if not isinstance(question, str) or not question.strip():
                        return self._send(400, {"error": "Question is required"})
                    if body.get("allow_model_processing") is not True:
                        return self._send(403, {"error": "Explicit consent is required before sending personal context to a model"})
                    state = load_session(session_file)
                    records = load_approved_records(db_path)
                    result = ask_with_provider(
                        make_provider(), records, question,
                        conversation_history=history_for_prompt(state),
                    )
                    citations = [item["memory_id"] for item in result["citations"]]
                    updated = append_turn(state, question, result["answer"], citations)
                    save_session(updated, session_file, overwrite=True)
                    return self._send(200, {
                        "answer": result["answer"],
                        "citations": result["citations"],
                        "citation_validation_passed": result["citation_validation_passed"],
                        "unsupported_citations": result["unsupported_citations"],
                        "evidence_status": result["evidence_status"],
                    })
                return self._send(404, {"error": "Not found"})
            except Exception as exc:
                return self._send(400, {"error": str(exc)})

        def log_message(self, format, *args):
            return

    return ThreadingHTTPServer((bind_host, port), Handler)


def serve(db_path: str, session_path: str, *, host: str = "127.0.0.1", port: int = 8765) -> None:
    server = create_server(db_path, session_path, host=host, port=port)
    try:
        print(f"ATHENA local UI: http://{host}:{server.server_port}")
        print("This server is loopback-only. Press Ctrl+C to stop.")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
