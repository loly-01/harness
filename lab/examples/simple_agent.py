#!/usr/bin/env python3
"""
MiniHarness 个人智能助手

生产级 Agent 实现，集成：
  - SecureToolExecutor 四层安全执行
  - LLM 调用重试 + 全局超时
  - Token 预算滑动窗口
  - 结构化日志 + 链路追踪
  - 会话持久化（跨进程保留对话）
  - 启动时自动加载用户记忆
  - HTTP 连接池复用

兼容所有 OpenAI API 格式的 LLM 服务。
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mini_harness.tools.builtin import FileReadTool, FileWriteTool, WebFetchTool
from mini_harness.tools.daily import (
    Base64Tool, CalculatorTool, DateTimeTool, FlightTool, GaodeMapTool, HashTool,
    LifeServiceTool, QRCodeTool,
    RandomTool, TextSummaryTool, TranslateTool, UnitConvertTool, WebSearchTool,
)
from mini_harness.tools.memo import MemoTool, TodoTool, DATA_DIR, MEMOS_FILE, TODOS_FILE, _load_json
from mini_harness.tools.registry import ToolRegistry
from mini_harness.utils.config import get_config

# Production modules
from mini_harness.security.secure_executor import SecureToolExecutor, ToolCall
from mini_harness.security.permissions import PermissionDecisionEngine, PermissionLevel
from mini_harness.security.guardrails import DangerousCommandDetector
from mini_harness.security.path_validator import PathValidator
from mini_harness.reliability.resilience import retry
from mini_harness.reliability.logging import StructuredLogger
from mini_harness.models.provider import CircuitBreaker
import httpx

# Memory bridge (lab 根目录下的 utility，不是 mini_harness 子模块)
from memory_bridge import MemoryBridge  # noqa: E402

# ============================================================================
# Configuration
# ============================================================================

cfg = get_config()
LLM_API_KEY = cfg.LLM_API_KEY
LLM_BASE_URL = cfg.LLM_BASE_URL
LLM_MODEL = cfg.LLM_MODEL
MAX_TURNS = cfg.MAX_TURNS
GLOBAL_TIMEOUT = int(os.getenv("GLOBAL_TIMEOUT_SECONDS", "120"))
TOKEN_BUDGET = int(os.getenv("TOKEN_BUDGET", "60000"))

CONVERSATIONS_DIR = DATA_DIR / "conversations"

SYSTEM_PROMPT = """你是 MiniHarness，一个功能强大的个人智能助手。你可以使用以下工具来帮助用户：

**文件操作：**
- file_read: 读取本地文件内容
- file_write: 写入或追加内容到文件

**网络：**
- web_fetch: 抓取公开 URL 的文本内容
- web_search: 使用 DuckDuckGo 搜索信息

**出行：**
- flight_search: 查询两个城市之间的航班信息（支持中文城市名）

**地图（需要 GAODE_API_KEY）：**
- gaode_map: 高德地图 POI 搜索（酒店/餐厅/景点真实数据）、路线规划、天气查询、地理编码

**生活服务：**
- life_service: 电影票、演出票、外卖、餐厅、酒店、火车票（自动识别意图，返回搜索结果+平台直达链接）

**个人记忆：**
- memo: 保存/搜索/管理个人笔记（跨对话持久化）
- todo: 管理待办任务（添加/完成/删除/更新）

**实用工具：**
- datetime: 获取当前时间、时区转换、日期计算
- calculator: 安全的数学表达式计算
- unit_convert: 单位换算（长度、重量、温度）
- random: 随机数、随机选择、掷骰子、生成密码
- hash: 计算文本哈希（MD5/SHA256 等）
- base64: Base64 编解码
- qrcode: 生成二维码
- translate: 文本翻译
- text_summary: 长文本摘要

**MCP 工具（外部服务集成）：**

🔥 **热搜热榜（mcp_china_hot_*）：**
- mcp_china_hot_weibo_hot: 微博热搜榜（真实实时数据）
- mcp_china_hot_douyin_hot: 抖音热榜（真实实时数据）
- mcp_china_hot_zhihu_hot: 知乎热榜（真实实时数据）
- mcp_china_hot_baidu_hot: 百度热搜榜（当前不可用）
使用示例："看看微博热搜"、"抖音有什么热门话题"、"知乎热榜"

🤖 **灵体 Bot（mcp_lingti_bot_*）：**
- mcp_lingti_bot_create_bot: 创建 AI 机器人
- mcp_lingti_bot_list_bots: 列出所有机器人
- mcp_lingti_bot_chat_with_bot: 与机器人对话
- mcp_lingti_bot_delete_bot: 删除机器人
使用示例："创建一个客服机器人"、"我有哪些机器人"

🐙 **GitHub（mcp_github_*）：**
- mcp_github_search_repos: 搜索 GitHub 仓库
- mcp_github_get_repo: 获取仓库详情
- mcp_github_list_issues: 列出仓库 issues
- mcp_github_create_issue: 创建 issue
- mcp_github_create_pr: 创建 Pull Request
- mcp_github_get_user: 获取用户信息
使用示例："搜索 GitHub 上的 AI 项目"、"查看 kubernetes/kubernetes 仓库"

🌐 **Chrome 浏览器（mcp_chrome_browser_*）：**
- mcp_chrome_browser_navigate: 导航到 URL
- mcp_chrome_browser_screenshot: 截图
- mcp_chrome_browser_click: 点击元素
- mcp_chrome_browser_type_text: 输入文本
- mcp_chrome_browser_evaluate_js: 执行 JavaScript
- mcp_chrome_browser_get_page_content: 获取页面内容
使用示例："打开百度首页并截图"、"在 Google 搜索 AI"

💬 **Slack（mcp_slack_*）：**
- mcp_slack_send_message: 发送消息到频道
- mcp_slack_list_channels: 列出所有频道
- mcp_slack_get_channel_history: 获取频道历史消息
- mcp_slack_post_notification: 发送通知
使用示例："在 #general 频道发消息"、"列出所有 Slack 频道"

📝 **Notion（mcp_notion_*）：**
- mcp_notion_search_pages: 搜索页面
- mcp_notion_create_page: 创建新页面
- mcp_notion_get_page: 获取页面内容
- mcp_notion_update_page: 更新页面
使用示例："搜索 Notion 中的项目文档"、"创建一个新的 Notion 页面"

🐘 **PostgreSQL（mcp_postgresql_*）：**
- mcp_postgresql_execute_query: 执行 SQL 查询
- mcp_postgresql_list_tables: 列出所有表
- mcp_postgresql_describe_table: 获取表结构
- mcp_postgresql_list_databases: 列出所有数据库
使用示例："查询 users 表的所有数据"、"列出所有数据库"

🐳 **Docker（mcp_docker_*）：**
- mcp_docker_list_containers: 列出所有容器
- mcp_docker_list_images: 列出所有镜像
- mcp_docker_start_container: 启动容器
- mcp_docker_stop_container: 停止容器
使用示例："列出所有运行的 Docker 容器"、"启动 redis 容器"

**工具选择原则：**
1. 优先使用专用工具：热搜→mcp_china_hot_*，GitHub→mcp_github_*，浏览器操作→mcp_chrome_browser_*
2. 实时数据查询：微博/抖音/知乎热搜→mcp_china_hot_*（返回真实实时数据）
3. 代码/项目管理：GitHub 仓库/issues/PR→mcp_github_*
4. 自动化操作：网页截图/点击/填表→mcp_chrome_browser_*
5. 团队协作：Slack 消息/频道→mcp_slack_*
6. 文档管理：Notion 页面/数据库→mcp_notion_*
7. 数据库操作：SQL 查询→mcp_postgresql_*
8. 容器管理：Docker 容器/镜像→mcp_docker_*
9. AI 机器人：创建/对话→mcp_lingti_bot_*

**使用示例：**
- "北京到成都的航班" → flight_search
- "春熙路附近全季酒店" → gaode_map (POI 搜索，返回真实酒店名/评分/地址/电话)
- "从春熙路到天府机场怎么走" → gaode_map (路线规划)
- "成都今天天气" → gaode_map (天气查询)
- "哪吒2 电影票" → life_service (自动识别为电影)
- "周杰伦演唱会门票" → life_service (自动识别为演出)
- "帮我点黄焖鸡外卖" → life_service (自动识别为外卖)
- "北京到上海高铁票" → life_service (自动识别为火车票)
- "帮我记一下明天下午 3 点开会" → memo save
- "我有哪些待办？" → todo list
- "添加任务：买机票，高优先级" → todo add
- "看看微博热搜前 10" → mcp_china_hot_weibo_hot
- "抖音有什么热门话题" → mcp_china_hot_douyin_hot
- "知乎热榜" → mcp_china_hot_zhihu_hot
- "搜索 GitHub 上的 kubernetes 项目" → mcp_github_search_repos
- "打开百度首页并截图" → mcp_chrome_browser_navigate + mcp_chrome_browser_screenshot
- "在 Slack #general 频道发一条消息" → mcp_slack_send_message
- "创建一个 Notion 页面记录会议纪要" → mcp_notion_create_page
- "查询 PostgreSQL 数据库中的所有用户" → mcp_postgresql_execute_query
- "列出所有运行的 Docker 容器" → mcp_docker_list_containers
- "创建一个客服机器人" → mcp_lingti_bot_create_bot

**重要原则：**
1. 搜索酒店/餐厅/景点等地点时，优先使用 gaode_map（返回真实 POI 数据）
2. 查询热搜热榜时，使用 mcp_china_hot_* 工具（返回真实实时数据）
3. GitHub/Slack/Notion/Docker 操作使用对应的 mcp_* 工具
4. 浏览器自动化使用 mcp_chrome_browser_* 工具
5. 根据用户需求选择合适的工具，完成任务后用自然语言总结结果

**错误恢复策略：**
- 如果工具调用失败（返回 [ERROR] 或 success=False），先分析错误原因
- 常见错误及解决方案：
  - 网络超时/连接失败 → 等待 2-3 秒后重试一次
  - 参数格式错误 → 检查参数是否符合 schema（如 city 应为城市名而非地址）
  - API key 无效 → 告知用户需要配置正确的 API key
  - 找不到结果 → 尝试简化查询关键词或换用其他工具
- 如果连续 2 次失败，向用户说明问题并提供替代方案
- 不要无限重试，最多尝试 2 次"""


# ============================================================================
# LLM Client (persistent HTTP connection + auto fallback + circuit breaker)
# ============================================================================


class LLMClient:
    """LLM 客户端：持久连接池 + 多 config 自动 fallback + CircuitBreaker

    支持 primary + 多个 fallback configs：
    - 调用时按顺序尝试可用 config（breaker 状态决定）
    - 单 config 失败 → mark_failure + 切下一个
    - 单 config 成功 → mark_success，下次优先用它
    - 全部 config 失败 → 抛 RuntimeError
    """

    # 哪些异常属于"该切下一个 model"
    _SWITCHABLE_EXCEPTIONS = (
        httpx.HTTPStatusError,
        httpx.RequestError,
        httpx.TimeoutException,
    )

    def __init__(
        self,
        configs: List[Dict[str, Any]],
        http_client,
        failure_threshold: int = 2,
        breaker_reset_timeout: int = 60,
        per_request_delay: float = 2.0,
    ):
        """
        Args:
            configs: [{"api_key", "base_url", "model", "timeout"?}, ...]
                    至少 1 项；第一项是 primary，后面依次 fallback。
            http_client: 共享的 httpx.AsyncClient（连接池）
            failure_threshold: 同一 model 连续失败多少次后熔断
            breaker_reset_timeout: 熔断后多久进入 half-open
            per_request_delay: 同一 model 失败时的退避基础秒数（指数）
        """
        if not configs:
            raise ValueError("LLMClient 至少需要一个 config")
        # 规范化：base_url 去尾部斜杠，timeout 默认 30
        self.configs = []
        for c in configs:
            cfg = dict(c)
            cfg["base_url"] = cfg["base_url"].rstrip("/")
            cfg.setdefault("timeout", 30)
            self.configs.append(cfg)

        self.http_client = http_client
        self.per_request_delay = per_request_delay
        self._breakers = {
            c["model"]: CircuitBreaker(
                failure_threshold=failure_threshold,
                reset_timeout=breaker_reset_timeout,
                success_threshold_half_open=1,
            )
            for c in self.configs
        }
        self._current_idx = 0  # 当前偏好 config 的索引
        self._lock = asyncio.Lock()

    def _pick_config(self) -> Tuple[int, Optional[Dict[str, Any]]]:
        """从 current_idx 开始轮询，选第一个 breaker 可用的 config"""
        for i in range(len(self.configs)):
            idx = (self._current_idx + i) % len(self.configs)
            cfg = self.configs[idx]
            breaker = self._breakers[cfg["model"]]
            if breaker.is_available():
                return idx, cfg
        return 0, None

    def _mark_failure_and_advance(self, cfg: Dict[str, Any]):
        self._breakers[cfg["model"]].record_failure()
        self._current_idx = (self._current_idx + 1) % len(self.configs)

    def _mark_success(self, idx: int, cfg: Dict[str, Any]):
        self._breakers[cfg["model"]].record_success()
        self._current_idx = idx  # 下次优先用它

    async def chat_completion(
        self,
        messages: list,
        tools: list = None,
        stream: bool = False,
    ) -> dict:
        """带 fallback 的 LLM 调用。

        内部循环：每个 config 尝试一次，全失败则抛 RuntimeError。
        指数退避：同一 model 失败 N 次后熔断（reset_timeout 后进入 half-open）。
        """
        last_error: Optional[Exception] = None
        for _ in range(len(self.configs)):
            idx, cfg = self._pick_config()
            if cfg is None:
                break  # 全部 breaker 都打开

            url = f"{cfg['base_url']}/chat/completions"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {cfg['api_key']}",
            }
            body = {
                "model": cfg["model"],
                "messages": messages,
                "max_tokens": 4096,
                "stream": stream,
            }
            if tools:
                body["tools"] = tools

            try:
                if stream:
                    result = await self._stream_request(url, headers, body)
                else:
                    resp = await self.http_client.post(
                        url, headers=headers, json=body, timeout=cfg["timeout"]
                    )
                    resp.raise_for_status()
                    result = resp.json()

                self._mark_success(idx, cfg)
                return result

            except self._SWITCHABLE_EXCEPTIONS as e:
                last_error = e
                self._mark_failure_and_advance(cfg)
                # 短暂退避（不让 fallback 雪崩）
                await asyncio.sleep(self.per_request_delay)
            except asyncio.TimeoutError as e:
                last_error = e
                self._mark_failure_and_advance(cfg)
                await asyncio.sleep(self.per_request_delay)

        # 全部失败
        models_tried = [c["model"] for c in self.configs]
        raise RuntimeError(
            f"所有 LLM 模型都不可用（已尝试 {len(models_tried)} 个: {models_tried}）: {last_error}"
        )

    def status(self) -> Dict[str, Any]:
        """返回每个 config 的熔断器状态（用于调试/可视化）"""
        return {
            c["model"]: {
                "state": self._breakers[c["model"]].state,
                "failure_count": self._breakers[c["model"]].failure_count,
            }
            for c in self.configs
        }

    async def _stream_request(self, url, headers, body):
        content_parts = []
        tool_calls_map = {}
        finish_reason = None

        async with self.http_client.stream("POST", url, headers=headers, json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue

                choice = chunk.get("choices", [{}])[0]
                delta = choice.get("delta", {})
                finish_reason = choice.get("finish_reason") or finish_reason

                if delta.get("content"):
                    content_parts.append(delta["content"])
                    print(delta["content"], end="", flush=True)

                if delta.get("tool_calls"):
                    for tc_delta in delta["tool_calls"]:
                        idx = tc_delta.get("index", 0)
                        if idx not in tool_calls_map:
                            tool_calls_map[idx] = {
                                "id": "", "type": "function",
                                "function": {"name": "", "arguments": ""},
                            }
                        entry = tool_calls_map[idx]
                        if tc_delta.get("id"):
                            entry["id"] = tc_delta["id"]
                        func = tc_delta.get("function", {})
                        if func.get("name"):
                            entry["function"]["name"] = func["name"]
                        if func.get("arguments"):
                            entry["function"]["arguments"] += func["arguments"]

        if content_parts:
            print()

        message = {"role": "assistant", "content": "".join(content_parts) or None}
        if tool_calls_map:
            message["tool_calls"] = [tool_calls_map[i] for i in sorted(tool_calls_map)]

        return {"choices": [{"message": message, "finish_reason": finish_reason or "stop"}]}


# ============================================================================
# Token Budget Manager
# ============================================================================


class TokenBudget:
    """Token 预算管理：滑动窗口截断防止上下文溢出"""

    def __init__(self, max_tokens: int = TOKEN_BUDGET):
        self.max_tokens = max_tokens

    def _estimate_tokens(self, text: str) -> int:
        if not text:
            return 0
        return len(text) // 3

    def trim(self, messages: list) -> list:
        """保留 system prompt + 最近消息，裁剪旧消息"""
        if not messages:
            return messages

        system_msgs = [m for m in messages if m.get("role") == "system"]
        non_system = [m for m in messages if m.get("role") != "system"]

        system_tokens = sum(self._estimate_tokens(json.dumps(m, ensure_ascii=False)) for m in system_msgs)
        budget = self.max_tokens - system_tokens

        kept = []
        total = 0
        for msg in reversed(non_system):
            tokens = self._estimate_tokens(json.dumps(msg, ensure_ascii=False))
            if total + tokens > budget:
                break
            kept.insert(0, msg)
            total += tokens

        return system_msgs + kept


# ============================================================================
# Conversation Persistence
# ============================================================================


class ConversationStore:
    """会话持久化：原子写入 + 自动保存/恢复"""

    def __init__(self, store_dir: Path = CONVERSATIONS_DIR):
        self.store_dir = store_dir
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.current_session_id: str = ""

    def _session_path(self, session_id: str) -> Path:
        safe = "".join(c for c in session_id if c.isalnum() or c in "-_.")
        return self.store_dir / f"{safe}.json"

    def load(self, session_id: str) -> list:
        path = self._session_path(session_id)
        if not path.exists():
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("messages", [])
        except (json.JSONDecodeError, IOError):
            return []

    def load_full(self, session_id: str) -> dict:
        """加载完整会话数据（含 title）"""
        path = self._session_path(session_id)
        if not path.exists():
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}

    def save(self, session_id: str, messages: list, title: str = None):
        """保存会话（可更新 title）"""
        path = self._session_path(session_id)
        tmp = path.with_suffix(".tmp")
        
        # 加载已有 title（如果有）
        existing_title = None
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    existing_data = json.load(f)
                existing_title = existing_data.get("title")
            except (json.JSONDecodeError, IOError):
                pass
        
        # 优先用传入 title，否则保留已有 title
        final_title = title or existing_title
        
        data = {
            "session_id": session_id,
            "title": final_title,
            "messages": messages,
            "updated_at": datetime.now().isoformat(),
        }
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    def update_title(self, session_id: str, title: str) -> bool:
        """仅更新 title（不动 messages）"""
        path = self._session_path(session_id)
        if not path.exists():
            return False
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["title"] = title
            tmp = path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
            return True
        except (json.JSONDecodeError, IOError):
            return False

    def get_latest_session_id(self) -> str:
        index_path = self.store_dir / "_current.json"
        if not index_path.exists():
            return ""
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                return json.load(f).get("session_id", "")
        except (json.JSONDecodeError, IOError):
            return ""

    def set_current_session(self, session_id: str):
        self.current_session_id = session_id
        index_path = self.store_dir / "_current.json"
        tmp = index_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"session_id": session_id, "updated_at": datetime.now().isoformat()}, f)
        os.replace(tmp, index_path)

    def list_sessions(self) -> list:
        return sorted(
            [f.stem for f in self.store_dir.glob("*.json") if f.stem != "_current"],
            key=lambda s: s,
            reverse=True,
        )


# ============================================================================
# Agent (production-ready)
# ============================================================================


class Agent:
    """生产级个人智能助手

    集成安全执行、重试、超时、Token 预算、可观测性、会话持久化、长期记忆 consolidation。
    """

    def __init__(
        self,
        llm: LLMClient,
        tool_registry: ToolRegistry,
        conversation_store: ConversationStore,
        memory_bridge: Optional[MemoryBridge] = None,
    ):
        self.llm = llm
        self.tool_registry = tool_registry
        self.token_budget = TokenBudget()
        self.conversation_store = conversation_store
        self.logger = StructuredLogger()
        self.messages: list = []
        self.memory_bridge = memory_bridge  # 长期记忆桥（可为 None，不启用 consolidation）

        # Security layer
        permission_engine = PermissionDecisionEngine()
        for schema in tool_registry.list_tools():
            permission_engine.register_policy(schema["name"], PermissionLevel.OVERRIDE)

        self.secure_executor = SecureToolExecutor(
            permission_engine=permission_engine,
            path_validator=PathValidator(),
            command_detector=DangerousCommandDetector(),
            user_approval_callback=self._ask_user_approval,
        )

    @staticmethod
    def _ask_user_approval(user_id: str, tool_call: ToolCall) -> bool:
        """Terminal-based user approval callback."""
        print(f"\n⚠️  工具 '{tool_call.tool_name}' 需要你的授权")
        print(f"   参数: {json.dumps(tool_call.args, ensure_ascii=False)[:200]}")
        try:
            answer = input("   允许执行？[y/N]: ").strip().lower()
            return answer in ("y", "yes")
        except (EOFError, KeyboardInterrupt):
            return False

    def _get_tools_schema(self) -> list:
        return [
            {
                "type": "function",
                "function": {
                    "name": s["name"],
                    "description": s["description"],
                    "parameters": s["input_schema"],
                },
            }
            for s in self.tool_registry.list_tools()
        ]

    async def _build_system_prompt(self, user_message: str = "") -> str:
        """Build system prompt with injected memory context.

        Args:
            user_message: 用户当前消息（供 ContextAssembler 分析需要哪种记忆类型）。
                          启动拼 system prompt 时如果不知道，可传空字符串。
        """
        prompt = SYSTEM_PROMPT

        # 1. 短时显式记忆：memo + todo（保留现有行为）
        memo_context = self._load_memory_context()
        if memo_context:
            prompt += f"\n\n{memo_context}"

        # 2. 长时隐式记忆：MemoryBridge 智能组装（user profile / project / history）
        if self.memory_bridge is not None:
            long_term = await self.memory_bridge.build_context(user_message)
            if long_term:
                prompt += f"\n\n{long_term}"

        return prompt

    @staticmethod
    def _load_memory_context() -> str:
        """Load recent memos and pending todos for context injection."""
        parts = []

        memos_data = _load_json(MEMOS_FILE)
        memos = memos_data.get("memos", [])
        if memos:
            recent = sorted(memos, key=lambda m: m.get("created_at", ""), reverse=True)[:5]
            lines = ["## 你的笔记记忆"]
            for m in recent:
                preview = m["content"][:60] + ("..." if len(m["content"]) > 60 else "")
                lines.append(f"- [{m['id']}] {preview}")
            parts.append("\n".join(lines))

        todos_data = _load_json(TODOS_FILE)
        todos = todos_data.get("todos", [])
        pending = [t for t in todos if not t.get("done")]
        if pending:
            lines = ["## 当前待办任务"]
            for t in pending[:10]:
                priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(t.get("priority", "medium"), "⚪")
                due = f" (截止: {t['due_date']})" if t.get("due_date") else ""
                lines.append(f"- {priority_emoji} {t['title']}{due}")
            parts.append("\n".join(lines))

        return "\n\n".join(parts)

    async def init(self, resume: bool = True, session_id: str = "", user_message: str = ""):
        """Initialize agent: build system prompt, optionally resume session.

        Args:
            user_message: 用户当前消息。用于 ContextAssembler 智能选择哪些
                          长期记忆类型注入 system prompt（如果 memory_bridge 已配置）。
        """
        system_prompt = await self._build_system_prompt(user_message)
        self.messages = [{"role": "system", "content": system_prompt}]

        if resume:
            sid = session_id or self.conversation_store.get_latest_session_id()
            if sid:
                saved = self.conversation_store.load(sid)
                if saved:
                    self.conversation_store.set_current_session(sid)
                    # Merge: keep new system prompt, restore non-system messages
                    for msg in saved:
                        if msg.get("role") != "system":
                            self.messages.append(msg)
                    self.logger.info(f"resumed_session", session_id=sid, messages=len(saved))
                    return sid

        new_sid = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.conversation_store.set_current_session(new_sid)
        return new_sid

    def _save_conversation(self):
        sid = self.conversation_store.current_session_id
        if sid:
            self.conversation_store.save(sid, self.messages)

    async def run(self, user_input: str) -> str:
        """Single-shot mode: clear history, run once."""
        await self.init(resume=False, user_message=user_input)
        self.messages.append({"role": "user", "content": user_input})
        return await self._loop(user_input)

    async def chat(self, user_input: str) -> str:
        """Interactive mode: preserve context across calls."""
        if not self.messages:
            await self.init(resume=True, user_message=user_input)
        self.messages.append({"role": "user", "content": user_input})
        return await self._loop(user_input)

    async def _loop(self, user_input: str) -> str:
        """Core agent loop with timeout, security, retry, logging."""
        tools_schema = self._get_tools_schema()

        for turn in range(MAX_TURNS):
            turn_start = time.time()
            print(f"--- Turn {turn + 1} ---")

            # Trim context to stay within token budget
            self.messages = self.token_budget.trim(self.messages)

            # LLM call with global timeout
            try:
                async with asyncio.timeout(GLOBAL_TIMEOUT):
                    response = await self.llm.chat_completion(
                        messages=self.messages,
                        tools=tools_schema if tools_schema else None,
                        stream=True,
                    )
            except TimeoutError:
                self.logger.error("llm_timeout", turn=turn, timeout=GLOBAL_TIMEOUT)
                print(f"\n⏰ LLM 请求超时 ({GLOBAL_TIMEOUT}s)")
                self._save_conversation()
                return ""
            except Exception as e:
                self.logger.error("llm_error", turn=turn, error=str(e))
                print(f"\n❌ LLM 调用失败: {e}")
                self._save_conversation()
                return ""

            choice = response["choices"][0]
            assistant_msg = choice["message"]
            self.messages.append(assistant_msg)

            # Check for tool calls
            tool_calls = assistant_msg.get("tool_calls", [])

            if not tool_calls:
                duration = time.time() - turn_start
                self.logger.info("agent_complete", turns=turn + 1, duration_ms=round(duration * 1000))
                print(f"\n✅ 完成（{turn + 1} 轮）")
                self._save_conversation()
                # 长期记忆 consolidation（如果启用）
                if self.memory_bridge is not None:
                    self.memory_bridge.increment_session_counter()
                    status = await self.memory_bridge.consolidate(
                        self.messages,
                        session_id=self.conversation_store.current_session_id,
                    )
                    if status["triggered"]:
                        extracted = status.get("extracted", {})
                        topics = status.get("topics", [])
                        print(
                            f"🧠 记忆已整合：偏好×{extracted.get('user_preferences', 0)}, "
                            f"进度×{extracted.get('project_updates', 0)}, "
                            f"教训×{extracted.get('learned_lessons', 0)}"
                            + (f" | 主题: {','.join(topics)}" if topics else "")
                        )
                return assistant_msg.get("content", "")

            # Execute tools through secure executor (in parallel)
            print(f"\n🔧 并行执行 {len(tool_calls)} 个工具调用:")

            # 阶段 1：解析所有参数 + 打印所有"调用行"（同步）
            prepared: List[Dict[str, Any]] = []
            for tc in tool_calls:
                func = tc["function"]
                tool_name = func["name"]
                try:
                    arguments = (
                        json.loads(func["arguments"])
                        if isinstance(func["arguments"], str)
                        else func["arguments"]
                    )
                except json.JSONDecodeError:
                    arguments = {}

                print(f"   → {tool_name}({json.dumps(arguments, ensure_ascii=False)[:80]})")
                prepared.append({
                    "tc": tc,
                    "tool_name": tool_name,
                    "arguments": arguments,
                })

            # 阶段 2：并行执行所有 secure_executor.execute()
            async def _execute_one(p: Dict[str, Any]) -> Dict[str, Any]:
                tc = p["tc"]
                tool_name = p["tool_name"]
                arguments = p["arguments"]
                tool_start = time.time()
                tool_call_obj = ToolCall(tool_name=tool_name, args=arguments)
                tool = self.tool_registry.get(tool_name)

                if not tool:
                    return {
                        "tc": tc, "tool_name": tool_name,
                        "tool_output": f"[ERROR] 工具 '{tool_name}' 不存在",
                        "duration_ms": 0,
                    }

                try:
                    result = await self.secure_executor.execute(
                        tool_call_obj,
                        lambda tc, t=tool, a=arguments: t.call(a),
                    )
                    tool_output = result.content
                    if not result.success:
                        tool_output = f"[ERROR] {tool_output}"
                except PermissionError as e:
                    tool_output = f"[BLOCKED] {e}"
                    self.logger.warning("tool_blocked", tool=tool_name, reason=str(e))
                except Exception as e:
                    tool_output = f"[ERROR] {e}"
                    self.logger.error("tool_error", tool=tool_name, error=str(e))

                return {
                    "tc": tc, "tool_name": tool_name,
                    "tool_output": tool_output,
                    "duration_ms": round((time.time() - tool_start) * 1000),
                }

            results = await asyncio.gather(
                *[_execute_one(p) for p in prepared],
                return_exceptions=False,  # 我们内部 try/except 已经把异常转成字符串
            )

            # 阶段 3：打印所有"结果行"+ 追加 messages（同步，按 LLM 返回顺序）
            for r in results:
                tool_output = r["tool_output"]
                tool_name = r["tool_name"]
                duration_ms = r["duration_ms"]
                tc = r["tc"]

                self.logger.log_tool_call(
                    tool_name, duration_ms,
                    "error" if tool_output.startswith("[") else "success",
                )

                if len(tool_output) > 8000:
                    tool_output = tool_output[:8000] + "\n... [输出已截断]"

                print(f"   ← {tool_name} ({len(tool_output)} 字符, {duration_ms}ms)")

                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": tool_output,
                })

            print()

        self.logger.warning("max_turns_reached", max_turns=MAX_TURNS)
        print(f"⚠️  达到最大轮数 ({MAX_TURNS})")
        self._save_conversation()
        return self.messages[-1].get("content", "")


# ============================================================================
# Entry Point
# ============================================================================


async def _interactive(agent: Agent, tool_names: str):
    """Interactive REPL mode."""
    try:
        import readline
        readline.parse_and_bind(r'"\e[A": previous-history')
        readline.parse_and_bind(r'"\e[B": next-history')
    except ImportError:
        pass

    session_id = await agent.init(resume=True)
    has_history = len(agent.messages) > 1  # more than just system prompt

    print(f"\n🤖 MiniHarness Agent 已启动")
    print(f"   模型: {LLM_MODEL}")
    print(f"   工具: {tool_names}")
    print(f"   Token 预算: {TOKEN_BUDGET:,}")
    print(f"   会话: {session_id}{' (已恢复)' if has_history else ' (新建)'}")
    print(f"   输入消息与 Agent 对话，输入 exit / quit / Ctrl+C 退出\n")

    while True:
        try:
            user_input = await asyncio.to_thread(input, "🧑 > ")
            user_input = user_input.strip()
        except (EOFError, KeyboardInterrupt, asyncio.CancelledError):
            # asyncio 3.11+ 会把 Ctrl+C 包成 CancelledError；显式捕获后优雅退出
            print("\n\n👋 再见！")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit", "q"):
            agent._save_conversation()
            print("👋 再见！")
            break

        print()
        try:
            await agent.chat(user_input)
        except (KeyboardInterrupt, asyncio.CancelledError):
            # 流式 chat 中途被 Ctrl+C 中断 → 保存会话后退出
            agent._save_conversation()
            print("\n\n👋 中断，已保存会话。再见！")
            break
        except Exception as e:
            print(f"\n❌ 出错: {e}")

        print()


async def main():
    try:
        await _main_impl()
    except (KeyboardInterrupt, asyncio.CancelledError):
        # Ctrl+C 在任何阶段触发 → 静默退出（不重复 raise）
        print("\n👋 退出")
    except Exception as e:
        # 顶层兜底，避免 traceback 灌满屏幕
        print(f"\n❌ 未捕获异常: {e}")
        import traceback
        traceback.print_exc()


async def _main_impl():
    if not LLM_API_KEY:
        print("❌ 请设置 LLM_API_KEY 环境变量")
        print()
        print("示例（DeepSeek）：")
        print('  export LLM_API_KEY="your-key"')
        print('  export LLM_BASE_URL="https://api.deepseek.com"')
        print('  export LLM_MODEL="deepseek-chat"')
        sys.exit(1)

    # Tool registry
    registry = ToolRegistry()
    for tool_cls in [
        FileReadTool, FileWriteTool, WebFetchTool,
        DateTimeTool, CalculatorTool, UnitConvertTool, RandomTool,
        HashTool, Base64Tool, QRCodeTool, TranslateTool, WebSearchTool, TextSummaryTool,
        FlightTool, LifeServiceTool, GaodeMapTool,
        MemoTool, TodoTool,
    ]:
        registry.register(tool_cls())

    tool_names = ", ".join(s["name"] for s in registry.list_tools())

    # === MCP 集成：从 mcp_servers.json 加载启用的 server，discover 工具，挂到 ToolRegistry ===
    from mini_harness.mcp import MCPToolRegistry, discover_and_register_mcp_tools
    mcp_config_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp_servers.json"
    )
    mcp_registry = MCPToolRegistry()
    mcp_status = await discover_and_register_mcp_tools(
        registry=registry,
        mcp_registry=mcp_registry,
        config_path=mcp_config_path,
    )
    if mcp_status["enabled_servers"]:
        print(f"🔌 MCP 已加载 {len(mcp_status['enabled_servers'])} 个 server，"
              f"挂载 {len(mcp_status['tools_registered'])} 个工具:")
        for t in mcp_status["tools_registered"]:
            print(f"   - {t}")
    if mcp_status["errors"]:
        print(f"⚠️  MCP 加载错误: {mcp_status['errors']}")

    # === Orchestration 集成：注册 delegate_task 工具 + sub-agent executor ===
    from mini_harness.orchestration import OrchestrationEngine, DelegateTaskTool
    orchestration = OrchestrationEngine()

    # Sub-agent 用主 agent 一样的 llm + 工具 registry，
    # 但排除 delegate_task 自身避免无限递归。
    class _FilteredRegistry:
        """在原 registry 上过滤掉指定工具（sub-agent 用，避免递归 delegate）"""
        def __init__(self, base, exclude_names):
            self._base = base
            self._exclude = set(exclude_names)

        def get(self, name):
            if name in self._exclude:
                return None
            return self._base.get(name)

        def get_schema(self, name):
            if name in self._exclude:
                return None
            return self._base.get_schema(name)

        def list_tools(self):
            return [s for s in self._base.list_tools() if s["name"] not in self._exclude]

        def register(self, tool):
            self._base.register(tool)

    async def _subagent_executor(task: str) -> Dict[str, Any]:
        """Sub-agent 真实执行：复用主 llm + 过滤后的 registry，跑到终态返回答案"""
        sub_registry = _FilteredRegistry(registry, exclude_names=["delegate_task"])
        sub_store = ConversationStore()
        sub_agent = Agent(
            llm=llm, tool_registry=sub_registry, conversation_store=sub_store
        )
        answer = await sub_agent.run(task)
        return {"status": "completed", "answer": answer}

    orchestration.initialize_subagent_factory(
        parent_agent_id="main",
        executor=_subagent_executor,
    )
    registry.register(DelegateTaskTool(orchestration, default_timeout=60))
    print("🧩 已加载编排引擎（delegate_task 工具已注册）")

    # Persistent HTTP client (connection pool)
    http_client = httpx.AsyncClient(timeout=120, follow_redirects=True, max_redirects=5)

    try:
        # 构造 LLM 配置链：primary + 可选 fallback
        llm_configs: List[Dict[str, Any]] = [
            {"api_key": cfg.LLM_API_KEY, "base_url": cfg.LLM_BASE_URL, "model": cfg.LLM_MODEL}
        ]
        if cfg.LLM_FALLBACK_API_KEY and cfg.LLM_FALLBACK_BASE_URL and cfg.LLM_FALLBACK_MODEL:
            llm_configs.append({
                "api_key": cfg.LLM_FALLBACK_API_KEY,
                "base_url": cfg.LLM_FALLBACK_BASE_URL,
                "model": cfg.LLM_FALLBACK_MODEL,
            })
            print(f"🔁 已启用 fallback 模型: {cfg.LLM_FALLBACK_MODEL}")

        llm = LLMClient(configs=llm_configs, http_client=http_client)
        conversation_store = ConversationStore()

        # 长期记忆桥：自动 consolidation + 智能上下文组装
        memory_bridge = MemoryBridge()
        print(f"🧠 长期记忆：{memory_bridge.memory_dir}")

        agent = Agent(
            llm=llm,
            tool_registry=registry,
            conversation_store=conversation_store,
            memory_bridge=memory_bridge,
        )

        if len(sys.argv) > 1:
            # Single execution mode
            user_input = " ".join(sys.argv[1:])
            print(f"\n🤖 Agent 启动（模型: {LLM_MODEL}，工具: {len(registry.list_tools())} 个）")
            print(f"📝 用户: {user_input}\n")
            final = await agent.run(user_input)
            print(f"\n{'=' * 60}")
            print(f"最终回复:\n{final}")
        else:
            await _interactive(agent, tool_names)

    finally:
        await http_client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
