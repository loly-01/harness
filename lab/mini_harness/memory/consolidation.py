"""
mini_harness/memory/consolidation.py - Memory consolidation engine
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from mini_harness.memory.storage import MemoryEntry, MemoryStore


@dataclass
class ConsolidationState:
    """整合状态"""

    last_consolidation: Optional[datetime] = None
    sessions_since_consolidation: int = 0
    total_sessions: int = 0


class ConsolidationEngine:
    """记忆整合引擎"""

    def __init__(self, memory_store: MemoryStore):
        self.memory_store = memory_store
        self.state = ConsolidationState(last_consolidation=datetime.now() - timedelta(days=1))

    def should_consolidate(self) -> bool:
        """检查是否应该触发整合"""
        # 三门条件
        time_gate = self.state.last_consolidation is None or (
            datetime.now() - self.state.last_consolidation > timedelta(hours=24)
        )
        session_gate = self.state.sessions_since_consolidation >= 5
        # 显式门由外部调用者控制

        return time_gate or session_gate

    async def orient_phase(self, recent_messages: List[str]) -> Dict[str, Any]:
        """阶段 1：确定方向"""
        # 简化实现：提取摘要
        summary = "\n".join(recent_messages[-10:])

        # 识别主题（中英文）
        topics = set()
        for msg in recent_messages[-5:]:
            ml = msg.lower()
            if any(w in ml for w in ["bug", "error", "issue", "bug", "错误", "问题", "故障"]):
                topics.add("issues")
            if any(w in ml for w in ["feature", "new", "add", "功能", "新增", "添加"]):
                topics.add("features")
            if any(w in ml for w in ["refactor", "improve", "重构", "改进", "优化"]):
                topics.add("improvements")

        return {
            "summary": summary,
            "topics": list(topics),
            "scope": "deep" if len(topics) > 0 else "shallow",
        }

    async def gather_phase(self, messages: List[str], orient_result: Dict) -> Dict[str, List[str]]:
        """阶段 2：收集信息（关键词启发式，支持中英文）"""
        gathered = {
            "user_preferences": [],
            "project_updates": [],
            "learned_lessons": [],
            "decisions": [],
        }

        # 关键词集合（中英文都覆盖）
        pref_keywords = ("prefer", "like", "喜好", "喜欢", "偏好", "习惯")
        update_keywords = ("completed", "finished", "done", "完成", "搞定", "已实现", "做好了")
        lesson_keywords = ("learned", "discovered", "found", "学到", "发现", "教训", "经验")
        decision_keywords = ("decide", "choose", "decided", "决定", "选择", "确定了")

        for msg in messages[-20:]:
            msg_lower = msg.lower()

            if any(w in msg_lower for w in pref_keywords):
                gathered["user_preferences"].append(msg[:100])

            if any(w in msg_lower for w in update_keywords):
                gathered["project_updates"].append(msg[:100])

            if any(w in msg_lower for w in lesson_keywords):
                gathered["learned_lessons"].append(msg[:100])

            if any(w in msg_lower for w in decision_keywords):
                gathered["decisions"].append(msg[:100])

        return gathered

    async def consolidate_phase(self, gathered: Dict[str, List[str]]) -> bool:
        """阶段 3：融合到长期记忆"""
        try:
            # 更新用户档案
            if gathered["user_preferences"]:
                pref_entry = MemoryEntry(
                    f"pref_{datetime.now().timestamp()}",
                    "\n".join(gathered["user_preferences"]),
                    memory_type="user",
                    tags=["auto_consolidated"],
                )
                await self.memory_store.save(pref_entry)

            # 更新项目进度
            if gathered["project_updates"]:
                proj_entry = MemoryEntry(
                    f"proj_{datetime.now().timestamp()}",
                    "\n".join(gathered["project_updates"]),
                    memory_type="project",
                    tags=["auto_consolidated"],
                )
                await self.memory_store.save(proj_entry)

            # 记录教训
            if gathered["learned_lessons"]:
                lesson_entry = MemoryEntry(
                    f"lesson_{datetime.now().timestamp()}",
                    "\n".join(gathered["learned_lessons"]),
                    memory_type="episodic",
                    tags=["learning", "auto_consolidated"],
                    confidence=0.8,
                )
                await self.memory_store.save(lesson_entry)

            return True
        except Exception as e:
            print(f"Consolidate phase error: {e}")
            return False

    async def prune_phase(self) -> int:
        """阶段 4：清理过期记忆"""
        removed_count = await self.memory_store.cleanup_expired()

        # 清理低置信度的项
        cutoff = datetime.now() - timedelta(days=30)
        count = 0

        for mem_type in ["episodic", "feedback"]:
            memory_ids = await self.memory_store.list_by_type(mem_type)
            for mid in memory_ids:
                entry = await self.memory_store.load(mid, mem_type)
                if entry and entry.confidence < 0.3 and entry.last_modified < cutoff:
                    await self.memory_store.delete(mid, mem_type)
                    count += 1

        return removed_count + count

    async def consolidate(self, messages: List[str]) -> bool:
        """执行完整的整合流程"""
        if not self.should_consolidate():
            return False

        try:
            print("Starting memory consolidation...")

            # 四个阶段
            orient_result = await self.orient_phase(messages)
            gathered = await self.gather_phase(messages, orient_result)
            success = await self.consolidate_phase(gathered)
            pruned_count = await self.prune_phase()

            if success:
                self.state.last_consolidation = datetime.now()
                self.state.sessions_since_consolidation = 0
                print(f"Consolidation complete. Pruned {pruned_count} entries.")

            return success
        except Exception as e:
            print(f"Consolidation error: {e}")
            return False
