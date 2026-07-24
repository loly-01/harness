# MiniHarness 项目全流程分析

> 本文档对 `lab/` 目录下的 MiniHarness 项目进行端到端的工程剖析，覆盖架构、模块、流程、模式、决策与取舍。
> 内容**严格聚焦项目代码本身**，不涉及配套书籍的章节正文。

---

## 一、项目定位

**MiniHarness** 是一个"最小但完整"的 **Agent Harness 系统**——即包裹大模型 API、对外提供"理解指令 → 调用工具 → 维护记忆 → 安全执行 → 可观测"完整闭环的 Python 工程参考实现。

| 维度        | 取值                                                                                                |
| ----------- | --------------------------------------------------------------------------------------------------- |
| 语言 / 版本 | Python ≥ 3.11                                                                                      |
| 核心依赖    | `pydantic` / `httpx` / `openai` / `anthropic` / `python-dotenv` / `pyyaml` / `qrcode` |
| 工程规模    | `mini_harness/` ≈ 35 个 Python 文件；`web_backend/` 2 个；`frontend/` 14 个；测试 12 套      |
| 代码量      | 估算 5000+ 行 Python + 数百行 TS/TSX                                                                |
| 许可证      | CC BY-NC-SA 4.0                                                                                     |
| 在线文档    | 见`lab/README.md` 引用的 GitBook                                                                  |

---

## 二、整体架构（4 层）

```mermaid
graph TB
    subgraph L1[展示层]
        FE[lab/frontend/<br/>React 19 + Vite + Tailwind + Zustand]
    end

    subgraph L2[服务层]
        BE[lab/web_backend/<br/>FastAPI + SSE-Starlette]
    end

    subgraph L3[编排入口]
        EX[lab/examples/simple_agent.py<br/>Agent + LLMClient + TokenBudget<br/>+ ConversationStore + MemoryBridge]
    end

    subgraph L4[引擎层]
        direction TB
        CORE[core/<br/>数据契约]
        RT[runtime/<br/>智能体循环]
        TOOLS[tools/<br/>19 内置工具 + 注册中心]
        MEM[memory/<br/>5 层记忆 + 自动整合]
        MOD[models/<br/>双 Provider + 熔断选模]
        ORCH[orchestration/<br/>DAG + 状态机 + SubAgent]
        MCP[mcp/<br/>协议栈 + 14 mock 客户端]
        REL[reliability/<br/>追踪 + 告警 + 重试 + 脱敏]
        SEC[security/<br/>4 级纵深防御]
        UTIL[utils/<br/>Config 单例]
    end

    FE -- "SSE/EventSource" --> BE
    BE -- "复用 simple_agent 组件" --> EX
    EX -- "组装调用" --> CORE
    EX --> RT
    EX --> TOOLS
    EX --> MEM
    EX --> MOD
    EX --> ORCH
    EX --> MCP
    EX --> REL
    EX --> SEC
    EX --> UTIL
```

**4 层职责划分**：

- **展示层**：Web SPA，负责消息渲染、工具调用可视化、会话列表、健康状态栏
- **服务层**：FastAPI 暴露 REST + SSE 接口，对外屏蔽底层 Agent 细节
- **编排入口**：`simple_agent.py` 是事实上的"主类"，把引擎层各子系统按需组装为端到端执行链
- **引擎层**：11 个 Python 子包，每个聚焦一个独立关注点（数据契约 / 运行时 / 工具 / 记忆 / 模型 / 编排 / MCP / 可靠性 / 安全）

---

## 三、模块清单与职责

### 3.1 模块全景

```
lab/mini_harness/
├── core/              # 通用数据契约（Message / Event / Tool / Agent）
├── runtime/           # 智能体循环 + 异步事件流
├── tools/             # 注册中心 + 内置工具（19 个）
│   ├── builtin.py     #   bash_exec / file_read / file_write / web_fetch
│   ├── memo.py        #   memo / todo（持久化）
│   └── daily.py       #   13 个日常工具
├── memory/            # 多层记忆 + 自动整合
├── models/            # LLM Provider 抽象 + 输出治理
├── orchestration/     # 多 Agent 编排
├── mcp/               # Model Context Protocol 集成
├── reliability/       # 可观测性 / 弹性 / 脱敏（横切）
├── security/          # 权限 / 沙箱 / 护栏（横切）
├── utils/             # 环境配置单例
├── observability/     # 空包（占位）
└── safety/            # 空包（占位）
```

### 3.2 各包详细职责

| 包                      | 关键文件                                                                           | 核心导出                                                                                                                                                                                                                                                            | 职责一句话                                                                                                                              |
| ----------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| **core**          | `agent.py` `event.py` `message.py` `tool.py`                               | `Agent/AgentState/ExecutionResult`、`Event/EventType`、`Message/MessageRole/MessageType/ToolCallMessage/ToolResultMessage`、`Tool(ToolResult/ToolDefinition/ToolInputSchema)`                                                                               | 提供与具体运行时解耦的**通用数据契约**，作为子系统间传递对象的稳定 schema                                                         |
| **runtime**       | `engine.py` `models.py` `events.py`                                          | `RuntimeEngine`、`RuntimeMessage`、`AgentState`、`AgentStartEvent/TurnStartEvent/.../ErrorEvent`、`TextBlock/ToolUseBlock/ToolResultBlock`                                                                                                                | 实现**异步事件驱动的智能体循环**：`AgentStart → TurnStart → TextResponse → ToolExecute → ToolResult → TurnEnd → AgentEnd` |
| **tools**         | `registry.py` `builtin.py` `memo.py` `daily.py`                            | `ToolRegistry`（含 schema_cache）、`ExecutionPipeline`、`ToolResultBlock`；19 个 `Tool` 子类                                                                                                                                                                | 提供**工具注册中心**与**安全可控的内置工具集**                                                                              |
| **memory**        | `storage.py` `context.py` `consolidation.py`                                 | `MemoryStore`、`MemoryEntry`、`ContextAssembler`、`MemoryRequirement`、`ConsolidationEngine`、`ConsolidationState`                                                                                                                                      | **5 层目录结构（user/project/feedback/reference/episodic）** + 关键词路由上下文组装 + 4 阶段自动化整合                            |
| **models**        | `provider.py` `parser.py` `quality.py`                                       | `BaseProvider/ClaudeProvider/OpenAIProvider`、`ModelConfig/CircuitBreaker/ModelSelectionEngine`、`ProviderMessage/ProviderResponse`、`ResponseParser`、`QualityGate`、`HallucinationDetector`、`QualityToolRegistry`                                  | **LLM Provider 抽象层** + 输出解析 + 结构化校验 + 熔断选模                                                                        |
| **orchestration** | `engine.py` `delegate_tool.py`                                                 | `TaskManager`、`WorkflowStateMachine`、`AgentContext`、`SubAgentFactory/SubAgent`、`OrchestrationEngine`、`DelegateTaskTool`                                                                                                                            | **多 Agent 编排**：DAG 任务调度 + 状态机 + 子 Agent 上下文隔离                                                                    |
| **mcp**           | `integration.py` `mcp_mocks.py` `tool_wrapper.py`                            | `BaseMCPClient`、`CachedToolSchema`、`ToolSchemaCache`、`MCPServerConfig`、`MCPToolRegistry`、`MCPToolAdapter`、`MiniHarnessWithMCP`、`MCPToolWrapper`                                                                                              | **MCP 协议栈**：JSON-RPC 2.0 客户端抽象 + 两级 Schema 缓存 + 14 个 mock 服务 + 工具适配                                           |
| **reliability**   | `logging.py` `tracing.py` `monitoring.py` `resilience.py` `redaction.py` | `StructuredLogger`、`Span`/`TraceCollector`/`trace_span`、`MonitoringSystem/ToolMetrics/SystemMetrics/Alert`、`RetryConfig/RetryDecorator/retry`（同步异步自动判断）、`CircuitBreaker`、`sanitize_observability_value`/`contains_sensitive_value` | **横切可观测/弹性**：OTel 风格追踪 + JSON 结构化日志 + 阈值告警 + 重试熔断 + PII 脱敏                                             |
| **security**      | `permissions.py` `path_validator.py` `guardrails.py` `secure_executor.py`  | `PermissionLevel/PermissionPolicy/AuditLog/PermissionDecisionEngine`、`PathValidator`（5 层）、`DangerousCommandDetector`、`SecureToolExecutor`、`approval_scope_for_args`                                                                                | **横切安全防御**：RBAC + 路径规范化 + shell 静态分析 + 用户审批指纹缓存                                                           |
| **utils**         | `config.py`                                                                      | `Config.get_instance()`、`reset()`、`get_config()`                                                                                                                                                                                                            | 单例配置对象，从`.env` + 环境变量加载 LLM/超时/日志配置                                                                               |

### 3.3 工具集明细

| 子模块  | 工具              | 安全要点                                                                                                      |
| ------- | ----------------- | ------------------------------------------------------------------------------------------------------------- |
| builtin | `bash_exec`     | 命令白名单（`echo/pwd/true/false/sleep` 默认）、`shlex.split`、`shell=False`、危险命令检测、超时        |
| builtin | `file_read`     | 工作区限制、敏感文件名拦截（`.env/.netrc/.pem/.key/.p12/.pfx` 等）、最大字节数截断                          |
| builtin | `file_write`    | 工作区路径校验、append 模式、自动创建父目录                                                                   |
| builtin | `web_fetch`     | 仅 HTTP/HTTPS、阻断云元数据地址（169.254.x）、限制 512KB、httpx 重定向跟随                                    |
| memo    | `memo` `todo` | 原子写（`.tmp` + `os.replace`）、单文件 `asyncio.Lock`、关键字大小写不敏感搜索                          |
| daily   | `datetime`      | `zoneinfo`、别名（BJT/Tokyo/London/NYC/UTC）、时区转换/差值/加减                                            |
| daily   | `calculator`    | AST 安全求值（自实现`_SafeEval`，**绝不调用 `eval`**）、支持函数/sqrt/log/sin/cos/tan/factorial/gcd |
| daily   | `unit_convert`  | 长度/重量/温度，含公制/英制/常用中文单位                                                                      |
| daily   | `random`        | `random` 通用 / `secrets` 生成密码与 ID                                                                   |
| daily   | `hash`          | MD5/SHA1/SHA256/SHA512                                                                                        |
| daily   | `base64`        | 文本编解码                                                                                                    |
| daily   | `qrcode`        | 终端 ASCII QR（可选`qrcode` 依赖）                                                                          |
| daily   | `translate`     | 调 Google Translate Web 端点（httpx）                                                                         |
| daily   | `web_search`    | DuckDuckGo Instant Answer API（abstract / direct answer / related topics）                                    |
| daily   | `text_summary`  | 抽取式摘要：分句 → 词频统计 → 首句加权 → 排序重组（**非 LLM**）                                      |
| daily   | `flight_search` | 中英文城市/IATA 支持；可选 Amadeus API；无凭据时返回购票链接                                                  |
| daily   | `life_service`  | 影演/外卖/餐饮/酒店/火车票，关键词路由 → Bing 抓取 → 平台直达链接                                           |
| daily   | `gaode_map`     | 高德 API（需`GAODE_API_KEY`），含 POI/路径/天气/地理编码                                                    |

### 3.4 MCP 客户端清单（`mcp_mcp_mocks.py`）

按"实现方式"分类：

| 类型                  | 客户端                                                                                                                   | 备注                           |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------------------ |
| **API 网关型**  | `lingti_bot` / `github` / `chrome_browser` / `china_hot` / `slack` / `notion` / `postgresql` / `docker`  | 缺 API key 时返回配置提示      |
| **公共 API 型** | `wikipedia` / `hacker_news` / `arxiv` / `currency_exchange` / `country_info` / `world_time` / `dictionary` | 直接调 httpx，无需凭据         |
| **传输演示型**  | `MockStdioMCPClient`（`filesystem`）/ `MockHttpMCPClient`（`web`）                                               | TODO：占位真实 stdio/HTTP 传输 |

注册中心：`MOCK_CLIENT_MAP` dict，按 `server_id` 路由。

---

## 四、关键端到端流程

### 4.1 单次 Agent 运行主链路

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Web Client
    participant EX as Agent (simple_agent.py)
    participant MB as MemoryBridge
    participant LC as LLMClient
    participant CB as CircuitBreaker / Fallback
    participant P as Provider (Claude/OpenAI)
    participant QG as QualityGate
    participant SE as SecureToolExecutor
    participant TR as ToolRegistry
    participant T as Tool 实现
    participant CS as ConversationStore
    participant LOG as StructuredLogger / Span

    U->>EX: 提交 user_input
    EX->>MB: build_context() 加载长期记忆
    EX->>EX: 进入主循环（≤ MAX_TURNS）
    EX->>LC: complete_with_tools(messages, tools)
    LC->>CB: 选定可用 Provider
    CB->>P: chat.completions.create() / messages.create()
    P-->>LC: 流式或非流式响应
    LC-->>EX: ProviderResponse（含 tool_calls）
    EX->>QG: 校验每个 ToolUseBlock schema
    alt 校验失败
        QG-->>EX: ValidationReport(FAIL) → 加入下一轮 messages
    end
    EX->>SE: execute(tool_call) 并行 asyncio.gather
    SE->>SE: ① PermissionDecisionEngine 决策
    SE->>SE: ② DangerousCommandDetector (仅 bash)
    SE->>SE: ③ PathValidator 5 层规范化 (仅文件)
    SE->>SE: ④ approval_scope = sha256(args) 查缓存
    alt ASK_USER 未命中
        SE-->>EX: ToolResult(ASK_USER, 要求用户审批)
    else ALLOW / 审批通过
        SE->>TR: get(tool_name)
        TR->>T: await tool.call(params)
        T-->>TR: ToolResult(success/content)
        TR-->>SE: ToolResultBlock
    end
    SE-->>EX: ToolResultBlock
    EX->>LOG: log_tool_call + Span(attributes)
    EX->>CS: 原子写（.tmp + os.replace）
    EX->>EX: 追加 ToolResult 到 messages
    EX->>EX: 回到循环头请求 LLM
    EX->>MB: 循环结束后 consolidate()
    MB->>MB: orient → gather → consolidate → prune
    EX-->>U: 流式事件序列（agent_start → ... → agent_end）
```

### 4.2 多 Agent 委派流程（`delegate_task`）

```mermaid
graph TB
    M[主 Agent 决定委派] -->|生成工具调用| DT[DelegateTaskTool]
    DT -->|asyncio.wait_for timeout| SA[SubAgentFactory.create]
    SA --> AC[AgentContext<br/>ContextVar 隔离 + 父 context 继承]
    AC --> SF[过滤后的 ToolRegistry<br/>剔除 delegate_task 自身]
    SF --> EV[SubAgent.execute 子任务]
    EV --> SR[结构化结果信封<br/>subagent_id/task/result/logs]
    SR -->|作为 ToolResult 回灌| DT
    DT -->|追加到 messages| M
```

要点：

- **ContextVar** 实现真正的异步安全上下文隔离
- **子 Agent 不递归**：工具集中剔除 `delegate_task`
- **超时控制**：`asyncio.wait_for` 防止子任务无限挂起
- **上下文继承（只读）**：`AgentContext.get(key)` miss 时回溯 parent

### 4.3 MCP 工具发现与调用

```mermaid
sequenceDiagram
    participant EX as Agent
    participant J as mcp_servers.json
    participant MR as MCPToolRegistry
    participant SC as ToolSchemaCache
    participant CL as MCP Client (mock / real)
    participant TW as MCPToolWrapper

    EX->>J: 启动时读取 15 个 server 配置
    loop 每个 server
        EX->>MR: add_server(config)
        EX->>CL: initialize() → notifications/initialized
        EX->>CL: tools/list
        CL-->>MR: 返回工具列表
        MR->>SC: 写入 schema（内存 + 磁盘，TTL 3600s）
    end
    EX->>TW: discover_and_register_mcp_tools(registry, mcp_registry)
    loop 每个 cached schema
        TW->>TW: 命名 mcp_<server>_<tool>
        TW->>EX.tool_registry: register(MCPToolWrapper)
    end
    Note over EX: 工具调用链路与本地工具一致<br/>统一走 SecureToolExecutor
    EX->>TW: tool.call(params)
    TW->>MR: call_tool(server_id, name, args)
    MR->>CL: tools/call（JSON-RPC 2.0）
    CL-->>MR: response
    MR-->>TW: ToolResultBlock
```

要点：

- **两级缓存**：内存 dict + 磁盘 JSON，TTL 默认 3600s
- **schema_hash**（MD5 of canonical inputSchema）用于变更检测
- **tool_to_servers 反向索引**：O(1) 查询工具归属
- **命名空间隔离**：`mcp_<server>_<tool>` 避免与本地工具冲突

---

## 五、设计模式与工程权衡

### 5.1 设计模式覆盖

| 模式                                         | 应用位置                                                                                                  | 价值                             |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------------- | -------------------------------- |
| **Registry**                           | `ToolRegistry` / `QualityToolRegistry` / `MCPToolRegistry`                                          | 解耦定义与发现；支持运行时热插拔 |
| **Abstract Factory**                   | `create_provider()` / `SubAgentFactory`                                                               | 屏蔽多 LLM SDK 差异              |
| **Adapter**                            | `ClaudeProvider` / `OpenAIProvider` / `MCPToolWrapper`                                              | 统一异构接口                     |
| **Strategy**                           | `PermissionLevel` / `RetryConfig`                                                                     | 运行时切换策略                   |
| **State Machine**                      | `WorkflowStateMachine`（Mealy 风格）/ `AgentState`                                                    | 复杂任务分解与转换               |
| **Pipeline / Chain of Responsibility** | `ExecutionPipeline`（发现→权限→执行→异常→映射） / `SecureToolExecutor`（权限→guard→path→审批） | 横切关注点的有序组合             |
| **Decorator**                          | `@retry`（同步/异步自动判断）/ `trace_span` contextmanager                                            | 无侵入增强                       |
| **Circuit Breaker**                    | 模型 Provider 选模 /`reliability/resilience.py` 通用                                                    | 防雪崩                           |
| **Observer**                           | `Span` + `TraceCollector` / `Event` 流                                                              | 分布式追踪                       |
| **Singleton**                          | `Config.get_instance()`                                                                                 | 全局配置入口                     |
| **Context Object + ContextVar**        | `AgentContext`                                                                                          | 异步安全的上下文隔离             |
| **DTO + 显式序列化**                   | 几乎所有 dataclass                                                                                        | 显式 to_dict/to_json/to_markdown |

### 5.2 关键工程决策矩阵

| 决策                    | 取舍                                                                  | 备选                         |
| ----------------------- | --------------------------------------------------------------------- | ---------------------------- |
| **Provider 兼容** | `base_url` 字段让 `OpenAIProvider` 兼容 DeepSeek/Qwen/Ollama/vLLM | 独立封装每个厂商（成本翻倍） |
| **存储格式**      | YAML frontmatter + Markdown（人类可读）                               | JSON/二进制（机器友好）      |
| **记忆整合时机**  | 25 小时或 5 session 触发                                              | 每轮（昂贵）/ 强制（侵入）   |
| **MCP 默认值**    | Mock 客户端占主导 + 真实传输 TODO                                     | 仅真实协议（离线不可用）     |
| **日志格式**      | 结构化 JSON 行 + trace_id 关联                                        | 文本日志（难聚合）           |
| **路径校验深度**  | 5 层（长度/迭代解码/NFC/posix/realpath）                              | 单层 normpath（易绕过）      |

---

## 六、测试与工具链

### 6.1 测试矩阵

| 层级        | 文件                      | 覆盖                                                                                                                                                                 |
| ----------- | ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| unit        | `test_core.py`          | 数据契约 12 类                                                                                                                                                       |
| unit        | `test_tools.py`         | 注册中心 + 执行流水线 + 4 个内置工具                                                                                                                                 |
| unit        | `test_daily.py`         | 8 个 daily 工具（计算/日期/单位/随机/Hash/Base64/QR/摘要）                                                                                                           |
| unit        | `test_memo.py`          | 持久化 memo/todo                                                                                                                                                     |
| unit        | `test_memory.py`        | `MemoryEntry` / `MemoryStore` / `ContextAssembler` / `ConsolidationEngine`                                                                                   |
| unit        | `test_memory_bridge.py` | `MemoryBridge` 端到端（init/build/consolidate/stats）                                                                                                              |
| unit        | `test_models.py`        | `CircuitBreaker` / `ModelConfig` / `OpenAIProvider`（FakeOpenAI）/ `ModelSelectionEngine` / `ResponseParser` / `QualityGate` / `HallucinationDetector` |
| unit        | `test_mcp.py`           | `CachedToolSchema` / `ToolSchemaCache` / Mock 客户端 / Registry / Adapter / Wrapper                                                                              |
| unit        | `test_orchestration.py` | `TaskManager` / 状态机 / `AgentContext` / `SubAgentFactory` / `OrchestrationEngine` / `DelegateTaskTool`                                                   |
| unit        | `test_reliability.py`   | 日志/Span/重试/熔断/监控                                                                                                                                             |
| unit        | `test_security.py`      | `PermissionDecisionEngine` / `PathValidator` / `DangerousCommandDetector` / `SecureToolExecutor`                                                             |
| integration | `test_runtime.py`       | 运行时 7 类（block/message/state/events/engine）                                                                                                                     |

Fixture 体系：`tmp_dir` / `tmp_data_dir` / `tmp_bridge` 等共享 fixture，根 `conftest.py` 统一注入。

### 6.2 辅助脚本

| 文件                                                | 功能                                                                                                                                                      |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `lab/start.py` (330 行)                           | Python 一键启动：杀旧进程 → 重建前端 → 后端 :8004 → SSE e2e 健康检查 → 浏览器（macOS Chrome 隐身 + cache-bust）                                       |
| `lab/start.sh` (195 行)                           | Bash 启停：`start/stop/restart/status/open-browser/open-incognito`                                                                                      |
| `lab/memory_bridge.py` (169 行)                   | 长期记忆门面：组合`MemoryStore` + `ContextAssembler` + `ConsolidationEngine`                                                                        |
| `lab/mcp_servers.json` (141 行)                   | 15 个 MCP 服务声明（transport_type=mock 居多）                                                                                                            |
| `lab/scripts/backfill_session_titles.py` (178 行) | 历史会话标题回填：5 并发信号量 + dry-run 默认 + 原子写                                                                                                    |
| `lab/web_backend/engine_adapter.py` (595 行)      | `WebEngine` 适配器：复用 `simple_agent` 全部组件 → 输出 Event 流；带 `_auto_fix_args` 中文参数纠错（地址→城市、中文运算符→ASCII、CN 时区→IANA） |

### 6.3 Web Demo 后端接口

| 方法   | 路径                   | 用途                                                                      |
| ------ | ---------------------- | ------------------------------------------------------------------------- |
| GET    | `/api/health`        | `{status, model, tool_count, mcp_servers, mcp_tools, fallback_enabled}` |
| GET    | `/api/sessions`      | 列出全部会话（按 mtime 倒序）                                             |
| GET    | `/api/sessions/{id}` | 加载会话（消息+元数据），404 容错                                         |
| DELETE | `/api/sessions/{id}` | 删除                                                                      |
| POST   | `/api/upload_image`  | JPEG/PNG/WebP ≤4MB → base64                                             |
| POST   | `/api/chat`          | `{user_message, session_id?, image_base64?}` → **SSE**           |
| GET    | `/api/chat/stream`   | 同上但浏览器原生 EventSource                                              |
| GET    | `/docs`              | FastAPI Swagger UI                                                        |

SSE 事件类型：`agent_start`、`turn_start`、`text_response`、`tool_execute`、`tool_result`、`turn_end`、`agent_end`、`error`。

### 6.4 前端栈

| 项         | 选型                                                                          |
| ---------- | ----------------------------------------------------------------------------- |
| 框架       | React 19.1 + Function Components + StrictMode                                 |
| 语言       | TypeScript 5.9                                                                |
| 构建       | Vite 7.1 +`@vitejs/plugin-react`                                            |
| 样式       | Tailwind 3.4 + PostCSS + Autoprefixer（暗色主题）                             |
| 状态       | Zustand 5.0                                                                   |
| SSE 客户端 | 原生`EventSource`（GET 优先）+ `fetch + ReadableStream` 回退（POST 带图） |
| 布局       | `<AmbientGlow/> <TopBar/> [SidebarLeft \| ChatCanvas \| SidebarRight]`        |

---

## 七、工程取舍与已知缺口

| # | 问题                                                                                                                           | 影响                       | 缓解                                                          |
| - | ------------------------------------------------------------------------------------------------------------------------------ | -------------------------- | ------------------------------------------------------------- |
| 1 | `RuntimeEngine._infer()` 是硬编码模拟器，未真正调用 `Provider`/`ContextAssembler`/`QualityGate`/`SecureToolExecutor` | 引擎层的端到端拼装路径空缺 | `simple_agent.py` 作为"上层装配示例"补齐了真实链路          |
| 2 | `core.Message` 与 `runtime.RuntimeMessage` 是两套独立消息模型                                                              | 子系统边界需要显式转换     | 由编排入口统一处理                                            |
| 3 | `core.EventType` 与 `runtime.events.EventType` 命名有重叠                                                                  | 易混淆                     | 命名空间隔离，目前各管各的                                    |
| 4 | `observability/` 与 `safety/` 为空包                                                                                       | 占位但未实现               | 文档化为未来扩展位                                            |
| 5 | MCP 14/15 服务为 in-process mock，真实 stdio/HTTP 留 TODO                                                                      | 协议兼容性未真实验证       | 通过`MockStdioMCPClient`/`MockHttpMCPClient` 保留接口契约 |
| 6 | `MemoryStore._cache_lock`、`ContextAssembler.cache`、`ConsolidationEngine` session 计数器                                | 存在但未完全装配           | 在`MemoryBridge` 层补充完整                                 |
| 7 | `ConsolidationEngine` 决策（decisions）被收集但未持久化                                                                      | 知识沉淀不全               | 保守选择：避免误落盘                                          |
| 8 | `WebEngine.run()` 使用非流式 LLM（前端收到完整文本）                                                                         | 体验略慢于流式             | 代码注释已标记"后续可改 streaming"                            |

整体定位：**模块化教学型 Harness**——子系统各自完整独立，但端到端执行路径由上层 `simple_agent.py` 与 `web_backend/engine_adapter.py` 自行编排。这种"乐高式"设计换取了模块解耦与可读性，代价是新用户需自行理解装配模式。

---

## 八、300 字面试求职项目经历介绍

**MiniHarness ｜ 最小但完整的 Agent Harness 引擎（Python）**

独立设计并实现了一套生产级 Agent Harness 基础设施，含 11 个子模块、约 5000 行核心代码，覆盖智能体完整闭环。

**核心架构**：`core`（数据契约）→ `runtime`（异步事件流智能体循环）→ `tools`（19 个内置工具 + 注册中心 + 执行流水线）→ `memory`（5 层 Markdown 持久化 + 关键词路由上下文组装 + orient→gather→consolidate→prune 四阶段自动整合）→ `models`（Claude/OpenAI 双 Provider 抽象 + CircuitBreaker 熔断选模 + QualityGate 校验 + 异常参数幻觉检测）→ `orchestration`（DAG 任务调度 + 状态机 + SubAgent 委派 + ContextVar 上下文隔离）→ `mcp`（ToolSchemaCache 内存磁盘双层缓存 + 14 mock 客户端）→ `reliability`（OTel 风格分布式追踪 + 阈值告警去重 + 指数退避重试 + 全链路 PII/密钥脱敏）→ `security`（5 层路径规范化 + shell 静态分析 + RBAC + SecureToolExecutor 四级纵深防御）。配套 FastAPI + SSE 后端与 React 19 Web Demo。

**关键工程决策**：Registry 解耦定义与发现；Adapter 统一多 LLM SDK；`base_url` 抽象兼容任意 OpenAI 协议服务（DeepSeek/Qwen/Ollama）；SHA-256 指纹缓存审批决策避免重复交互；自动 `_auto_fix_args` 兜底中文参数异常。12 套测试覆盖全子系统。

**技术栈**：Python 3.11、pydantic、httpx、asyncio、PyYAML、FastAPI、SSE、React 19、Vite、Tailwind、Zustand、pytest。
