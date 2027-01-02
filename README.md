# ATHENA — Personal Intelligence

**An open-source, local-first personal intelligence system for life memory, authorized digital-trace ingestion, evidence-based self-understanding, and AI-assisted reflection.**

[简体中文](#中文) · [English](#english)

> **License: MIT. Project status: Early-stage project.** The reusable memory core, file-based social import, interview engine, evidence-first cognitive report, and local Thinking Partner context layer have initial implementations with automated tests. The command-line multi-turn AI chat prototype is implemented; a graphical chat application and onboarding experience remain planned.

## 中文

### 项目简介

ATHENA Personal Intelligence（ATHENA）帮助个人建立长期、可追溯、可修正的数字人生档案，并在用户授权和审核的基础上，利用 AI 辅助理解人生经历、行为模式、思维方式、价值观与长期目标。

**核心理念：记录人生、理解自己、辅助决策。**

项目采用 Local-first（本地优先）原则。个人数据默认由用户保存在本地。公开代码仓库只包含通用代码、文档和合成测试数据，不包含真实用户的访谈、社交媒体导出、SQLite 数据库、备份、凭据或个人档案。

### 产品模块

#### 1. Personal Digital Archive — 个人数字档案
- 九大人生维度：个人基本信息、工作与事业、家庭与关系、性格特点、思维方式、生活方式、价值观、人生经历、未来规划。
- 人物、事件、时间线、来源追踪、记忆去重和冲突治理。
- JSON、JSONL、SQLite 等可迁移格式及本地备份恢复。

#### 2. Life Interview Engine — 人生深度访谈
- 半结构化访谈、动态问题选择和进度管理。
- 识别信息缺口、反例和矛盾。
- 保留原始表达、上下文、时间和来源。
- 生成待审核的增量记忆候选。

#### 3. Digital Trace Ingestion — 数字痕迹导入

采用可插拔的数据源适配器和统一导入流水线，提供标准化、去重、来源追踪、质量报告和人工审核。

**Weibo Adapter — 微博文件适配器（首版已实现）**
- 导入用户有权访问和处理的微博历史数据。
- 解析微博 ID、正文、发布时间、原创/转发关系及媒体引用。
- 分析话题、兴趣、表达主题和长期变化。
- 优先使用官方支持的接口或用户合法导出的数据文件。

**WeChat Moments Adapter — 微信朋友圈文件适配器（首版已实现）**
- 支持用户通过平台允许的方式取得并有权处理的个人资料。
- 导入正文、发布时间、可用媒体引用和用户提供的可见范围信息。
- 进行人物、事件、生活主题提取和质量检查。
- 若没有受支持的合法导出方式，采用用户辅助导入；不尝试规避平台限制。

**安全边界：** 不绕过登录、验证码、访问控制、隐私设置或速率限制；不读取用户无权访问的他人私密内容；不收集账号密码、Cookie 或访问令牌。

#### 4. Knowledge Graph — 个人知识图谱
- 关联人物、记忆、事件、地点、时间和来源。
- 建立人生时间线及可追溯关系。
- 因果关系必须有证据，不从时间先后直接推断。

#### 5. Personal Cognitive Report — 个人认知报告
- 人生经历、性格与行为、思维与决策、价值观与动机、目标与发展五大模型。
- 重要判断包含证据、时间范围、反例、替代解释和不确定性。
- 报告是可修正的分析成果，不是新的事实来源。

#### 6. AI Thinking Partner — AI 个人思考伙伴
- 个人背景问答、职业发展讨论、决策辅助、历史决策复盘和长期目标检查。
- 明确区分用户陈述与 AI 推断，最终决定权属于用户。

### 信息分类与治理

| 类型 | 定义 |
|---|---|
| `confirmed_fact` | 用户明确陈述或确认的事实 |
| `personal_opinion` | 用户表达的观点、评价或感受 |
| `ai_observation` | AI 根据多条材料提出的观察假设 |
| `needs_confirmation` | 尚未核实、存在歧义或冲突的信息 |

新提取内容默认进入待审核状态。AI 观察不得自动升级为事实。保留原始表达和来源上下文；未知日期不推算；冲突不静默覆盖；修正保留历史和变更原因。

### 目标架构

```text
Sources (Interviews / Weibo / WeChat Moments / Documents)
        |
Ingestion (Adapters / Parsers / Validators / Deduplication)
        |
Memory Core (SQLite / Records / People / Events / Sources)
        |
Knowledge & Cognitive Layer (Timeline / Graph / Evidence / Reports)
        |
AI Applications (Personal Q&A / Decision Support / Reflection)
```

### 技术方向

| 层级 | 初始方向 |
|---|---|
| 语言 | Python |
| 数据库 | SQLite |
| 数据交换 | JSON / JSONL |
| 验证 | Pydantic |
| 检索 | SQLite FTS5，之后按需扩展语义检索 |
| AI 集成 | 可插拔模型提供商接口 |
| 图谱 | 先采用关系模型，必要时扩展 |
| 部署 | 本地优先 |

以上是设计方向，不代表所有组件已经实现。

### 隐私与安全

- 公开仓库只包含通用代码、文档和合成数据。
- 严禁提交真实个人访谈、社交媒体导出、数据库、备份、含个人信息的报告或任何凭据。
- 原始社交媒体资料默认保留在本地。
- 使用最小权限和明确授权。
- 不绕过平台隐私或访问控制。
- 对日志、问题报告、截图和测试数据进行脱敏。
- 加密备份，恢复密钥与备份文件分开保存。
- 启用外部模型或 API 前，明确说明会发送的数据。
- 公开发布前检查文件内容和 Git 历史。

### 开发路线

- **Phase 0 — 项目治理：** 隐私规范、威胁模型、贡献指南、合成测试数据。
- **Phase 1 — 记忆基础：** SQLite Schema、记忆/来源模型、导入查询、审计、备份恢复。
- **Phase 2 — 访谈引擎：** 九维访谈、进度管理、候选记忆和人工审核。
- **Phase 3 — 数字痕迹导入：** 适配器框架、微博合法数据导入、微信用户辅助导入、质量检查。
- **Phase 4 — 知识图谱：** 人物、事件、时间线和跨来源关联。
- **Phase 5 — 认知报告：** 证据链接、反例、不确定性和版本管理。
- **Phase 6 — AI 思考伙伴：** 上下文检索、问答、决策辅助和复盘。
- **Phase 7 — 用户体验：** 本地界面、导入向导、加密备份和设备迁移。

### 快速开始

安装和运行说明见 [`docs/usage/getting-started.md`](docs/usage/getting-started.md)。现有 v0.7 数据库复用前，请先执行只读检查，参见 [`docs/architecture/archive-compatibility.md`](docs/architecture/archive-compatibility.md)；兼容数据库可使用 copy-first 整合流程，参见 [`docs/architecture/integrating-existing-pdm.md`](docs/architecture/integrating-existing-pdm.md)。本地浏览器界面说明见 [`docs/usage/local-browser-ui.md`](docs/usage/local-browser-ui.md)。

记忆审核、追加式修订和潜在冲突候选规则见 [`docs/archive/memory-review-workbench.md`](docs/archive/memory-review-workbench.md)。

### 当前实现状态

**已实现并有自动化测试：**
- SQLite v0.2.0 schema 初始化（仅限新建/空数据库）及 0.2.0 → 0.2.1 前向迁移。
- 只读统计、关键词搜索、时间线和单条记忆查询。
- JSONL/内存对象导入，默认 Dry Run，拒绝覆盖已有 memory ID。
- 人物、事件及关联管理 API 和 CLI，默认预览，写入需要显式 commit。
- 访谈批次字段校验和 JSONL 导出。
- ATHENA CLI：只读诊断、初始化、Schema 版本查询和迁移、导入、统计、搜索、时间线、单条记忆查询、人物/事件管理及关联。
- AES-256-GCM 加密 SQLite 快照与安全恢复（需要独立保管 32 字节密钥）。
- 用户提供的微博 JSON/JSONL/NDJSON 文件导入适配器。
- 用户辅助提供的微信朋友圈 JSON/JSONL/NDJSON 文件导入适配器。
- 社交导入候选预览；经用户二次明确提交后，以 `needs_confirmation` / `pending_review` 状态追加到记忆库，并按来源项目 ID 去重。
- 九维人生访谈状态引擎、本地会话保存、覆盖度管理和待审核候选生成。
- 五大个人认知模型的证据汇集、来源追溯、AI 观察隔离和证据不足提示。
- 只读认知报告 CLI，输出本地 JSON 文件。
- 可审计的记忆审核工作台：显式区分事实/观点、拒绝 AI 观察直接确认为事实、状态并发检查及变更日志。
- 追加式记忆修订：保留旧版本，生成关联的新待审核版本，并记录双向变更日志。
- 保守的潜在冲突候选：筛选同类别、已知事件时间重叠的记录供人工比较，不自动判定矛盾。
- 本地证据检索与上下文包生成，只使用已确认且当前有效的事实和本人观点。
- 可显式注入的 ThinkingProvider 接口，以及显式授权的 OpenAI-compatible HTTP provider。
- 本地多轮聊天会话存储、有限历史窗口和模型引用 ID 校验。
- 回环地址绑定的本地浏览器界面：档案统计、只读搜索、九维访谈、社交资料导入预览/显式入库、待审核记忆队列及确认/拒绝/澄清、认知报告查看和显式授权的 AI 对话。
- 只读现有档案兼容性检查：识别核心表、字段、记录数量、Schema 版本和 SQLite 完整性，不修改原数据库。
- copy-first 现有 PDM 档案整合：对支持的 v0.2.0/v0.2.1 schema 使用 SQLite 在线备份 API 创建新副本，只迁移副本，并验证每表行数、行级 SHA-256 摘要、完整性和外键；原库保持只读。
- GitHub Actions 自动运行 pytest。

**尚未实现：**
- 语义检索、向量索引和混合排序；当前检索为关键词重叠。
- 自动转换所有历史 v0.7 数据库结构；当前仅支持已识别的 v0.2.0/v0.2.1 结构，未知版本会拒绝执行，Markdown 人生档案和原始社交媒体文件仍需独立导入。
- 完整桌面应用、首次启动向导、正式记忆审核/入库界面、导入候选确认流程和报告可视化。
- 访谈 AI 自适应追问、候选记忆审核界面。
- 平台登录、网页自动化采集或官方 API 连接器。
- 对各种真实平台导出格式的全面兼容；目前采用保守字段映射。
- 个人知识图谱可视化和完整图形化本地用户界面。

路线图描述的是后续计划。只有在源代码和测试可核验后，才会将功能标记为已实现。

### License

ATHENA is released under the [MIT License](LICENSE). You may use, modify, distribute, sublicense and sell copies of the software, subject to the license terms. The license does not grant rights to personal data, trademarks, platform content, or third-party materials that are not part of this repository.

## English

ATHENA — Personal Intelligence is an open-source, local-first platform for preserving personal life history, importing user-authorized digital traces, building evidence-linked cognitive reports, and supporting AI-assisted reflection and decision-making.

**Core modules:** Personal Digital Archive; Life Interview Engine; authorized Weibo data importer; user-assisted WeChat Moments importer; Knowledge Graph; Personal Cognitive Report; AI Thinking Partner.

**Principles:** local-first ownership of personal data; explicit authorization for every data source; evidence and provenance for material conclusions; human review before important memory changes; clear separation of facts, opinions, AI observations and unknowns; no bypassing of platform access controls or privacy settings; public repository contains generic code and synthetic data only.

**Project status:** The reusable memory core, file-based social import, interview engine, evidence-first cognitive report, and opt-in multi-turn Thinking Partner CLI have initial implementations with automated tests. A complete user-facing AI chat application remains planned.
