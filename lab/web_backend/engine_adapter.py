"""
web_backend/engine_adapter.py - WebEngine: 把 simple_agent 的能力包装成 Event 流

设计原则：
- 不修改 examples/simple_agent.py
- 复用其 LLMClient / ToolRegistry / MemoryBridge / 工具实现
- 重新实现类似 _loop 的逻辑，但每一步 yield 一个 Event 给前端消费

事件流对应 mini_harness.runtime.events 的标准类型：
- AgentStartEvent → TurnStartEvent → TextResponseEvent(s) → ToolExecuteEvent(s)
  → ToolResultEvent(s) → TurnEndEvent → (循环 if 有 tool results) → AgentEndEvent
"""

import asyncio
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional

# 加 lab 根到 sys.path（import simple_agent 用）
LAB_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB_ROOT))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(LAB_ROOT / ".env")

from examples.simple_agent import (  # noqa: E402
    Agent,
    ConversationStore,
    LLMClient,
    ToolCall as _ToolCall,  # SecureToolExecutor 的 ToolCall，避免命名冲突
)
from examples.simple_agent import MemoryBridge  # noqa: E402

from mini_harness.runtime.events import (  # noqa: E402
    AgentEndEvent,
    AgentStartEvent,
    ErrorEvent,
    Event,
    TextResponseEvent,
    ToolExecuteEvent,
    ToolResultEvent,
    TurnEndEvent,
    TurnStartEvent,
)
from mini_harness.security.secure_executor import SecureToolExecutor, ToolCall  # noqa: E402
from mini_harness.security.permissions import (  # noqa: E402
    PermissionDecisionEngine,
    PermissionLevel,
)
from mini_harness.security.path_validator import PathValidator  # noqa: E402
from mini_harness.security.guardrails import DangerousCommandDetector  # noqa: E402
from mini_harness.tools.registry import ToolRegistry  # noqa: E402
from mini_harness.orchestration import OrchestrationEngine, DelegateTaskTool  # noqa: E402
from mini_harness.mcp import MCPToolRegistry, discover_and_register_mcp_tools  # noqa: E402


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat()


class WebEngine:
    """Web 端 Agent 引擎，把 simple_agent 完整能力 yield 成 Event 流

    与 simple_agent.Agent 的关系：
    - 复用 LLMClient / ToolRegistry / MemoryBridge
    - 复用 SecureToolExecutor（保证安全层一致）
    - 重新实现 turn 循环（带 event yield）
    """

    def __init__(self, max_turns: int = 10, global_timeout: float = 120.0):
        self.max_turns = max_turns
        self.global_timeout = global_timeout

        # === 复用 simple_agent 的初始化逻辑 ===
        from mini_harness.utils.config import get_config
        from mini_harness.tools.daily import (
            DateTimeTool, CalculatorTool, UnitConvertTool, RandomTool,
            HashTool, Base64Tool, QRCodeTool, TranslateTool, WebSearchTool, TextSummaryTool,
            FlightTool, LifeServiceTool, GaodeMapTool,
        )
        from mini_harness.tools.builtin import FileReadTool, FileWriteTool, WebFetchTool
        from mini_harness.tools.memo import MemoTool, TodoTool

        cfg = get_config()
        self.cfg = cfg

        # Tool registry（注册全部本地工具 + MCP + delegate）
        self.tool_registry = ToolRegistry()
        for tool_cls in [
            FileReadTool, FileWriteTool, WebFetchTool,
            DateTimeTool, CalculatorTool, UnitConvertTool, RandomTool,
            HashTool, Base64Tool, QRCodeTool, TranslateTool, WebSearchTool, TextSummaryTool,
            FlightTool, LifeServiceTool, GaodeMapTool,
            MemoTool, TodoTool,
        ]:
            self.tool_registry.register(tool_cls())

        # MCP
        mcp_config_path = str(LAB_ROOT / "mcp_servers.json")
        self.mcp_registry = MCPToolRegistry()
        # 异步初始化（start 时再跑 discover）
        self._mcp_status: Dict[str, Any] = {}

        # Orchestration + delegate_task
        self.orchestration = OrchestrationEngine()
        self._sub_agent: Optional[Agent] = None
        self._sub_agent_lock = asyncio.Lock()

        # LLM client (HTTP client 复用)
        import httpx
        self.http_client = httpx.AsyncClient(
            timeout=120, follow_redirects=True, max_redirects=5
        )

        llm_configs: List[Dict[str, Any]] = [
            {"api_key": cfg.LLM_API_KEY, "base_url": cfg.LLM_BASE_URL, "model": cfg.LLM_MODEL}
        ]
        if cfg.LLM_FALLBACK_API_KEY and cfg.LLM_FALLBACK_BASE_URL and cfg.LLM_FALLBACK_MODEL:
            llm_configs.append({
                "api_key": cfg.LLM_FALLBACK_API_KEY,
                "base_url": cfg.LLM_FALLBACK_BASE_URL,
                "model": cfg.LLM_FALLBACK_MODEL,
            })
        self.llm = LLMClient(configs=llm_configs, http_client=self.http_client)

        # Memory bridge（长时记忆 + consolidation）
        self.memory_bridge = MemoryBridge()

        # 子 agent factory（lazy initialize for delegate）
        self._subagent_factory_initialized = False

    async def init_mcp_and_orchestration(self):
        """MCP discover + delegate_task 注入 + secure executor + sub-agent factory"""
        # MCP
        self._mcp_status = await discover_and_register_mcp_tools(
            registry=self.tool_registry,
            mcp_registry=self.mcp_registry,
            config_path=str(LAB_ROOT / "mcp_servers.json"),
        )

        # Orchestration: sub-agent 用过滤 registry + 主 llm
        class _FilteredRegistry:
            def __init__(self, base, exclude_names):
                self._base = base
                self._exclude = set(exclude_names)
            def get(self, name):
                return None if name in self._exclude else self._base.get(name)
            def get_schema(self, name):
                return None if name in self._exclude else self._base.get_schema(name)
            def list_tools(self):
                return [s for s in self._base.list_tools() if s["name"] not in self._exclude]
            def register(self, tool):
                self._base.register(tool)

        async def _subagent_executor(task: str) -> Dict[str, Any]:
            sub_registry = _FilteredRegistry(self.tool_registry, exclude_names=["delegate_task"])
            sub_store = ConversationStore()
            sub_agent = Agent(llm=self.llm, tool_registry=sub_registry, conversation_store=sub_store)
            answer = await sub_agent.run(task)
            return {"status": "completed", "answer": answer}

        self.orchestration.initialize_subagent_factory(
            parent_agent_id="main",
            executor=_subagent_executor,
        )
        self.tool_registry.register(DelegateTaskTool(self.orchestration, default_timeout=60))

        # Secure executor
        permission_engine = PermissionDecisionEngine()
        for schema in self.tool_registry.list_tools():
            permission_engine.register_policy(schema["name"], PermissionLevel.OVERRIDE)
        self.secure_executor = SecureToolExecutor(
            permission_engine=permission_engine,
            path_validator=PathValidator(),
            command_detector=DangerousCommandDetector(),
            user_approval_callback=lambda *args, **kwargs: True,
        )

        # Conversation store（每个会话一个临时 store）
        self.conversation_store = ConversationStore()

    async def shutdown(self):
        await self.http_client.aclose()

    def _safe_tools_schema(self) -> List[Dict[str, Any]]:
        """OpenAI 兼容格式的工具 schema"""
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

    async def _build_messages(
        self, user_message: str, session_id: str, image_base64: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """拼 messages: system + 短时 memory + long-term context + user
        
        Args:
            user_message: 用户文本输入
            session_id: 会话 ID
            image_base64: 可选的 base64 编码图片（用于 MiniMax-M3 多模态）
        """
        # 短时：最近 memos + todos（简化：直接调 simple_agent._load_memory_context）
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            tmp_store = ConversationStore(store_dir=Path(tmp))
            tmp_agent = Agent(
                llm=self.llm,
                tool_registry=self.tool_registry,
                conversation_store=tmp_store,
                memory_bridge=self.memory_bridge,
            )
            system_prompt = await tmp_agent._build_system_prompt(user_message)

        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        # 加载历史
        saved = self.conversation_store.load(session_id)
        if saved:
            for m in saved:
                if m.get("role") != "system":
                    messages.append(m)
        
        # 构建用户消息（支持多模态）
        if image_base64:
            # MiniMax-M3 多模态格式：content 是列表，包含文本和图片
            user_content = [
                {"type": "text", "text": user_message},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{image_base64}"
                    }
                }
            ]
            messages.append({"role": "user", "content": user_content})
        else:
            # 纯文本消息
            messages.append({"role": "user", "content": user_message})
        
        return messages

    async def run(
        self, 
        user_message: str, 
        session_id: Optional[str] = None,
        image_base64: Optional[str] = None
    ) -> AsyncIterator[Event]:
        """主入口：返回 Event 流

        Args:
            user_message: 用户输入
            session_id: 会话 ID（可选，不传则创建新会话）
            image_base64: 可选的 base64 编码图片（用于 MiniMax-M3 多模态）
        """
        # 如果没有提供 session_id，创建新的
        if not session_id:
            session_id = f"web_{uuid.uuid4().hex[:8]}"

        # 更新 conversation_store 的当前会话
        self.conversation_store.current_session_id = session_id

        yield AgentStartEvent(metadata={
            "input_length": len(user_message),
            "session_id": session_id,
            "model": self.cfg.LLM_MODEL,
            "has_image": image_base64 is not None,
        })

        messages = await self._build_messages(user_message, session_id, image_base64)
        all_messages = list(messages)

        tokens_prompt = 0
        tokens_completion = 0

        try:
            for turn in range(self.max_turns):
                yield TurnStartEvent(metadata={"turn_number": turn, "session_id": session_id})

                tools_schema = self._safe_tools_schema()

                # 流式 LLM 调用
                try:
                    async with asyncio.timeout(self.global_timeout):
                        response = await self.llm.chat_completion(
                            messages=messages,
                            tools=tools_schema if tools_schema else None,
                            stream=False,  # 非流式：前端拿到完整文本（更稳定）；后续可改 streaming
                        )
                except asyncio.TimeoutError:
                    yield ErrorEvent(metadata={"error": "LLM timeout", "turn": turn, "type": "timeout"})
                    break
                except Exception as e:
                    yield ErrorEvent(metadata={"error": str(e), "turn": turn, "type": type(e).__name__})
                    break

                choice = response["choices"][0]
                assistant_msg = choice["message"]
                content = assistant_msg.get("content") or ""
                tool_calls = assistant_msg.get("tool_calls") or []

                # Text response event（累积文本）
                if content:
                    yield TextResponseEvent(metadata={
                        "text": content,  # 注意：非 streaming 一次给完整文本
                        "turn": turn,
                    })

                # 估算 tokens（粗估）
                if "usage" in response and response["usage"]:
                    tokens_prompt = response["usage"].get("prompt_tokens", 0)
                    tokens_completion = response["usage"].get("completion_tokens", 0)

                # 把 assistant msg 加到消息历史
                all_messages.append(assistant_msg)

                # 如果没有 tool_calls → 完成
                if not tool_calls:
                    yield TurnEndEvent(metadata={"turn_number": turn, "has_tool_calls": False})
                    break

                # === 工具调用（并行）===
                # 先发 ToolExecuteEvent
                for tc in tool_calls:
                    func = tc.get("function", {})
                    tool_name = func.get("name", "?")
                    yield ToolExecuteEvent(metadata={
                        "tool_name": tool_name,
                        "tool_id": tc.get("id", ""),
                        "tool_arguments": self._safe_args(func.get("arguments", "{}")),
                        "turn": turn,
                    })

                # 并发执行
                async def _exec_one(tc, max_retries: int = 2):
                    func = tc.get("function", {})
                    tool_name = func.get("name", "?")
                    try:
                        args = (
                            json.loads(func.get("arguments", "{}"))
                            if isinstance(func.get("arguments"), str)
                            else func.get("arguments", {})
                        )
                    except json.JSONDecodeError:
                        args = {}
                    
                    # 参数自动修正（常见 LLM 错误）
                    args = self._auto_fix_args(tool_name, args)
                    
                    # 网络敏感工具：重试
                    network_sensitive_tools = {
                        "gaode_map", "flight_search", "web_search", "web_fetch",
                        "life_service", "translate",
                    }
                    is_network_tool = tool_name in network_sensitive_tools
                    
                    last_error = None
                    attempts = max_retries + 1 if is_network_tool else 1
                    
                    for attempt in range(attempts):
                        try:
                            result = await self.secure_executor.execute(
                                ToolCall(tool_name=tool_name, args=args),
                                lambda tc, t=self.tool_registry.get(tool_name), a=args: t.call(a) if t else None,
                            )
                            
                            # 如果工具返回 success=False 且错误类型是网络类，重试
                            if not result.success and is_network_tool:
                                err_type = getattr(result, "error_type", "") or ""
                                if any(net_err in str(err_type).lower() for net_err in
                                       ["timeout", "connection", "http", "request", "network"]):
                                    last_error = result
                                    if attempt < attempts - 1:
                                        await asyncio.sleep(0.5 * (2 ** attempt))  # 指数退避
                                        continue
                            
                            return {
                                "tc": tc,
                                "tool_id": tc.get("id", ""),
                                "tool_name": tool_name,
                                "is_error": not result.success,
                                "content": str(result.content)[:8000],
                                "error_type": getattr(result, "error_type", None),
                                "execution_time": result.execution_time,
                                "attempts": attempt + 1,
                            }
                        except PermissionError as e:
                            return {
                                "tc": tc,
                                "tool_id": tc.get("id", ""),
                                "tool_name": tool_name,
                                "is_error": True,
                                "content": f"[BLOCKED] {e}",
                                "error_type": "PermissionError",
                                "execution_time": 0,
                                "attempts": 1,
                            }
                        except Exception as e:
                            last_error = e
                            if is_network_tool and attempt < attempts - 1:
                                await asyncio.sleep(0.5 * (2 ** attempt))
                                continue
                            return {
                                "tc": tc,
                                "tool_id": tc.get("id", ""),
                                "tool_name": tool_name,
                                "is_error": True,
                                "content": f"[ERROR] {e}",
                                "error_type": type(e).__name__,
                                "execution_time": 0,
                                "attempts": attempt + 1,
                            }
                    
                    # 重试耗尽，返回最后一次错误
                    if last_error:
                        return {
                            "tc": tc,
                            "tool_id": tc.get("id", ""),
                            "tool_name": tool_name,
                            "is_error": True,
                            "content": f"[ERROR after {attempts} attempts] {last_error}",
                            "error_type": getattr(last_error, "error_type", type(last_error).__name__),
                            "execution_time": 0,
                            "attempts": attempts,
                        }

                results = await asyncio.gather(*[_exec_one(tc) for tc in tool_calls])

                for r in results:
                    yield ToolResultEvent(metadata={
                        "tool_id": r["tool_id"],
                        "tool_name": r["tool_name"],
                        "is_error": r["is_error"],
                        "content": r["content"],
                        "content_length": len(r["content"]),
                        "error_type": r["error_type"],
                        "execution_time": r["execution_time"],
                        "turn": turn,
                    })

                # 把 tool results 加到消息历史
                for r in results:
                    all_messages.append({
                        "role": "tool",
                        "tool_call_id": r["tool_id"],
                        "content": r["content"],
                    })

                yield TurnEndEvent(metadata={"turn_number": turn, "has_tool_calls": True})

                # 下一轮继续
                messages = all_messages

            # 保存会话（首次生成标题）
            title = await self._generate_title(session_id, all_messages)
            self.conversation_store.save(session_id, all_messages, title=title)

        except Exception as e:
            yield ErrorEvent(metadata={"error": str(e), "type": type(e).__name__})

        yield AgentEndEvent(metadata={
            "session_id": session_id,
            "turn_count": turn + 1,
            "tokens_prompt": tokens_prompt,
            "tokens_completion": tokens_completion,
            "total_tokens": tokens_prompt + tokens_completion,
        })

    async def _generate_title(self, session_id: str, messages: list) -> Optional[str]:
        """用 LLM 总结首条 user message 生成标题（像 DeepSeek 那样）"""
        # 检查是否已有 title
        existing = self.conversation_store.load_full(session_id)
        if existing.get("title"):
            return existing["title"]  # 已有标题，不重新生成

        # 找首条 user message（支持多模态 list content）
        first_user_msg = None
        for m in messages:
            if m.get("role") == "user":
                content = m.get("content", "")
                # 多模态消息：提取文本部分
                if isinstance(content, list):
                    texts = []
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            texts.append(item.get("text", ""))
                    first_user_msg = " ".join(texts)
                else:
                    first_user_msg = str(content)
                break

        if not first_user_msg:
            return f"会话 {session_id}"  # fallback

        # 截断到前 150 字符（避免超长 prompt）
        first_user_msg = str(first_user_msg)[:150]
        
        try:
            # 调 LLM 生成标题（简短中文，≤20 字）
            response = await self.llm.chat_completion(
                messages=[
                    {"role": "system", "content": "你是一个标题生成器。根据用户消息生成一个简短的中文标题（不超过 20 字）。只返回标题文本，不要加引号或其他格式。"},
                    {"role": "user", "content": first_user_msg},
                ],
                max_tokens=50,
                stream=False,
            )
            title = response["choices"][0]["message"]["content"].strip().strip('"\'')
            return title
        except Exception as e:
            # fallback: 用首条消息前 20 字符
            return first_user_msg[:20] + ("..." if len(first_user_msg) > 20 else "")

    @staticmethod
    def _safe_args(args_str: str) -> Dict[str, Any]:
        """解析 tool arguments（json 字符串）"""
        if isinstance(args_str, dict):
            return args_str
        try:
            return json.loads(args_str)
        except (json.JSONDecodeError, TypeError):
            return {"_raw": str(args_str)[:200]}

    @staticmethod
    def _auto_fix_args(tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """自动修正常见的 LLM 参数错误
        
        常见错误模式：
        - gaode_map: city 传了完整地址而非城市名
        - calculator: expression 含中文符号或多余空格
        - datetime: timezone 传了中文时区名而非 IANA 格式
        """
        args = dict(args)  # shallow copy
        
        if tool_name == "gaode_map":
            # 修正：如果 city 包含具体地址，提取城市名
            city = args.get("city", "")
            if isinstance(city, str) and city:
                # 常见模式：去掉地址细节，只保留城市
                if any(keyword in city for keyword in ["路", "街", "号", "大道", "小区", "大厦"]):
                    # 尝试提取前 2-3 个字作为城市
                    city = city[:3] if len(city) > 3 else city
                    args["city"] = city
        
        elif tool_name == "calculator":
            # 修正：去掉中文符号和多余空格
            expr = args.get("expression", "")
            if isinstance(expr, str):
                # 替换中文符号为英文
                replacements = {
                    "（": "(", "）": ")", "【": "[", "】": "]",
                    "×": "*", "÷": "/", "＋": "+", "－": "-",
                    "＝": "=", "．": ".",
                }
                for cn, en in replacements.items():
                    expr = expr.replace(cn, en)
                # 去掉多余空格（保留函数名后的空格）
                expr = " ".join(expr.split())
                args["expression"] = expr
        
        elif tool_name == "datetime":
            # 修正：中文时区名转 IANA 格式
            tz = args.get("timezone", "")
            if isinstance(tz, str):
                tz_map = {
                    "北京": "Asia/Shanghai", "上海": "Asia/Shanghai",
                    "东京": "Asia/Tokyo", "首尔": "Asia/Seoul",
                    "纽约": "America/New_York", "伦敦": "Europe/London",
                    "巴黎": "Europe/Paris", "悉尼": "Australia/Sydney",
                    "洛杉矶": "America/Los_Angeles", "旧金山": "America/Los_Angeles",
                }
                if tz in tz_map:
                    args["timezone"] = tz_map[tz]
        
        elif tool_name == "unit_convert":
            # 修正：数字类型转换
            value = args.get("value")
            if isinstance(value, str):
                try:
                    args["value"] = float(value)
                except ValueError:
                    pass  # 保留原值，让工具自己报错
        
        return args