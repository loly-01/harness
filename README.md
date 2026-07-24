# Harness Engineering Guide

一本关于 **Agent Harness（智能体外壳/脚手架）工程实践** 的开源指南，配套可运行的实战项目 **MiniHarness**。

## 项目简介

本仓库围绕"如何围绕一个大模型构建一个可生产、可观测、可控的 Agent 系统"这一主题展开，包含：

- **理论指南**：架构、运行时、工具层、记忆、模型集成、编排、MCP、安全、可靠性等核心主题
- **实战项目 `lab/`**：一个最小但完整的 Agent Harness 系统（`MiniHarness`），覆盖全书所有章节
- **Web 演示 `lab/frontend/` + `lab/web_backend/`**：可视化的 Chat UI，可与 MiniHarness 联动运行

## 目录结构

```
.
├── lab/                  # 实战项目 MiniHarness（详见 lab/README.md）
│   ├── mini_harness/     # 核心源码（core / runtime / tools / memory / models / orchestration / mcp ...）
│   ├── tests/            # 测试套件
│   ├── examples/         # 使用示例
│   ├── frontend/         # Web 前端（Vite + React + Tailwind）
│   ├── web_backend/      # Web 后端服务
│   └── start.py / start.sh
├── tools/                # 项目级辅助脚本
├── check_project_rules.py
└── PROJECT_ANALYSIS.md   # 项目分析报告
```

## 快速开始（MiniHarness）

```bash
cd lab
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env        # 填入你的 LLM API Key

python examples/simple_agent.py "读取 README.md 并总结项目"
pytest tests/ -v
```

兼容所有 OpenAI API 格式的 LLM 服务（OpenAI、DeepSeek、通义千问、Ollama 等）。

## 启动 Web 演示

```bash
cd lab
./start.sh                 # 或 python start.py
# 前端默认 http://localhost:5173 ，后端默认 http://localhost:8000
```

## 许可证

[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)