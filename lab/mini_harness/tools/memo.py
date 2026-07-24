"""
mini_harness/tools/memo.py - Personal memory & todo management tools
"""

import asyncio
import json
import os
import secrets
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from mini_harness.core.tool import Tool, ToolResult

# Data storage directory
DATA_DIR = Path.home() / ".miniharness"
MEMOS_FILE = DATA_DIR / "memos.json"
TODOS_FILE = DATA_DIR / "todos.json"

# Per-file async locks to prevent concurrent access
_locks: Dict[str, asyncio.Lock] = {}


def _get_lock(filepath: Path) -> asyncio.Lock:
    """Get or create a per-file lock (lazy init, event-loop safe)."""
    key = str(filepath)
    if key not in _locks:
        _locks[key] = asyncio.Lock()
    return _locks[key]


def _ensure_data_dir():
    """确保数据目录存在"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_json(filepath: Path) -> Dict:
    """加载 JSON 文件，不存在则返回空结构"""
    if not filepath.exists():
        return {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def _save_json(filepath: Path, data: Dict):
    """原子写入 JSON 文件（write-to-temp + rename 防损坏）"""
    _ensure_data_dir()
    tmp_path = filepath.with_suffix(".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, filepath)


def _generate_id() -> str:
    """生成简短唯一 ID（时间戳 + 随机后缀防冲突）"""
    ts = hex(int(time.time() * 1000))[2:][-8:]
    rand = secrets.token_hex(2)
    return f"{ts}{rand}"


# ============ MemoTool ============


class MemoTool(Tool):
    """笔记记忆工具：保存、搜索、管理个人笔记，跨对话持久化。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        action = params.get("action", "list")

        try:
            if action == "save":
                return await self._save(params, start)
            elif action == "list":
                return await self._list(params, start)
            elif action == "search":
                return await self._search(params, start)
            elif action == "delete":
                return await self._delete(params, start)
            else:
                return ToolResult(
                    False,
                    f"未知操作: {action}，支持: save/list/search/delete",
                    time.time() - start,
                )
        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    async def _save(self, params: Dict, start: float) -> ToolResult:
        content = params.get("content", "")
        tags = params.get("tags", [])
        memo_id = params.get("id")  # 可选，用于更新

        if not content:
            return ToolResult(False, "content 不能为空", time.time() - start)

        async with _get_lock(MEMOS_FILE):
            data = _load_json(MEMOS_FILE)
            memos = data.get("memos", [])

            now = datetime.now().isoformat()

            if memo_id:
                for memo in memos:
                    if memo["id"] == memo_id:
                        memo["content"] = content
                        memo["tags"] = tags
                        memo["updated_at"] = now
                        _save_json(MEMOS_FILE, {"memos": memos})
                        return ToolResult(
                            True,
                            f"✅ 笔记已更新 [ID: {memo_id}]\n内容: {content}",
                            time.time() - start,
                        )
                return ToolResult(False, f"未找到 ID: {memo_id}", time.time() - start)
            else:
                new_id = _generate_id()
                memo = {
                    "id": new_id,
                    "content": content,
                    "tags": tags,
                    "created_at": now,
                    "updated_at": now,
                }
                memos.append(memo)
                _save_json(MEMOS_FILE, {"memos": memos})
                return ToolResult(
                    True,
                    f"📝 笔记已保存 [ID: {new_id}]\n内容: {content}\n标签: {', '.join(tags) if tags else '无'}",
                    time.time() - start,
                )

    async def _list(self, params: Dict, start: float) -> ToolResult:
        tag_filter = params.get("tag")
        limit = params.get("limit", 20)

        data = _load_json(MEMOS_FILE)
        memos = data.get("memos", [])

        if tag_filter:
            memos = [m for m in memos if tag_filter in m.get("tags", [])]

        if not memos:
            msg = f"没有找到{'标签为 ' + tag_filter + ' 的' if tag_filter else ''}笔记"
            return ToolResult(True, f"📭 {msg}", time.time() - start)

        # 按时间倒序，取最新
        memos = sorted(memos, key=lambda x: x.get("created_at", ""), reverse=True)[:limit]

        lines = [f"📚 共 {len(memos)} 条笔记：\n"]
        for m in memos:
            tags_str = f" [{', '.join(m.get('tags', []))}]" if m.get("tags") else ""
            created = m.get("created_at", "")[:10]
            preview = m["content"][:80] + ("..." if len(m["content"]) > 80 else "")
            lines.append(f"  [{m['id']}] {created}{tags_str}\n    {preview}")

        return ToolResult(True, "\n".join(lines), time.time() - start)

    async def _search(self, params: Dict, start: float) -> ToolResult:
        keyword = params.get("keyword", "")

        if not keyword:
            return ToolResult(False, "keyword 不能为空", time.time() - start)

        data = _load_json(MEMOS_FILE)
        memos = data.get("memos", [])

        keyword_lower = keyword.lower()
        matches = [
            m
            for m in memos
            if keyword_lower in m.get("content", "").lower()
            or keyword_lower in " ".join(m.get("tags", [])).lower()
        ]

        if not matches:
            return ToolResult(True, f"🔍 未找到包含「{keyword}」的笔记", time.time() - start)

        matches = sorted(matches, key=lambda x: x.get("created_at", ""), reverse=True)

        lines = [f"🔍 找到 {len(matches)} 条相关笔记：\n"]
        for m in matches:
            tags_str = f" [{', '.join(m.get('tags', []))}]" if m.get("tags") else ""
            created = m.get("created_at", "")[:10]
            preview = m["content"][:100] + ("..." if len(m["content"]) > 100 else "")
            lines.append(f"  [{m['id']}] {created}{tags_str}\n    {preview}")

        return ToolResult(True, "\n".join(lines), time.time() - start)

    async def _delete(self, params: Dict, start: float) -> ToolResult:
        memo_id = params.get("id", "")

        if not memo_id:
            return ToolResult(False, "id 不能为空", time.time() - start)

        async with _get_lock(MEMOS_FILE):
            data = _load_json(MEMOS_FILE)
            memos = data.get("memos", [])

            original_len = len(memos)
            memos = [m for m in memos if m["id"] != memo_id]

            if len(memos) == original_len:
                return ToolResult(False, f"未找到 ID: {memo_id}", time.time() - start)

            _save_json(MEMOS_FILE, {"memos": memos})
            return ToolResult(True, f"🗑️ 笔记 [{memo_id}] 已删除", time.time() - start)

    def name(self) -> str:
        return "memo"

    def description(self) -> str:
        return "Personal notes with persistent storage. Actions: save (content, tags), list (tag?, limit?), search (keyword), delete (id)."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["save", "list", "search", "delete"]},
                "content": {"type": "string", "description": "Note content"},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "Tags for categorization"},
                "id": {"type": "string", "description": "Note ID (for update or delete)"},
                "keyword": {"type": "string", "description": "Search keyword"},
                "tag": {"type": "string", "description": "Filter by tag"},
                "limit": {"type": "integer", "description": "Max results", "default": 20},
            },
        }


# ============ TodoTool ============


class TodoTool(Tool):
    """待办任务工具：添加、查看、完成、删除任务，跨对话持久化。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        action = params.get("action", "list")

        try:
            if action == "add":
                return await self._add(params, start)
            elif action == "list":
                return await self._list(params, start)
            elif action == "complete":
                return await self._complete(params, start)
            elif action == "delete":
                return await self._delete(params, start)
            elif action == "update":
                return await self._update(params, start)
            else:
                return ToolResult(
                    False,
                    f"未知操作: {action}，支持: add/list/complete/delete/update",
                    time.time() - start,
                )
        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    async def _add(self, params: Dict, start: float) -> ToolResult:
        title = params.get("title", "")
        priority = params.get("priority", "medium")
        due_date = params.get("due_date")

        if not title:
            return ToolResult(False, "title 不能为空", time.time() - start)

        async with _get_lock(TODOS_FILE):
            data = _load_json(TODOS_FILE)
            todos = data.get("todos", [])

            new_id = _generate_id()
            now = datetime.now().isoformat()

            todo = {
                "id": new_id,
                "title": title,
                "done": False,
                "priority": priority,
                "due_date": due_date,
                "created_at": now,
                "completed_at": None,
            }
            todos.append(todo)
            _save_json(TODOS_FILE, {"todos": todos})

        priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(priority, "⚪")
        due_str = f" (截止: {due_date})" if due_date else ""

        return ToolResult(
            True,
            f"✅ 任务已添加 [ID: {new_id}]\n{priority_emoji} {title}{due_str}",
            time.time() - start,
        )

    async def _list(self, params: Dict, start: float) -> ToolResult:
        status_filter = params.get("status")  # all/pending/done

        data = _load_json(TODOS_FILE)
        todos = data.get("todos", [])

        if status_filter == "pending":
            todos = [t for t in todos if not t.get("done")]
        elif status_filter == "done":
            todos = [t for t in todos if t.get("done")]

        if not todos:
            msg = "暂无待办任务" if status_filter != "done" else "暂无已完成任务"
            return ToolResult(True, f"📭 {msg}", time.time() - start)

        # 排序：未完成在前，按优先级和创建时间排序
        priority_order = {"high": 0, "medium": 1, "low": 2}
        todos = sorted(
            todos,
            key=lambda t: (t.get("done", False), priority_order.get(t.get("priority", "medium"), 1)),
        )

        pending_count = sum(1 for t in todos if not t.get("done"))
        done_count = sum(1 for t in todos if t.get("done"))

        lines = [f"📋 任务列表 (待办: {pending_count}, 已完成: {done_count})\n"]

        for t in todos:
            status = "✅" if t.get("done") else "⬜"
            priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(t.get("priority", "medium"), "⚪")
            due = f" (截止: {t['due_date']})" if t.get("due_date") else ""
            lines.append(f"  {status} [{t['id']}] {priority_emoji} {t['title']}{due}")

        return ToolResult(True, "\n".join(lines), time.time() - start)

    async def _complete(self, params: Dict, start: float) -> ToolResult:
        todo_id = params.get("id", "")

        if not todo_id:
            return ToolResult(False, "id 不能为空", time.time() - start)

        async with _get_lock(TODOS_FILE):
            data = _load_json(TODOS_FILE)
            todos = data.get("todos", [])

            for todo in todos:
                if todo["id"] == todo_id:
                    todo["done"] = True
                    todo["completed_at"] = datetime.now().isoformat()
                    _save_json(TODOS_FILE, {"todos": todos})
                    return ToolResult(True, f"🎉 任务已完成: {todo['title']}", time.time() - start)

            return ToolResult(False, f"未找到 ID: {todo_id}", time.time() - start)

    async def _delete(self, params: Dict, start: float) -> ToolResult:
        todo_id = params.get("id", "")

        if not todo_id:
            return ToolResult(False, "id 不能为空", time.time() - start)

        async with _get_lock(TODOS_FILE):
            data = _load_json(TODOS_FILE)
            todos = data.get("todos", [])

            original_len = len(todos)
            todos = [t for t in todos if t["id"] != todo_id]

            if len(todos) == original_len:
                return ToolResult(False, f"未找到 ID: {todo_id}", time.time() - start)

            _save_json(TODOS_FILE, {"todos": todos})
            return ToolResult(True, f"🗑️ 任务 [{todo_id}] 已删除", time.time() - start)

    async def _update(self, params: Dict, start: float) -> ToolResult:
        todo_id = params.get("id", "")
        title = params.get("title")
        priority = params.get("priority")
        due_date = params.get("due_date")

        if not todo_id:
            return ToolResult(False, "id 不能为空", time.time() - start)

        async with _get_lock(TODOS_FILE):
            data = _load_json(TODOS_FILE)
            todos = data.get("todos", [])

            for todo in todos:
                if todo["id"] == todo_id:
                    updated = []
                    if title:
                        todo["title"] = title
                        updated.append("标题")
                    if priority:
                        todo["priority"] = priority
                        updated.append("优先级")
                    if due_date:
                        todo["due_date"] = due_date
                        updated.append("截止日期")

                    if not updated:
                        return ToolResult(False, "未提供任何更新内容", time.time() - start)

                    _save_json(TODOS_FILE, {"todos": todos})
                    return ToolResult(
                        True,
                        f"✏️ 任务已更新: {todo['title']} ({', '.join(updated)})",
                        time.time() - start,
                    )

            return ToolResult(False, f"未找到 ID: {todo_id}", time.time() - start)

    def name(self) -> str:
        return "todo"

    def description(self) -> str:
        return "Manage todo tasks with persistent storage. Actions: add (title, priority?, due_date?), list (status?), complete (id), delete (id), update (id, title?, priority?, due_date?)."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["add", "list", "complete", "delete", "update"]},
                "title": {"type": "string", "description": "Task title"},
                "priority": {"type": "string", "enum": ["high", "medium", "low"], "default": "medium"},
                "due_date": {"type": "string", "description": "Due date (YYYY-MM-DD)"},
                "id": {"type": "string", "description": "Task ID"},
                "status": {"type": "string", "enum": ["all", "pending", "done"], "description": "Filter by status"},
            },
        }
