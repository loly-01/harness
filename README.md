# Harness Engineering Guide

> 一本关于 **Agent Harness（智能体外壳 / 脚手架）工程实践** 的开源指南，配套一个完整可运行的实战项目 **MiniHarness**：围绕一个大语言模型构建"可生产、可观测、可控"的 Agent 系统的全套参考实现。

[![License: CC BY-NC-SA 4.0](<https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-lightgrey.svg>)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![LLM](<https://img.shields.io/badge/LLM-OpenAI%20API%20Compatible-orange>)](https://platform.openai.com/)
[![Tools](https://img.shields.io/badge/Tools-66-success)]() [![Tests](<https://img.shields.io/badge/Tests-475%20cases-blueviolet>)]() [![MCP](<https://img.shields.io/badge/MCP-15%20servers-yellow>)]()

---

## 📖 项目简介

随着 LLM 能力的快速提升，如何围绕一个"原生只懂补全 token"的大模型，搭建一个**可生产、可观测、可控**的 Agent 系统，已成为新的工程范式。本仓库把这条工程范式拆成两层：

1. **理论指南（`appendix/`、`01_harness_intro/` 等章节）**：覆盖架构、运行时、工具层、记忆、模型集成、编排、MCP、安全、可靠性、评估等核心主题
2. **实战项目 `lab/` —— MiniHarness**：一个最小但完整的 Agent Harness 参考实现，对应书中每一个章节

> ⚠️ 实战项目代码位于 `lab/`，**强烈建议先阅读 `lab/README.md`**，然后再来看本 README。

### 🎯 目标读者

- AI 应用工程师（要把 Agent 落地到生产）
- Agent 平台架构师（设计企业内部 Agent 平台）
- 对 Agent 内部机制感兴趣的研究者（教学/拆解/二次开发）

---

## ✨ MiniHarness 能做什么？（能力全景）

### 🤖 1. 受限 Shell 与文件操作

在沙箱内执行白名单命令（echo/pwd/true/false/sleep），读写工作目录文件，**自动防目录穿越**、自动挡掉 `.env`/私钥/证书读取、自动拒绝内网/云 metadata 抓取。

### 📚 2. 跨对话个人记忆

- **笔记**：保存/搜索/打标签/删除（原子写入）
- **待办**：增/删/改/完成，含优先级与截止日期

### 🧮 3. 数学与编码

- 安全 AST 表达式求值
- Base64 编解码
- 长度/重量/温度单位换算（含市斤、两、尺、寸）
- MD5/SHA1/SHA256/SHA512 哈希

### 🌍 4. 时间与多时区

- 查询当前时间、时区转换（中英文城市别名）
- 日期差、日期加减

### 🎲 5. 娱乐与实用

- 随机数、UUID、密码生成、掷骰子
- 终端 ASCII 二维码生成
- Extractive 文本摘要（按词频+位置打分）

### 🌐 6. 翻译 / 搜索 / 网页抓取

- Google Translate 多语种互译
- DuckDuckGo 即时答案搜索
- HTTP/HTTPS 公开页面抓取（512KB 截断）

### ✈️ 7. 航班 & 生活票务

- **航班**：优先调真实 Amadeus API，无 key 时回退携程/去哪儿/飞猪/Google Flights 直链
- **生活服务**：一句话识别"电影/演出/外卖/餐厅/酒店/火车票"意图，返回 Bing 摘要+多平台直达链接

### 🗺️ 8. 高德地图 LBS

- POI 搜索（酒店/餐厅/景点真实数据）
- 驾车/公交/步行/骑行路线规划
- 实况+预报天气
- 地址→坐标地理编码

### 🤝 9. 多 Agent 协作

通过 `delegate_task` 工具把可并行/可隔离的子任务派给 **sub-agent 异步执行**，sub-agent 在隔离的 context 中跑完返回结构化结果，主对话历史不被污染。

### 🔁 10. 多 LLM 自动故障转移

按熔断器状态在 primary/fallback 模型间切换，支持任意 OpenAI 兼容服务（OpenAI / DeepSeek / 通义千问 / Ollama / vLLM …）。

### 📊 11. 生产级可观测

- 每次 LLM 调用+工具调用都产生**结构化 JSON 日志**（自动脱敏 API key / token / 邮箱）
- **OpenTelemetry 形态的 span tree**（16 字节 trace_id、8 字节 span_id、父子关系）
- 基于错误率/延迟/单工具失败率阈值**自动告警**，含 5 分钟去重窗口

### 🛡️ 12. 四层输入侧安全

`Permission → Guardrail → Path → User Approval → Execute`，支持 ALLOW/DENY/ASK_USER/OVERRIDE 四级策略，能基于参数指纹做"这次询问=以后放行"的批准缓存。

### 🧠 13. 长期记忆整合

基于会话数和时间的触发门控，按 `orient → gather → consolidate → prune` 四阶段自动从对话里抽取 **偏好 / 项目进度 / 教训 / 决策** 到 user/project/episodic 三类长期记忆。

### 🔌 14. MCP 生态（15 个外部服务器 / 46 个工具）

无缝集成 GitHub、Slack、Notion、PostgreSQL、Docker、Chrome 浏览器、微博/抖音/百度/知乎热搜、维基百科、Hacker News、ArXiv、汇率、国家信息、世界时间、词典、AI Bot 平台等。

### 🖼️ 15. 多模态

上传图片（JPEG/PNG/WebP，最大 4MB），base64 注入 prompt，配合多模态 LLM（如 MiniMax-M3）进行图像理解。

### 💬 16. 完整 Web 体验

- Vite + React + Tailwind + Zustand 构建的 **Chat Canvas UI**
- 实时 SSE 流式输出、工具调用卡片可视化、思考过程指示器
- 会话侧栏管理、历史会话加载/删除
- 自动生成会话标题

### 🔍 17. 质量门与幻觉检测

- 工具调用前用 Pydantic schema 校验参数
- 工具名幻觉检测（拼错的工具名给出 `close_matches` 建议）
- 数字/枚举范围越界检测

### 🔄 18. 容错与重试

- 外部 API 调用自动指数退避+抖动重试
- 仅对可恢复异常重试
- LLM 连续失败 N 次自动熔断（half-open 后单次成功恢复）

### 🗂️ 19. 会话管理

- 跨进程恢复会话（原子写入 .tmp + rename）
- 自动生成会话标题（基于首条 user message）
- 多模态图片自动转 base64

---

## 🧰 工具目录（共 66 个）

> 所有工具在 Agent 视角下都是**统一的 OpenAI function calling 协议**，由 `ToolRegistry` 统一调度。

### 📦 内置工具（19 个 + 1 个编排工具）

| 工具名            | 类别  | 用途                                                                                   |
| ----------------- | ----- | -------------------------------------------------------------------------------------- |
| `bash_exec`     | shell | 受限 shell 执行，默认白名单 echo/pwd/true/false/sleep，强制走 DangerousCommandDetector |
| `file_read`     | 文件  | 读文件，**默认拒绝** .env/凭证/私钥/证书/.kubeconfig/隐藏文件                    |
| `file_write`    | 文件  | 写入或追加文件，受 PathValidator 沙箱限制                                              |
| `web_fetch`     | 网络  | 抓取公开 HTTP/HTTPS URL 文本，禁 localhost/内网/云 metadata                            |
| `datetime`      | 日常  | 时区查询/转换/日期差/日期加减，支持中英文城市别名                                      |
| `calculator`    | 日常  | AST 解析的安全数学表达式求值，含三角函数/对数/常量                                     |
| `unit_convert`  | 日常  | 长度/重量/温度单位换算（含 li/chi/cun、jin/liang、c/f/k）                              |
| `random`        | 日常  | 随机数/随机选择/打乱/掷骰子/UUID/密码生成                                              |
| `hash`          | 日常  | MD5/SHA1/SHA256/SHA512 文本哈希                                                        |
| `base64`        | 日常  | Base64 编码/解码                                                                       |
| `qrcode`        | 日常  | 文本/URL 编码为终端 ASCII 二维码                                                       |
| `translate`     | 日常  | Google Translate 免费接口，多语种互译                                                  |
| `web_search`    | 日常  | DuckDuckGo 即时答案搜索                                                                |
| `text_summary`  | 日常  | Extractive 摘要，按词频+位置打分挑选 Top-N 句子                                        |
| `flight_search` | 日常  | 航班查询，优先 Amadeus，无 key 回退携程/去哪儿/飞猪/Google Flights                     |
| `life_service`  | 日常  | 电影/演出/外卖/餐厅/酒店/火车票 6 类自动识别+Bing+平台直链                             |
| `gaode_map`     | 日常  | 高德 POI/驾车/公交/步行/骑行/天气/地理编码                                             |
| `memo`          | 记忆  | 跨对话笔记（save/list/search/delete/tag）                                              |
| `todo`          | 记忆  | 跨对话待办（add/list/complete/delete/update）                                          |
| `delegate_task` | 编排  | 把独立子任务派给 sub-agent 异步执行                                                    |

### 🌐 MCP 工具（46 个，跨 15 个外部 Server）

| Server             | 工具数 | 提供能力                                                                | 鉴权               |
| ------------------ | ------ | ----------------------------------------------------------------------- | ------------------ |
| `lingti_bot`     | 4      | 灵体 AI Bot 平台（create_bot / chat_with_bot / list_bots / delete_bot） | `LINGTI_API_KEY` |
| `github`         | 6      | 搜索仓库、查 issue、创建 issue/PR、查用户                               | GitHub Token       |
| `chrome_browser` | 6      | Chrome DevTools 远程调试：导航/截图/点击/输入/执行 JS/取内容            | localhost:9222     |
| `china_hot`      | 4      | 微博/百度/抖音/知乎 实时热搜                                            | 公开               |
| `slack`          | 4      | 发消息/列频道/读历史/发通知                                             | `SLACK_TOKEN`    |
| `notion`         | 4      | 搜索/创建/读取/更新页面                                                 | `NOTION_TOKEN`   |
| `postgresql`     | 4      | 执行 SQL/列表/描述表/数据库列表                                         | PG 连接变量        |
| `docker`         | 4      | 容器/镜像列表、启动/停止容器                                            | Docker socket      |
| `wikipedia`      | 2      | 搜索 + 取摘要                                                           | 公开               |
| `hacker_news`    | 2      | Top stories + 单条详情                                                  | 公开               |
| `arxiv`          | 1      | 搜索论文                                                                | 公开               |
| `currency`       | 2      | 汇率换算 + 批量获取                                                     | 公开               |
| `country`        | 2      | 查国家信息 + 模糊搜索                                                   | 公开               |
| `worldtime`      | 2      | 查时间 + 列出时区                                                       | 公开               |
| `dictionary`     | 1      | 单词释义                                                                | 公开               |

> ⚠️ MCP server 当前默认使用内置的 `Mock*` 客户端演示（无 key 也能跑），生产部署需要替换为真实 stdio/HTTP client（在 `mcp/integration.py` 中标注为 TODO）。

---

## 🛡️ 安全护栏（11 项 Guardrails）

| 规则                  | 触发条件                                                                                                                   | 拒绝行为                                    |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- |
| 黑名单命令            | `rm / dd / mkfs / reboot / shutdown / chmod / sudo / passwd / useradd / cryptsetup / fdisk / parted / format / diskpart` | 立即抛`PermissionError`                   |
| 受限命令-子命令白名单 | `apt / yum / pip` 但子命令不在 `{list, search, show}`                                                                  | 返回 "Only: list, search, show"             |
| 受限命令-无子命令     | apt/yum/pip 未提供子命令                                                                                                   | 返回 "requires explicit subcommand"         |
| Shell 控制操作符      | 字符串含`&&`/`\|\|`/`;`/换行/`$(`/反引号                                                                             | 返回 "Shell control operator blocked"       |
| 内联执行标志          | bash/sh/zsh/python/python3 出现`-c`，node 出现 `-e/--eval`                                                             | 返回 "Inline interpreter execution blocked" |
| 管道危险命令          | `\|` 后续命令在黑名单内                                                                                                   | 返回 "Piped command 'X' is dangerous"       |
| 路径穿越              | 路径含`..` / URL 编码绕过 / Unicode 绕过 / 长度 > 4096                                                                   | 返回 "Path traversal detected"              |
| 敏感文件读取          | 文件名匹配`.env` / `.netrc` / `credentials.json` / `id_rsa` / `.key` / `.pem` 等                               | 抛`PermissionError`                       |
| URL 内网/Metadata     | scheme 非 http/https，或 host 是 localhost/127.0.0.1/169.254.169.254/10.x/192.168.x                                        | 抛`ValueError`                            |
| 命令解析失败          | `shlex.split()` 抛 ValueError                                                                                            | 判定为危险                                  |
| 记忆内容敏感值        | memory.content 匹配 API_KEY=/sk-/Bearer /邮箱正则                                                                          | 抛`ValueError`                            |

---

## 🏛️ 模块详解

### 1️⃣ `core/` —— 协议层（基础契约）

定义 Agent 系统中最基础的数据结构和接口，**不依赖任何业务模块**。

| 文件           | 关键类/函数                                                                               | 作用                                                                  |
| -------------- | ----------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `agent.py`   | `Agent`、`AgentState`、`ExecutionResult`                                            | Agent 元数据（id/name/system_prompt/max_steps）、状态机枚举、执行结果 |
| `message.py` | `Message`、`MessageRole`、`MessageType`、`ToolCallMessage`、`ToolResultMessage` | OpenAI 风格的消息模型                                                 |
| `tool.py`    | `Tool`（抽象基类）、`ToolResult`、`ToolDefinition`、`ToolInputSchema`             | 工具抽象契约                                                          |
| `event.py`   | `Event`、`EventType`（12 类）                                                         | 任务/步骤/工具/权限事件统一数据类                                     |

### 2️⃣ `runtime/` —— 运行时引擎

教学版的 Agent 主循环骨架，支持事件流驱动。

| 文件          | 关键类/函数                                                                                | 作用                                                     |
| ------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| `models.py` | `RuntimeMessage`、`TextBlock`、`ToolUseBlock`、`ToolResultBlock`                   | 块状消息模型（单消息内可混合 text/tool_use/tool_result） |
| `events.py` | `AGENT_START/TURN_START/TOOL_EXECUTE/TOOL_RESULT/TEXT_RESPONSE/TURN_END/AGENT_END/ERROR` | 8 类事件及其特化 dataclass                               |
| `engine.py` | `RuntimeEngine.run()`（async generator）                                                 | 主循环 yield 事件流，按 max_turns 控制轮次               |

### 3️⃣ `tools/` —— 工具层（19 个内置工具）

| 文件            | 关键类                                                     | 工具数 | 作用                                                                       |
| --------------- | ---------------------------------------------------------- | ------ | -------------------------------------------------------------------------- |
| `registry.py` | `ToolRegistry`                                           | -      | 注册表：`register/get/list_tools/get_schema`                             |
| `builtin.py`  | `BashTool / FileReadTool / FileWriteTool / WebFetchTool` | 4      | 受限 shell + 文件读写 + 网页抓取                                           |
| `daily.py`    | 13 个 Tool 子类                                            | 13     | 时间/计算/单位/随机/哈希/编码/二维码/翻译/搜索/摘要/航班/生活服务/高德地图 |
| `memo.py`     | `MemoTool`、`TodoTool`                                 | 2      | 跨对话持久化笔记与待办                                                     |

### 4️⃣ `memory/` —— 记忆子系统

| 文件                 | 关键类/函数                      | 作用                                                                                               |
| -------------------- | -------------------------------- | -------------------------------------------------------------------------------------------------- |
| `storage.py`       | `MemoryEntry`、`MemoryStore` | 按 user/feedback/project/reference/episodic 五种类型分目录存储，YAML frontmatter，自动过滤敏感内容 |
| `context.py`       | `ContextAssembler`             | 根据用户消息关键词启发式判断需要的记忆类型，并行 gather、按优先级拼装，受 token 预算约束           |
| `consolidation.py` | `ConsolidationEngine`          | orient → gather → consolidate → prune 四阶段长期记忆整理；按时间（24h）/会话（5 次）触发        |

### 5️⃣ `models/` —— 模型集成与质量门

| 文件            | 关键类/函数                                                                               | 作用                                                                |
| --------------- | ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `provider.py` | `ClaudeProvider`、`OpenAIProvider`、`ModelSelectionEngine`、`CircuitBreaker`      | 抽象多 LLM，含三态熔断器                                            |
| `parser.py`   | `ResponseParser`、`ParsedMessage`、`TextBlock`、`ToolUseBlock`、`ThinkingBlock` | 把 API 响应解析为结构化块                                           |
| `quality.py`  | `QualityGate`、`HallucinationDetector`、`QualityToolRegistry`                       | Pydantic 校验工具调用参数、幻觉检测（拼错工具名给出 close_matches） |

### 6️⃣ `orchestration/` —— 多 Agent 编排

| 文件                 | 关键类/函数                                                                      | 作用                                                                    |
| -------------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `engine.py`        | `TaskManager`、`WorkflowStateMachine`、`SubAgent`、`OrchestrationEngine` | 任务依赖 + 状态机（INITIAL/NORMAL/FINAL/ERROR/WAIT）+ sub-agent         |
| `delegate_tool.py` | `DelegateTaskTool`                                                             | 把 LLM 视角的"子任务委派"封装成 Tool，sub-agent 在隔离 context 异步跑完 |

### 7️⃣ `mcp/` —— MCP 协议集成

| 文件                | 关键类/函数                                                                                                                                                | 作用                                                                                   |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `integration.py`  | `BaseMCPClient`、`MCPServerConfig`（stdio/streamable_http/mock）、`ToolSchemaCache`、`MCPToolRegistry`、`MCPToolAdapter`、`MiniHarnessWithMCP` | JSON-RPC 协议层 + 内存+磁盘二级缓存（TTL 1h）+ 自动加载 mock                           |
| `tool_wrapper.py` | `MCPToolWrapper`、`discover_and_register_mcp_tools`                                                                                                    | 把 MCP 工具转`mcp_<server>_<tool>` 格式挂到 ToolRegistry                             |
| `mcp_mocks.py`    | 14 个真实 mock 客户端                                                                                                                                      | 覆盖 15 个 server 的真实业务场景（GitHub API/Slack API/Notion API/Postgres/Docker 等） |

### 8️⃣ `security/` —— 安全子系统（四层防御）

```
SecureToolExecutor.execute()
    │
    ▼
① PermissionDecisionEngine.decide()  → ALLOW / DENY / ASK_USER
    │
    ▼
② DangerousCommandDetector.detect() → 11 项 guardrails
    │
    ▼
③ PathValidator.validate()         → 五层路径校验
    │
    ▼
④ User approval (如需) → record_approval() 缓存
    │
    ▼
⑤ Execute + AuditLog
```

| 文件                   | 关键类/函数                                            | 作用                                                           |
| ---------------------- | ------------------------------------------------------ | -------------------------------------------------------------- |
| `path_validator.py`  | `PathValidator.validate()`                           | 五层校验（长度→URL 解码→Unicode NFC→`..`→符号链接+边界） |
| `permissions.py`     | `PermissionDecisionEngine.decide()`                  | DENY/ASK/AUTO/OVERRIDE 四级策略                                |
| `guardrails.py`      | `DangerousCommandDetector.detect()`                  | 11 项 shell 命令防护                                           |
| `secure_executor.py` | `SecureToolExecutor.execute()` / `.sync_execute()` | 四层安全流编排                                                 |

### 9️⃣ `reliability/` —— 可靠性与可观测

| 文件              | 关键类/函数                                  | 作用                                                       |
| ----------------- | -------------------------------------------- | ---------------------------------------------------------- |
| `logging.py`    | `StructuredLogger`                         | JSON 日志，自动脱敏 api_key/token/secret/email/bearer/sk-* |
| `tracing.py`    | `Span`、`trace_span`、`TraceCollector` | OpenTelemetry 形态的 trace tree                            |
| `monitoring.py` | `MonitoringSystem`、`Alert`              | 错误率/延迟/单工具失败率阈值告警（5min 去重）              |
| `resilience.py` | `RetryDecorator`、`CircuitBreaker`       | 指数退避+抖动重试，熔断                                    |
| `redaction.py`  | `sanitize_observability_value()`           | 共享脱敏工具（key 子串+4 类 secret 正则+500 字符截断）     |

### 🔟 `observability/` & `safety/` —— 扩展点

当前为空模块（`__init__.py` 是 0 字节），保留为：

- `observability/`：可在此实现 OTel exporter、Prometheus metrics、OpenLLMetry
- `safety/`：可在此实现 PII 检测、内容审核、prompt 注入防御、模型输出 schema 校验

### 1️⃣1️⃣ `utils/` —— 全局配置

| 文件          | 关键类/函数                                           | 作用                                   |
| ------------- | ----------------------------------------------------- | -------------------------------------- |
| `config.py` | `Config` 单例、`get_config()`、`Config.reset()` | 从`.env` 加载 LLM/Agent 全部环境变量 |

---

## 🌐 Web 后端 API（8 个端点）

| Method | Path                           | 用途                                                                   |
| ------ | ------------------------------ | ---------------------------------------------------------------------- |
| GET    | `/api/health`                | 健康检查：状态/模型/工具数/MCP 数/Fallback 是否启用                    |
| POST   | `/api/chat`                  | **SSE** 流式聊天：`{user_message, session_id?, image_base64?}` |
| GET    | `/api/chat/stream`           | EventSource 兼容 GET 端点（浏览器原生 SSE）                            |
| GET    | `/api/sessions`              | 列出所有会话（按更新时间倒序）                                         |
| GET    | `/api/sessions/{session_id}` | 加载指定会话完整消息历史                                               |
| DELETE | `/api/sessions/{session_id}` | 删除会话文件                                                           |
| POST   | `/api/upload_image`          | 上传图片（JPEG/PNG/WebP，最大 4MB）→ base64                           |
| GET    | `/`                          | 根端点，返回服务名+可用 endpoint 列表                                  |

## 🎨 前端组件（9 个）

| 类别           | 组件                  | 作用                              |
| -------------- | --------------------- | --------------------------------- |
| **聊天** | `ChatCanvas`        | 主聊天画布                        |
|                | `AssistantMessage`  | AI 消息气泡                       |
|                | `UserMessage`       | 用户消息气泡                      |
|                | `ToolCallCard`      | 工具调用卡片（可展开看入参/出参） |
|                | `ThinkingIndicator` | LLM 思考过程指示器                |
| **布局** | `TopBar`            | 顶部栏                            |
|                | `SidebarLeft`       | 左侧会话列表                      |
|                | `SidebarRight`      | 右侧工具/MCP 状态面板             |
|                | `AmbientGlow`       | 氛围光背景动效                    |

**前端技术栈**：Vite + React 18 + TypeScript + Tailwind CSS + Zustand（状态管理）

---

## 🧪 测试覆盖

- **13 个测试文件**（unit 12 + integration 1）
- **475 个测试用例**
- 覆盖：core / tools / memory / models / orchestration / mcp / reliability / security / memo / daily / memory_bridge / runtime

```bash
cd lab && pytest tests/ -v
```

---

## 🚀 快速开始

### 0. 前置要求

| 依赖    | 版本        | 说明                                         |
| ------- | ----------- | -------------------------------------------- |
| Python  | 3.10+       | MiniHarness 核心                             |
| Node.js | 18+         | 仅 Web 演示需要                              |
| LLM API | OpenAI 兼容 | OpenAI / DeepSeek / 通义千问 / Ollama / vLLM |

### 1. 命令行体验（MiniHarness CLI）

```bash
cd lab

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 安装依赖（开发模式）
pip install -e ".[dev]"

# 配置 LLM
cp .env.example .env
# 编辑 .env，至少设置：
#   LLM_API_KEY=sk-...
#   LLM_BASE_URL=https://api.openai.com/v1
#   LLM_MODEL=gpt-4o-mini

# 运行示例 Agent（默认只开放只读文件工具）
python examples/simple_agent.py "读取 README.md 并总结项目"

# 运行全部测试
pytest tests/ -v
```

### 2. 启动 Web 演示（前后端一键启动）

```bash
cd lab
./start.sh                        # 或 python start.py
```

启动脚本自动完成：

1. 清理残留进程（杀 8004 / 5173 端口）
2. 安装并构建前端（`npm install` + `npm run build`）
3. 启动 FastAPI 后端（默认 `:8004`）
4. 静态服务前端 dist（默认 `:5173`）
5. curl 验证 SSE 端到端可用
6. 用浏览器打开 `http://127.0.0.1:5173/?v=<timestamp>`（cache-busting）

常用参数：

```bash
python start.py --no-open         # 不自动打开浏览器
python start.py --stop            # 停止所有服务
python start.py --no-build        # 跳过前端构建（使用现有 dist）
BACKEND_PORT=9000 python start.py # 自定义后端端口
FRONTEND_PORT=4000 python start.py # 自定义前端端口
```

### 3. 配置环境变量（.env 关键项）

| 变量                          | 说明                     | 示例                            |
| ----------------------------- | ------------------------ | ------------------------------- |
| `LLM_API_KEY`               | LLM API Key              | `sk-...`                      |
| `LLM_BASE_URL`              | OpenAI 兼容接口地址      | `https://api.openai.com/v1`   |
| `LLM_MODEL`                 | 模型名                   | `gpt-4o-mini`                 |
| `LLM_FALLBACK_API_KEY`      | 备用模型 key（熔断切换） | `sk-...`                      |
| `LLM_FALLBACK_BASE_URL`     | 备用模型地址             | `https://api.deepseek.com/v1` |
| `LLM_FALLBACK_MODEL`        | 备用模型名               | `deepseek-chat`               |
| `ANTHROPIC_API_KEY`         | Claude API Key（可选）   | `sk-ant-...`                  |
| `MAX_TURNS`                 | Agent 最大循环轮次       | `20`                          |
| `MAX_STEPS`                 | Agent 最大步数           | `100`                         |
| `EXECUTION_TIMEOUT_SECONDS` | 单步执行超时             | `60`                          |
| `LOG_LEVEL`                 | 日志级别                 | `INFO`                        |
| `LINGTI_API_KEY`            | MCP: lingti_bot          | (可选)                          |
| `SLACK_TOKEN`               | MCP: slack               | (可选)                          |
| `NOTION_TOKEN`              | MCP: notion              | (可选)                          |
| `GITHUB_TOKEN`              | MCP: github              | (可选)                          |

完整选项见 `lab/.env.example`。

---

## 📂 目录结构

```
harness_engineering_guide/
├── README.md                       # 本文件
├── PROJECT_ANALYSIS.md             # 项目分析报告
├── check_project_rules.py          # 项目规范检查脚本
├── tools/                          # 项目级辅助脚本
│
└── lab/                            # 实战项目：MiniHarness
    ├── README.md                   # 实战项目详细说明
    ├── pyproject.toml              # Python 项目配置
    ├── .env.example                # 环境变量示例
    ├── start.py / start.sh         # 一键启动脚本
    │
    ├── mini_harness/               # 核心源码（44 个 Python 模块）
    │   ├── core/                   # 第2章：核心接口
    │   ├── runtime/                # 第4章：运行时引擎
    │   ├── tools/                  # 第5章：工具层（19 个内置工具）
    │   ├── memory/                 # 第6章：记忆子系统
    │   ├── models/                 # 第7章：模型集成与质量门
    │   ├── orchestration/          # 第8章：多 Agent 编排
    │   ├── mcp/                    # 第9章：MCP 协议（15 servers / 46 tools）
    │   ├── reliability/            # 第11章：可靠性 + 可观测
    │   ├── security/               # 第12章：四层安全防御
    │   ├── observability/          # 扩展点：OTel/Prometheus
    │   ├── safety/                 # 扩展点：内容审核/PII
    │   └── utils/                  # 全局配置
    │
    ├── tests/                      # 13 个测试文件 / 475 用例
    │
    ├── examples/                   # 使用示例
    │
    ├── frontend/                   # Web 前端（Vite + React + Tailwind）
    │   └── src/
    │       ├── components/
    │       │   ├── chat/           # ChatCanvas / AssistantMessage / UserMessage / ToolCallCard / ThinkingIndicator
    │       │   └── layout/         # TopBar / SidebarLeft / SidebarRight / AmbientGlow
    │       └── lib/                # api.ts / hooks.ts / store.ts / types.ts
    │
    ├── web_backend/                # Web 后端（FastAPI，8 个 API）
    │   ├── server.py               # FastAPI 应用
    │   ├── engine_adapter.py       # 与 MiniHarness 引擎对接
    │   └── requirements.txt
    │
    ├── mcp_servers.json            # MCP 服务器配置（15 个 server）
    ├── mcp_cache/                  # MCP 工具 schema 缓存
    └── scripts/                    # 维护脚本
```

---

## 📊 项目规模一览

| 指标               | 数量          |
| ------------------ | ------------- |
| Python 源码模块    | **44**  |
| 内置工具           | **19**  |
| MCP Servers        | **15**  |
| MCP 工具           | **46**  |
| **工具总数** | **66**  |
| 安全 Guardrails    | **11**  |
| 前端组件           | **9**   |
| 后端 API 端点      | **8**   |
| 测试文件           | **13**  |
| 测试用例           | **475** |
| Python 核心依赖    | 7 项          |
| Python 开发依赖    | 7 项          |
| Web 后端额外依赖   | 4 项          |

---

## 🗺️ 路线图

- [X] MiniHarness 全模块参考实现
- [X] Web 演示（Chat Canvas + 工具调用可视化）
- [X] MCP 集成示例（15 servers / 46 tools）
- [X] 多 Agent 委派（sub-agent）
- [X] 完整四层安全防御
- [X] OpenTelemetry 形态的 trace tree
- [ ] 真实 stdio/HTTP MCP transport（目前是 mock）
- [ ] 评估 Benchmark 套件
- [ ] OpenTelemetry OTLP exporter（observability/）
- [ ] 内容审核 + PII 检测（safety/）
- [ ] 分布式 Tracing
- [ ] 长任务断点续跑

---
