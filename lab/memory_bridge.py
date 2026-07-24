"""
memory_bridge.py - 把 mini_harness.memory 模块桥接到 simple_agent

封装 MemoryStore + ContextAssembler + ConsolidationEngine 三个组件，
给 simple_agent 提供两个简单接口：
- build_context(user_message): 启动时拼 system prompt 的记忆块
- consolidate(messages, force=False): 每轮对话结束后跑 consolidation

与现有 memo/todo 系统并存（两者功能正交）：
- memo/todo: 用户主动管理的笔记/待办（短时、显式）
- MemoryBridge: 对话中自动提取的事实/偏好/教训（长时、隐式）
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from mini_harness.memory.consolidation import ConsolidationEngine
from mini_harness.memory.context import ContextAssembler
from mini_harness.memory.storage import MemoryEntry, MemoryStore


class MemoryBridge:
    """把 memory 三件套（Store + ContextAssembler + ConsolidationEngine）封装成一个简单接口

    Args:
        memory_dir: 长期记忆存储根目录，默认 ~/.miniharness/memories/
        token_budget: 组装上下文时的最大 token 数（粗估）
    """

    def __init__(
        self,
        memory_dir: Optional[str] = None,
        token_budget: int = 4000,
    ):
        self.memory_dir = Path(memory_dir) if memory_dir else Path.home() / ".miniharness" / "memories"
        self.memory_store = MemoryStore(storage_dir=str(self.memory_dir))
        self.context_assembler = ContextAssembler(
            memory_store=self.memory_store, token_budget=token_budget,
        )
        self.consolidation_engine = ConsolidationEngine(memory_store=self.memory_store)
        self._last_consolidated_session: Optional[str] = None

    async def build_context(self, user_message: str = "") -> str:
        """根据 user_message 智能组装相关上下文（注入 system prompt）

        启发式判断需要的记忆类型（user / project / history / reference / feedback），
        按优先级 + token 预算拼装。

        Returns:
            拼好的 Markdown 字符串（直接追加到 system prompt）
            如果没有任何记忆，返回空字符串
        """
        try:
            ctx = await self.context_assembler.assemble(user_message)
            return ctx
        except Exception as e:
            print(f"[MemoryBridge] build_context error: {e}")
            return ""

    async def consolidate(
        self,
        messages: List[Dict[str, Any]],
        session_id: Optional[str] = None,
        force: bool = False,
    ) -> Dict[str, Any]:
        """对一次会话跑 consolidation（自动提取偏好/项目进度/教训到长期记忆）

        Args:
            messages: 完整对话历史（每个元素含 role + content）
            session_id: 会话 ID（用于去重，重复 consolidate 同一会话会被跳过）
            force: 强制触发（绕过 should_consolidate 门）

        Returns:
            status dict: {
                "triggered": bool,
                "skipped_reason": str | None,
                "extracted": {"user_preferences": N, "project_updates": N, ...},
                "pruned_count": int,
            }
        """
        # 去重：同一会话不重复 consolidate
        if (
            session_id
            and self._last_consolidated_session == session_id
            and not force
        ):
            return {
                "triggered": False,
                "skipped_reason": "duplicate_session",
                "extracted": {},
                "pruned_count": 0,
            }

        # 触发门
        if not force and not self.consolidation_engine.should_consolidate():
            return {
                "triggered": False,
                "skipped_reason": "gate_not_met",
                "extracted": {},
                "pruned_count": 0,
            }

        # 把 messages 转成纯文本（consolidation_engine.orient_phase 期待 strings）
        msg_texts = []
        for m in messages:
            role = m.get("role", "?")
            content = m.get("content", "")
            if isinstance(content, list):
                content = json.dumps(content, ensure_ascii=False)
            msg_texts.append(f"[{role}] {content[:300]}")

        try:
            # 手动跑四阶段（直接调 engine 的内部方法 + 状态更新）
            orient = await self.consolidation_engine.orient_phase(msg_texts)
            gathered = await self.consolidation_engine.gather_phase(msg_texts, orient)
            ok = await self.consolidation_engine.consolidate_phase(gathered)
            pruned = await self.consolidation_engine.prune_phase()

            if ok:
                self.consolidation_engine.state.last_consolidation = datetime.now()
                self.consolidation_engine.state.sessions_since_consolidation = 0
                if session_id:
                    self._last_consolidated_session = session_id

            return {
                "triggered": True,
                "skipped_reason": None,
                "extracted": {
                    "user_preferences": len(gathered.get("user_preferences", [])),
                    "project_updates": len(gathered.get("project_updates", [])),
                    "learned_lessons": len(gathered.get("learned_lessons", [])),
                    "decisions": len(gathered.get("decisions", [])),
                },
                "pruned_count": pruned,
                "topics": orient.get("topics", []),
            }
        except Exception as e:
            print(f"[MemoryBridge] consolidate error: {e}")
            return {
                "triggered": False,
                "skipped_reason": f"error: {e}",
                "extracted": {},
                "pruned_count": 0,
            }

    def increment_session_counter(self) -> None:
        """每次新会话结束（无论 consolidation 是否触发）调一下，
        让 should_consolidate 的 session 门正确累计。
        """
        self.consolidation_engine.state.sessions_since_consolidation += 1
        self.consolidation_engine.state.total_sessions += 1

    def get_stats(self) -> Dict[str, Any]:
        return {
            "memory_dir": str(self.memory_dir),
            "state": {
                "last_consolidation": (
                    self.consolidation_engine.state.last_consolidation.isoformat()
                    if self.consolidation_engine.state.last_consolidation
                    else None
                ),
                "sessions_since_consolidation":
                    self.consolidation_engine.state.sessions_since_consolidation,
                "total_sessions":
                    self.consolidation_engine.state.total_sessions,
            },
        }