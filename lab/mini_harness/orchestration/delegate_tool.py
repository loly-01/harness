"""
orchestration/delegate_tool.py - 把子任务委托给 sub-agent 的工具

LLM 看到的主 agent 工具之一。让 LLM 在觉得某个任务可以独立并发做时，主动调用
delegate_task 把子任务扔给 sub-agent，sub-agent 在隔离 context 中异步跑完返回结果。

依赖 OrchestrationEngine（必须在 OrchestrationEngine.initialize_subagent_factory
时传入 executor 才能真做事，否则走 mock）。
"""

import asyncio
import json
import secrets
import time
from typing import Any, Dict, Optional

from mini_harness.core.tool import Tool, ToolResult
from mini_harness.orchestration.engine import OrchestrationEngine, TaskType


class DelegateTaskTool(Tool):
    """把独立子任务委托给 sub-agent 执行。

    适用场景（LLM 视角）：
    - 当前任务可拆成多个独立子查询（如"查天气、查航班、查酒店"互不依赖）
    - 子任务需要在隔离 context 中执行，不污染主 agent 对话历史

    不适用：
    - 需要根据子任务结果调整后续步骤的（应该串行而不是 delegate）
    - 子任务需要主 agent 已有的中间状态（context 不共享）

    Args:
        orchestration_engine: 已初始化（initialize_subagent_factory 已调用）的引擎
        default_timeout: 单个子任务超时（秒）
    """

    def __init__(
        self,
        orchestration_engine: OrchestrationEngine,
        default_timeout: float = 60.0,
    ):
        self._engine = orchestration_engine
        self._default_timeout = default_timeout

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        task: str = params.get("task", "").strip()
        timeout: float = float(params.get("timeout", self._default_timeout))

        if not task:
            return ToolResult(
                success=False,
                content="task 不能为空",
                execution_time=time.time() - start,
                error_type="ValueError",
            )

        if self._engine.subagent_factory is None:
            return ToolResult(
                success=False,
                content="OrchestrationEngine 未初始化 subagent_factory（initialize_subagent_factory 未调用）",
                execution_time=time.time() - start,
                error_type="NotInitialized",
            )

        # 给每个 sub-agent 一个唯一 ID（方便追踪 / 日志关联）
        # 用 ms 时间戳 + 随机后缀，避免快连续调用撞同一毫秒
        sub_id = f"delegate_{int(time.time() * 1000)}_{secrets.token_hex(3)}"
        try:
            sub = self._engine.subagent_factory.create_subagent(
                sub_id, TaskType.LOCAL_AGENT
            )
        except Exception as e:
            return ToolResult(
                success=False,
                content=f"创建 sub-agent 失败: {e}",
                execution_time=time.time() - start,
                error_type=type(e).__name__,
            )

        try:
            result = await asyncio.wait_for(
                sub.execute(task), timeout=timeout
            )
            # SubAgent.execute 已经返回结构化 dict；展平给 LLM 看
            payload = {
                "subagent_id": result.get("subagent_id"),
                "task": result.get("task"),
                "execution_result": result.get("result", {}),
            }
            return ToolResult(
                success=True,
                content=json.dumps(payload, ensure_ascii=False, indent=2),
                execution_time=time.time() - start,
            )
        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                content=f"sub-agent 执行超时（{timeout}s）。可拆小任务或调大 timeout。",
                execution_time=time.time() - start,
                error_type="TimeoutError",
            )
        except Exception as e:
            return ToolResult(
                success=False,
                content=f"sub-agent 执行异常: {e}",
                execution_time=time.time() - start,
                error_type=type(e).__name__,
            )

    def name(self) -> str:
        return "delegate_task"

    def description(self) -> str:
        return (
            "把独立子任务委托给 sub-agent 异步执行。sub-agent 在隔离 context 中跑，"
            "不污染主对话历史，返回结构化结果。适用：可并行做的独立查询、需要隔离上下文的子任务。"
            "不适用：需要根据中间结果调整后续步骤的场景。"
        )

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "task": {
                    "type": "string",
                    "description": "子任务描述（自然语言），sub-agent 拿到后会自己决定用什么工具完成",
                },
                "timeout": {
                    "type": "number",
                    "description": "超时秒数（默认 60）",
                    "default": 60,
                },
            },
            "required": ["task"],
        }