"""tests/unit/test_memory_bridge.py - MemoryBridge 测试套件

覆盖：
- 构造函数（默认路径 + 自定义路径）
- build_context() 智能组装
- consolidate() 四阶段流程（中文 + 英文）+ 触发门
- 同会话去重（不重复 consolidate）
- increment_session_counter()
- get_stats()
"""

import asyncio
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from memory_bridge import MemoryBridge


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def tmp_bridge(tmp_path) -> MemoryBridge:
    """每个测试一个独立的 memory dir"""
    return MemoryBridge(memory_dir=str(tmp_path / "memories"), token_budget=4000)


# ============================================================================
# 构造
# ============================================================================


class TestMemoryBridgeInit:
    def test_default_uses_home_dot_miniharness(self, monkeypatch):
        monkeypatch.setenv("HOME", "/tmp/fake_home_for_test")
        bridge = MemoryBridge()
        assert bridge.memory_dir == Path("/tmp/fake_home_for_test/.miniharness/memories")
        assert bridge.memory_store is not None
        assert bridge.context_assembler is not None
        assert bridge.consolidation_engine is not None

    def test_custom_dir_creates_subdirs(self, tmp_path):
        bridge = MemoryBridge(memory_dir=str(tmp_path / "custom"))
        # MemoryStore 会自动创建 by_type 子目录
        assert (bridge.memory_dir / "by_type").exists()
        for mem_type in ["user", "feedback", "project", "reference", "episodic"]:
            assert (bridge.memory_dir / "by_type" / mem_type).exists()


# ============================================================================
# build_context
# ============================================================================


class TestBuildContext:
    @pytest.mark.asyncio
    async def test_empty_memory_returns_empty_string(self, tmp_bridge):
        ctx = await tmp_bridge.build_context("你好")
        assert ctx == ""

    @pytest.mark.asyncio
    async def test_user_preference_keywords_trigger_user_profile(self, tmp_bridge):
        """包含 'prefer'/'偏好' 等关键词的 query 应触发 user profile 注入"""
        # 先塞一条 user 记忆
        from mini_harness.memory.storage import MemoryEntry
        await tmp_bridge.memory_store.save(MemoryEntry(
            memory_id="u1", content="我喜欢简洁风格",
            memory_type="user", tags=["style"],
        ))
        ctx = await tmp_bridge.build_context("What do you know about my style preferences?")
        assert "user profile" in ctx.lower() or "简洁风格" in ctx


# ============================================================================
# consolidate
# ============================================================================


class TestConsolidate:
    @pytest.mark.asyncio
    async def test_force_consolidate_extracts_chinese_preference(self, tmp_bridge):
        messages = [
            {"role": "user", "content": "我比较喜欢简洁的代码风格"},
            {"role": "assistant", "content": "好的，已记住。"},
        ]
        status = await tmp_bridge.consolidate(messages, force=True)
        assert status["triggered"] is True
        assert status["extracted"]["user_preferences"] >= 1

        # 真的写入文件了
        user_files = list((tmp_bridge.memory_dir / "by_type" / "user").glob("*.md"))
        assert len(user_files) >= 1
        content = user_files[0].read_text(encoding="utf-8")
        assert "简洁" in content

    @pytest.mark.asyncio
    async def test_force_consolidate_extracts_chinese_completion(self, tmp_bridge):
        messages = [
            {"role": "user", "content": "帮我把 README 更新一下"},
            {"role": "assistant", "content": "已经搞定了，README 已更新到最新。"},
        ]
        status = await tmp_bridge.consolidate(messages, force=True)
        assert status["extracted"]["project_updates"] >= 1
        proj_files = list((tmp_bridge.memory_dir / "by_type" / "project").glob("*.md"))
        assert len(proj_files) >= 1

    @pytest.mark.asyncio
    async def test_force_consolidate_extracts_english_keywords(self, tmp_bridge):
        messages = [
            {"role": "user", "content": "I prefer minimal output"},
            {"role": "assistant", "content": "Done. I also discovered that X works better."},
        ]
        status = await tmp_bridge.consolidate(messages, force=True)
        assert status["extracted"]["user_preferences"] >= 1
        assert status["extracted"]["learned_lessons"] >= 1

    @pytest.mark.asyncio
    async def test_duplicate_session_id_skips_consolidation(self, tmp_bridge):
        messages = [{"role": "user", "content": "I prefer concise code"}]
        # 第一次 force=True 跑通
        s1 = await tmp_bridge.consolidate(messages, session_id="sess-1", force=True)
        assert s1["triggered"] is True
        # 第二次同 session_id + force=False → 去重
        s2 = await tmp_bridge.consolidate(messages, session_id="sess-1", force=False)
        assert s2["triggered"] is False
        assert s2["skipped_reason"] == "duplicate_session"
        # 但 force=True 同 session_id 仍能跑（手动覆盖）
        s3 = await tmp_bridge.consolidate(messages, session_id="sess-1", force=True)
        assert s3["triggered"] is True

    @pytest.mark.asyncio
    async def test_gate_skips_when_not_due(self, tmp_bridge):
        """没到时间门 + session 门 → 不触发"""
        # 把 last_consolidation 设为刚跑过
        tmp_bridge.consolidation_engine.state.last_consolidation = datetime.now()
        tmp_bridge.consolidation_engine.state.sessions_since_consolidation = 0
        status = await tmp_bridge.consolidate(
            [{"role": "user", "content": "I prefer concise code"}],
            session_id="new-session",
            force=False,
        )
        assert status["triggered"] is False
        assert status["skipped_reason"] == "gate_not_met"

    @pytest.mark.asyncio
    async def test_session_gate_triggers_after_5_sessions(self, tmp_bridge):
        """session 门：累计 5 次会话后即使时间没到也触发"""
        tmp_bridge.consolidation_engine.state.last_consolidation = datetime.now()
        tmp_bridge.consolidation_engine.state.sessions_since_consolidation = 5
        status = await tmp_bridge.consolidate(
            [{"role": "user", "content": "I prefer concise code"}],
            session_id="new-session",
            force=False,
        )
        assert status["triggered"] is True

    @pytest.mark.asyncio
    async def test_no_matching_keywords_returns_zero_extractions(self, tmp_bridge):
        messages = [{"role": "user", "content": "今天天气怎么样"}]
        status = await tmp_bridge.consolidate(messages, force=True)
        assert status["triggered"] is True
        # 没有触发任何关键词提取
        assert status["extracted"]["user_preferences"] == 0
        assert status["extracted"]["project_updates"] == 0
        assert status["extracted"]["learned_lessons"] == 0

    @pytest.mark.asyncio
    async def test_returns_topics_when_orient_phase_finds_them(self, tmp_bridge):
        messages = [{"role": "user", "content": "Add a new feature for searching"}]
        status = await tmp_bridge.consolidate(messages, force=True)
        assert "features" in status.get("topics", [])


# ============================================================================
# increment_session_counter
# ============================================================================


class TestSessionCounter:
    def test_increment_updates_state(self, tmp_bridge):
        assert tmp_bridge.consolidation_engine.state.sessions_since_consolidation == 0
        tmp_bridge.increment_session_counter()
        assert tmp_bridge.consolidation_engine.state.sessions_since_consolidation == 1
        assert tmp_bridge.consolidation_engine.state.total_sessions == 1
        tmp_bridge.increment_session_counter()
        assert tmp_bridge.consolidation_engine.state.sessions_since_consolidation == 2


# ============================================================================
# get_stats
# ============================================================================


class TestGetStats:
    def test_returns_memory_dir_and_state(self, tmp_bridge):
        tmp_bridge.increment_session_counter()
        stats = tmp_bridge.get_stats()
        assert "memory_dir" in stats
        assert stats["state"]["sessions_since_consolidation"] == 1
        assert stats["state"]["total_sessions"] == 1
        assert "last_consolidation" in stats["state"]

    def test_stats_after_consolidation_shows_fresh_timestamp(self, tmp_bridge):
        async def run():
            await tmp_bridge.consolidate(
                [{"role": "user", "content": "I prefer X"}], force=True,
            )
        asyncio.run(run())
        stats = tmp_bridge.get_stats()
        assert stats["state"]["last_consolidation"] is not None
        assert stats["state"]["sessions_since_consolidation"] == 0  # consolidation 后归零


# ============================================================================
# 端到端：build_context 能消费 consolidate 写入的内容
# ============================================================================


class TestEndToEnd:
    @pytest.mark.asyncio
    async def test_consolidate_then_build_context_includes_written_memory(self, tmp_bridge):
        """consolidate 写入的内容能被后续 build_context 读出来"""
        # 1) 写一条用户偏好
        await tmp_bridge.consolidate(
            [{"role": "user", "content": "我比较喜欢简洁的代码风格"}],
            force=True,
        )
        # 2) 询问"我的偏好" → 应该能命中 user profile
        ctx = await tmp_bridge.build_context("What's my coding style preference?")
        assert "简洁" in ctx

    @pytest.mark.asyncio
    async def test_memory_persists_across_bridge_instances(self, tmp_path):
        """memory 文件应该跨 MemoryBridge 实例保留"""
        dir_ = str(tmp_path / "persistent")
        m1 = MemoryBridge(memory_dir=dir_)
        await m1.consolidate(
            [{"role": "user", "content": "I prefer concise output"}],
            force=True,
        )

        # 新实例读取同一目录
        m2 = MemoryBridge(memory_dir=dir_)
        ctx = await m2.build_context("preferences")
        assert "concise" in ctx.lower() or "concise output" in ctx