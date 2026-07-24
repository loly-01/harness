"""Tests for mini_harness/tools/memo.py - MemoTool and TodoTool."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from mini_harness.tools.memo import MemoTool, TodoTool


@pytest.fixture
def tmp_data_dir(tmp_path):
    """Patch memo/todo file paths to use a temporary directory."""
    memos_file = tmp_path / "memos.json"
    todos_file = tmp_path / "todos.json"

    with patch("mini_harness.tools.memo.DATA_DIR", tmp_path), \
         patch("mini_harness.tools.memo.MEMOS_FILE", memos_file), \
         patch("mini_harness.tools.memo.TODOS_FILE", todos_file):
        yield tmp_path, memos_file, todos_file


# ============ MemoTool ============


class TestMemoTool:
    @pytest.fixture
    def tool(self):
        return MemoTool()

    @pytest.mark.asyncio
    async def test_save_and_list(self, tool, tmp_data_dir):
        r = await tool.call({"action": "save", "content": "测试笔记", "tags": ["test"]})
        assert r.success
        assert "笔记已保存" in r.content

        r2 = await tool.call({"action": "list"})
        assert r2.success
        assert "测试笔记" in r2.content

    @pytest.mark.asyncio
    async def test_save_empty_content(self, tool, tmp_data_dir):
        r = await tool.call({"action": "save", "content": ""})
        assert not r.success

    @pytest.mark.asyncio
    async def test_save_with_tags(self, tool, tmp_data_dir):
        r = await tool.call({"action": "save", "content": "标签测试", "tags": ["工作", "重要"]})
        assert r.success
        assert "工作" in r.content

    @pytest.mark.asyncio
    async def test_update(self, tool, tmp_data_dir):
        r = await tool.call({"action": "save", "content": "原始内容"})
        assert r.success
        memo_id = r.content.split("ID: ")[1].split("]")[0]

        r2 = await tool.call({"action": "save", "content": "更新后内容", "id": memo_id, "tags": []})
        assert r2.success
        assert "已更新" in r2.content

    @pytest.mark.asyncio
    async def test_update_nonexistent(self, tool, tmp_data_dir):
        r = await tool.call({"action": "save", "content": "test", "id": "nonexistent"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_search(self, tool, tmp_data_dir):
        await tool.call({"action": "save", "content": "Python 学习笔记", "tags": ["编程"]})
        await tool.call({"action": "save", "content": "今日天气不错", "tags": ["生活"]})

        r = await tool.call({"action": "search", "keyword": "Python"})
        assert r.success
        assert "Python" in r.content

    @pytest.mark.asyncio
    async def test_search_no_match(self, tool, tmp_data_dir):
        await tool.call({"action": "save", "content": "测试内容"})
        r = await tool.call({"action": "search", "keyword": "不存在的关键字"})
        assert r.success
        assert "未找到" in r.content

    @pytest.mark.asyncio
    async def test_search_empty_keyword(self, tool, tmp_data_dir):
        r = await tool.call({"action": "search", "keyword": ""})
        assert not r.success

    @pytest.mark.asyncio
    async def test_delete(self, tool, tmp_data_dir):
        r = await tool.call({"action": "save", "content": "要删除的笔记"})
        memo_id = r.content.split("ID: ")[1].split("]")[0]

        r2 = await tool.call({"action": "delete", "id": memo_id})
        assert r2.success
        assert "已删除" in r2.content

    @pytest.mark.asyncio
    async def test_delete_nonexistent(self, tool, tmp_data_dir):
        r = await tool.call({"action": "delete", "id": "nonexistent"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_delete_empty_id(self, tool, tmp_data_dir):
        r = await tool.call({"action": "delete", "id": ""})
        assert not r.success

    @pytest.mark.asyncio
    async def test_list_empty(self, tool, tmp_data_dir):
        r = await tool.call({"action": "list"})
        assert r.success
        assert "没有找到" in r.content

    @pytest.mark.asyncio
    async def test_list_by_tag(self, tool, tmp_data_dir):
        await tool.call({"action": "save", "content": "笔记A", "tags": ["工作"]})
        await tool.call({"action": "save", "content": "笔记B", "tags": ["生活"]})

        r = await tool.call({"action": "list", "tag": "工作"})
        assert r.success
        assert "笔记A" in r.content
        assert "笔记B" not in r.content

    @pytest.mark.asyncio
    async def test_unknown_action(self, tool, tmp_data_dir):
        r = await tool.call({"action": "unknown"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_atomic_write(self, tool, tmp_data_dir):
        """Verify atomic write: no .tmp file left after save."""
        tmp_path, memos_file, _ = tmp_data_dir
        await tool.call({"action": "save", "content": "原子写入测试"})
        assert memos_file.exists()
        assert not (memos_file.with_suffix(".tmp")).exists()

    @pytest.mark.asyncio
    async def test_data_persistence(self, tool, tmp_data_dir):
        """Verify data is written as valid JSON."""
        _, memos_file, _ = tmp_data_dir
        await tool.call({"action": "save", "content": "持久化测试", "tags": ["test"]})

        with open(memos_file, "r") as f:
            data = json.load(f)
        assert len(data["memos"]) == 1
        assert data["memos"][0]["content"] == "持久化测试"

    def test_name(self, tool):
        assert tool.name() == "memo"


# ============ TodoTool ============


class TestTodoTool:
    @pytest.fixture
    def tool(self):
        return TodoTool()

    @pytest.mark.asyncio
    async def test_add_and_list(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "买咖啡", "priority": "low"})
        assert r.success
        assert "任务已添加" in r.content

        r2 = await tool.call({"action": "list"})
        assert r2.success
        assert "买咖啡" in r2.content

    @pytest.mark.asyncio
    async def test_add_empty_title(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": ""})
        assert not r.success

    @pytest.mark.asyncio
    async def test_add_with_due_date(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "交报告", "priority": "high", "due_date": "2026-07-10"})
        assert r.success
        assert "2026-07-10" in r.content

    @pytest.mark.asyncio
    async def test_complete(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "完成任务"})
        todo_id = r.content.split("ID: ")[1].split("]")[0]

        r2 = await tool.call({"action": "complete", "id": todo_id})
        assert r2.success
        assert "已完成" in r2.content

    @pytest.mark.asyncio
    async def test_complete_nonexistent(self, tool, tmp_data_dir):
        r = await tool.call({"action": "complete", "id": "nonexistent"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_complete_empty_id(self, tool, tmp_data_dir):
        r = await tool.call({"action": "complete", "id": ""})
        assert not r.success

    @pytest.mark.asyncio
    async def test_delete(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "要删除的任务"})
        todo_id = r.content.split("ID: ")[1].split("]")[0]

        r2 = await tool.call({"action": "delete", "id": todo_id})
        assert r2.success
        assert "已删除" in r2.content

    @pytest.mark.asyncio
    async def test_delete_nonexistent(self, tool, tmp_data_dir):
        r = await tool.call({"action": "delete", "id": "nonexistent"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_update(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "原始标题"})
        todo_id = r.content.split("ID: ")[1].split("]")[0]

        r2 = await tool.call({"action": "update", "id": todo_id, "title": "新标题", "priority": "high"})
        assert r2.success
        assert "已更新" in r2.content

    @pytest.mark.asyncio
    async def test_update_nonexistent(self, tool, tmp_data_dir):
        r = await tool.call({"action": "update", "id": "nonexistent", "title": "test"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_update_no_fields(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "test"})
        todo_id = r.content.split("ID: ")[1].split("]")[0]

        r2 = await tool.call({"action": "update", "id": todo_id})
        assert not r2.success
        assert "未提供" in r2.content

    @pytest.mark.asyncio
    async def test_list_pending(self, tool, tmp_data_dir):
        await tool.call({"action": "add", "title": "任务A"})
        r = await tool.call({"action": "add", "title": "任务B"})
        todo_id = r.content.split("ID: ")[1].split("]")[0]
        await tool.call({"action": "complete", "id": todo_id})

        r2 = await tool.call({"action": "list", "status": "pending"})
        assert r2.success
        assert "任务A" in r2.content
        assert "任务B" not in r2.content

    @pytest.mark.asyncio
    async def test_list_done(self, tool, tmp_data_dir):
        r = await tool.call({"action": "add", "title": "已完成任务"})
        todo_id = r.content.split("ID: ")[1].split("]")[0]
        await tool.call({"action": "complete", "id": todo_id})

        r2 = await tool.call({"action": "list", "status": "done"})
        assert r2.success
        assert "已完成任务" in r2.content

    @pytest.mark.asyncio
    async def test_list_empty(self, tool, tmp_data_dir):
        r = await tool.call({"action": "list"})
        assert r.success
        assert "暂无" in r.content

    @pytest.mark.asyncio
    async def test_priority_ordering(self, tool, tmp_data_dir):
        await tool.call({"action": "add", "title": "低优先", "priority": "low"})
        await tool.call({"action": "add", "title": "高优先", "priority": "high"})
        await tool.call({"action": "add", "title": "中优先", "priority": "medium"})

        r = await tool.call({"action": "list"})
        assert r.success
        lines = r.content.split("\n")
        # High priority should appear before medium and low
        high_idx = next(i for i, l in enumerate(lines) if "高优先" in l)
        low_idx = next(i for i, l in enumerate(lines) if "低优先" in l)
        assert high_idx < low_idx

    @pytest.mark.asyncio
    async def test_unknown_action(self, tool, tmp_data_dir):
        r = await tool.call({"action": "unknown"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_atomic_write(self, tool, tmp_data_dir):
        """Verify atomic write: no .tmp file left after add."""
        _, _, todos_file = tmp_data_dir
        await tool.call({"action": "add", "title": "原子写入"})
        assert todos_file.exists()
        assert not (todos_file.with_suffix(".tmp")).exists()

    @pytest.mark.asyncio
    async def test_data_persistence(self, tool, tmp_data_dir):
        """Verify data is written as valid JSON."""
        _, _, todos_file = tmp_data_dir
        await tool.call({"action": "add", "title": "持久化测试", "priority": "high"})

        with open(todos_file, "r") as f:
            data = json.load(f)
        assert len(data["todos"]) == 1
        assert data["todos"][0]["title"] == "持久化测试"
        assert data["todos"][0]["priority"] == "high"

    def test_name(self, tool):
        assert tool.name() == "todo"
