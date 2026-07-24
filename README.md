# Harness Engineering Guide

> 一本关于 **Agent Harness（智能体外壳 / 脚手架）工程实践** 的开源指南，配套可运行的实战项目 **MiniHarness**。

[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/License-CC%20BY--NC--SA%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by-nc-sa/4.0/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![LLM](https://img.shields.io/badge/LLM-OpenAI%20API%20Compatible-orange)](https://platform.openai.com/)

---

## 📖 项目简介

随着 LLM 能力的快速提升，如何围绕一个"原生只懂补全 token"的大模型，搭建一个**可生产、可观测、可控**的 Agent 系统，已成为新的工程范式。本仓库把这条工程范式拆成两层：

1. **理论指南**：覆盖架构、运行时、工具层、记忆、模型集成、编排、MCP、安全、可靠性、评估等核心主题
2. **实战项目 `lab/` —— MiniHarness**：一个最小但完整的 Agent Harness 参考实现，对应书中每一个章节

目标读者：AI 应用工程师、Agent 平台架构师、对 Agent 内部机制感兴趣的研究者。

---

## ✨ 核心特性

- 🧱 **完整模块划分**：core / runtime / tools / memory / models / orchestration / mcp / reliability / security / observability / safety
- 🔌 **OpenAI API 兼容**：支持 OpenAI、DeepSeek、通义千问、Ollama 等任何兼容服务
- 🛠️ **工具层设计**：注册表、执行流水线、类型系统、动态加载、MCP 集成
- 🧠 **多层记忆系统**：短期 / 长期记忆、上下文组装、自动整合
- 🤝 **多 Agent 编排**：状态机、子 Agent、委派工具
- 🌐 **MCP（Model Context Protocol）**：协议适配、Transport、Server 开发、集成模式
- 🔒 **安全护栏**：路径校验、权限沙箱、Guardrails
- 📊 **可观测性**：日志、追踪、监控、熔断
- 🎨 **可视化前端**：Vite + React + Tailwind 的 Chat Canvas，实时流式输出 + 工具调用卡片
- 🚀 **一键启动**：`./start.sh` 或 `python start.py` 自动启动前后端 + 打开浏览器

---

## 🏛️ 整体架构

```
┌──────────────────────────────────────────────────────────────────┐
│                        MiniHarness 系统                           │
│                                                                  │
│  ┌──────────┐   ┌──────────────┐   ┌─────────────┐   ┌────────┐ │
│  │  Web UI  │◀─▶│ Web Backend  │◀─▶│   Runtime   │◀─▶│  LLM   │ │
│  │ (React)  │   │  (FastAPI)   │   │ (Agent Loop)│   │ (API)  │ │
│  └──────────┘   └──────────────┘   └──────┬──────┘   └────────┘ │
│                                            │                     │
│                       ┌────────────────────┼─────────────────┐   │
│                       ▼                    ▼                 ▼   │
│                ┌──────────┐         ┌──────────┐       ┌────────┐│
│                │  Tools   │         │  Memory  │       │  MCP   ││
│                └──────────┘         └──────────┘       └────────┘│
│                       │                    │                 │   │
│                       └────────────────────┴─────────────────┘   │
│                                            │                     │
│                                  ┌─────────▼──────────┐          │
│                                  │ Orchestration /    │          │
│                                  │   Multi-Agent      │          │
│                                  └─────────┬──────────┘          │
│                                            │                     │
│                                  ┌─────────▼──────────┐          │
│                                  │  Reliability /     │          │
│                                  │  Security / Obs.   │          │
│                                  └────────────────────┘          │
└──────────────────────────────────────────────────────────────────┘
```

---

## 📂 目录结构

```
harness_engineering_guide/
├── README.md                       # 本文件
├── PROJECT_ANALYSIS.md             # 项目分析报告
├── check_project_rules.py          # 项目规范检查脚本
├── tools/                          # 项目级辅助工具
│
└── lab/                            # 实战项目：MiniHarness
    ├── README.md                   # 实战项目详细说明
    ├── pyproject.toml              # Python 项目配置和依赖
    ├── .env.example                # 环境变量示例
    ├── start.py                    # 一键启动脚本（Python 版，跨平台）
    ├── start.sh                    # 一键启动脚本（Shell 版）
    │
    ├── mini_harness/               # 核心源码包
    │   ├── core/                   # 第2章：核心接口、消息、事件
    │   ├── runtime/                # 第4章：运行时引擎、Agent Loop
    │   ├── tools/                  # 第5章：工具注册与执行
    │   ├── memory/                 # 第6章：记忆子系统
    │   ├── models/                 # 第7章：模型集成
    │   ├── orchestration/          # 第8章：多 Agent 编排
    │   ├── mcp/                    # 第9章：MCP 协议
    │   ├── reliability/            # 第11章：可靠性
    │   ├── security/               # 第12章：安全
    │   ├── observability/          # 可观测性（日志、追踪）
    │   ├── safety/                 # 安全护栏
    │   └── utils/                  # 通用工具函数
    │
    ├── tests/                      # 测试套件（pytest）
    │   └── unit/
    ├── examples/                   # 使用示例
    │
    ├── frontend/                   # Web 前端（Vite + React + Tailwind + Zustand）
    │   ├── src/
    │   │   ├── components/
    │   │   │   ├── chat/           # 聊天相关组件（消息、气泡、工具卡片）
    │   │   │   └── layout/         # 布局组件（侧栏、顶栏）
    │   │   ├── lib/                # API、Hooks、Store、类型
    │   │   ├── App.tsx
    │   │   └── main.tsx
    │   ├── package.json
    │   └── vite.config.ts
    │
    ├── web_backend/                # Web 后端（FastAPI）
    │   ├── server.py               # FastAPI 应用
    │   ├── engine_adapter.py       # 与 MiniHarness 引擎对接
    │   └── requirements.txt
    │
    └── mcp_servers.json            # MCP 服务器配置
```

---

## 🧩 模块 ↔ 章节对照表

| 模块                       | 对应章节            | 关键概念                                          |
| -------------------------- | ------------------- | ------------------------------------------------- |
| `mini_harness/core/`       | 第2章：架构全景     | 消息系统、工具接口、事件定义                      |
| `mini_harness/runtime/`    | 第4章：运行时引擎   | Agent Loop、流式事件、状态管理、漂移纠正          |
| `mini_harness/tools/`      | 第5章：工具层       | 工具注册、执行流水线、类型系统、动态加载          |
| `mini_harness/memory/`     | 第6章：记忆子系统   | 多层记忆、可写记忆、上下文组装、自动整合          |
| `mini_harness/models/`     | 第7章：模型集成     | 模型抽象、输出解析、质量门控、幻觉检测、推理预算  |
| `mini_harness/orchestration/` | 第8章：任务编排  | 状态机、子 Agent、委派工具                       |
| `mini_harness/mcp/`        | 第9章：MCP 集成     | 协议设计、Transport、Server 开发、集成模式        |
| `mini_harness/reliability/`| 第11章：可靠性      | 观测性、反馈回路、容错                            |
| `mini_harness/security/`   | 第12章：安全        | 威胁模型、权限沙箱、护栏、路径校验                |
| `mini_harness/observability/` | 工程基础设施     | 日志、指标、追踪                                  |
| `mini_harness/safety/`     | 工程基础设施        | 运行时安全护栏                                    |

---

## 🚀 快速开始

### 0. 前置要求

- Python **3.10+**
- Node.js **18+**（仅 Web 演示需要）
- 一个 OpenAI API 兼容的 LLM 服务端点（OpenAI / DeepSeek / 通义千问 / Ollama / vLLM...）

### 1. 命令行体验（MiniHarness）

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

### 2. 启动 Web 演示（前后端）

```bash
cd lab
./start.sh                        # 或 python start.py
```

启动脚本会自动：
1. 清理残留进程
2. 安装并构建前端（`npm install` + `npm run build`）
3. 启动后端 FastAPI（默认 `:8004`）
4. 提供前端静态服务（默认 `:5173`）
5. 验证 SSE 端到端可用
6. 用浏览器打开 `http://127.0.0.1:5173/`

常用参数：

```bash
python start.py --no-open         # 不自动打开浏览器
python start.py --stop            # 停止所有服务
BACKEND_PORT=9000 python start.py # 自定义后端端口
```

### 3. 配置环境变量（.env 关键项）

| 变量              | 说明                                     | 示例                                |
| ----------------- | ---------------------------------------- | ----------------------------------- |
| `LLM_API_KEY`     | LLM API Key                              | `sk-...`                            |
| `LLM_BASE_URL`    | OpenAI 兼容接口地址                      | `https://api.openai.com/v1`         |
| `LLM_MODEL`       | 模型名                                   | `gpt-4o-mini`                       |
| `WORKSPACE_DIR`   | Agent 可操作的目录                       | `./workspace`                       |
| `LOG_LEVEL`       | 日志级别                                 | `INFO`                              |

完整选项见 `lab/.env.example`。

---

## 🧪 开发

```bash
cd lab

# 安装开发依赖
pip install -e ".[dev]"

# 运行测试
pytest tests/ -v

# 代码规范
ruff check mini_harness tests
black mini_harness tests

# 项目规范检查
python ../check_project_rules.py
```

---

## 🗺️ 路线图

- [x] MiniHarness 全模块参考实现
- [x] Web 演示（Chat Canvas + 工具调用可视化）
- [x] MCP 集成示例
- [x] 多 Agent 委派
- [ ] 评估 Benchmark 套件
- [ ] 更完整的安全护栏（Guardrails）
- [ ] 分布式 Tracing（OpenTelemetry）
- [ ] 长任务断点续跑

---

## 🤝 贡献指南

欢迎提交 Issue 和 PR！

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/awesome-thing`
3. 提交变更：`git commit -m "feat: add awesome thing"`
4. 推送到你的 fork：`git push origin feature/awesome-thing`
5. 发起 Pull Request

代码风格：
- Python 遵循 PEP 8 + `ruff` + `black`
- 提交信息遵循 [Conventional Commits](https://www.conventionalcommits.org/)

---

## 📚 引用

如果你在研究或项目中使用本仓库，欢迎引用：

```bibtex
@misc{harness_engineering_guide,
  title  = {Harness Engineering Guide: A Practical Guide to Building Agent Harnesses},
  year   = {2026},
  url    = {https://github.com/loly-01/harness}
}
```

---

## 📄 许可证

本项目采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 许可证。

- ✅ 可分享、修改
- ✅ 可用于非商业用途
- ⚠️ 必须保留署名
- ⚠️ 衍生作品需使用相同许可证
- ❌ 不得用于商业目的

如需商业授权，请联系作者。

---

## 🙏 致谢

- OpenAI / Anthropic / DeepSeek / 通义千问 / Ollama 等 LLM 提供方
- MCP（Model Context Protocol）社区
- 所有为 Agent 工程化做出贡献的开源项目