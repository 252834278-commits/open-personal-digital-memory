"""Loopback-only local browser interface for ATHENA."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import tempfile

from opdm.cognitive.report import build_report_from_database
from opdm.ingestion.common import ingest_file
from opdm.interview.engine import (new_session as new_interview_session, get_progress, select_next_question, record_answer, update_dimension, load_session as load_interview_session, save_session as save_interview_session, STATUSES)

from opdm.archive.query import get_stats, search_memories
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
input,textarea,button{font:inherit}input[type=search],textarea{box-sizing:border-box;width:100%;padding:12px;border:1px solid #cbd2df;border-radius:8px;margin:8px 0}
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
<section class="card"><h2>AI 思考伙伴</h2><p class="muted">只检索已确认且当前有效的事实和本人观点。模型调用前需要明确授权。</p>
<textarea id="question" placeholder="输入你想讨论的问题…"></textarea>
<label><input id="consent" type="checkbox"> 我明确同意将本次问题、检索到的个人记忆片段及最近对话发送到已配置的模型服务。</label>
<div class="row"><button id="ask">发送问题</button><span id="chat-status" class="muted"></span></div>
<div id="answer" class="result" hidden></div></section>
<footer>本地服务仅绑定回环地址。请勿把此页面转发到公网或局域网。聊天记录保存在本机指定文件中。</footer>
<script>
const $=id=>document.getElementById(id);
async function api(url,options){const r=await fetch(url,options);const data=await r.json();if(!r.ok)throw new Error(data.error||("HTTP "+r.status));return data}
async function loadStats(){try{const s=await api("/api/status");$("stats").textContent=s.total_memories+" 条记忆"}catch(e){$("stats").textContent="读取失败："+e.message}}
$("search").onclick=async()=>{try{const q=$("query").value.trim();const rows=await api("/api/search?q="+encodeURIComponent(q));$("results").hidden=false;$("results").textContent=JSON.stringify(rows,null,2)}catch(e){$("results").hidden=false;$("results").textContent=e.message}};
$("ask").onclick=async()=>{const q=$("question").value.trim();if(!q){$("chat-status").textContent="请先输入问题";return}
$("ask").disabled=true;$("chat-status").textContent="处理中…";$("answer").hidden=true;
try{const result=await api("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:q,allow_model_processing:$("consent").checked})});
$("answer").hidden=false;$("answer").textContent=result.answer+"\n\n证据："+result.citations.map(x=>x.memory_id).join(", ")+"\n引用检查："+(result.citation_validation_passed?"通过":"存在未检索到的引用");
$("chat-status").textContent="完成";$("question").value=""
}catch(e){$("chat-status").textContent=e.message}finally{$("ask").disabled=false}};
loadStats();
</script></body></html>"""


def create_server(
    db_path: str,
    session_path: str,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    provider_factory=None,
) -> ThreadingHTTPServer:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("ATHENA local web UI must bind to a loopback host only")
    bind_host = "127.0.0.1" if host == "localhost" else host
    if not Path(db_path).expanduser().is_file():
        raise FileNotFoundError(f"Database not found: {db_path}")
    session_file = Path(session_path).expanduser()
    if not session_file.exists():
        save_session(create_session(), session_file, overwrite=False)

    def make_provider():
        if provider_factory is not None:
            return provider_factory()
        base_url = os.environ.get("ATHENA_LLM_BASE_URL")
        model = os.environ.get("ATHENA_LLM_MODEL")
        if not base_url or not model:
            raise ValueError("Configure ATHENA_LLM_BASE_URL and ATHENA_LLM_MODEL before using AI chat")
        return OpenAICompatibleProvider(
            base_url=base_url,
            model=model,
            allow_model_processing=True,
        )

    class Handler(BaseHTTPRequestHandler):
        server_version = "ATHENA-Local/0.1"

        def _send(self, status: int, payload, content_type: str = "application/json; charset=utf-8"):
            body = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(
                payload, ensure_ascii=False
            ).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'")
            self.end_headers()
            self.wfile.write(body)

        def _json_body(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 32768:
                raise ValueError("Request body must be between 1 and 32768 bytes")
            try:
                value = json.loads(self.rfile.read(length))
            except json.JSONDecodeError as exc:
                raise ValueError("Request body must be valid JSON") from exc
            if not isinstance(value, dict):
                raise ValueError("Request body must be a JSON object")
            return value

        def do_GET(self):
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
            return self._send(404, {"error": "Not found"})

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path != "/api/chat":
                return self._send(404, {"error": "Not found"})
            try:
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
            except Exception as exc:
                return self._send(400, {"error": str(exc)})

        def log_message(self, format, *args):
            # Avoid writing personal queries or responses into terminal logs.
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
