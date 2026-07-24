"""
mcp/tool_wrapper.py - MCP 工具 → mini_harness.core.tool.Tool 适配器

把 MCP server 暴露的工具包装成 mini_harness 的 Tool 接口，让它们能无缝接入
现有 ToolRegistry / SecureToolExecutor / 并行执行流水线。

真实 stdio / streamable_http transport 由 mcp/integration.py 的 _get_client
负责（目前内置 mock；真实实现留 TODO）。
"""

import asyncio
import logging
import time
from typing import Any, Dict, Optional

from mini_harness.core.tool import Tool, ToolResult
from mini_harness.mcp.integration import CachedToolSchema, MCPToolRegistry

logger = logging.getLogger(__name__)


class MCPToolWrapper(Tool):
    """把单个 MCP 工具包装成 mini_harness Tool 接口

    工具名（对外暴露）格式：`mcp_<server_id>_<tool_name>`，避免与本地工具重名冲突。
    例如 MCP server "filesystem" 提供的 "read_file" 工具，对外是 `mcp_filesystem_read_file`。
    """

    NAME_PREFIX = "mcp_"

    def __init__(
        self,
        mcp_registry: MCPToolRegistry,
        schema: CachedToolSchema,
    ):
        self._mcp_registry = mcp_registry
        self._server_id = schema.server_id
        self._raw_tool_name = schema.tool_name  # MCP 工具真实名字
        self._description = schema.description
        self._input_schema = schema.input_schema

    @property
    def exposed_name(self) -> str:
        """对外暴露给 LLM 的工具名（带 mcp_ 前缀）"""
        return f"{self.NAME_PREFIX}{self._server_id}_{self._raw_tool_name}"

    @property
    def raw_tool_name(self) -> str:
        return self._raw_tool_name

    @property
    def server_id(self) -> str:
        return self._server_id

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        """调用底层 MCP server 工具

        MCPToolRegistry.call_tool 已经返回 (success, result, error)。
        我们把它包装成 ToolResult，让 SecureToolExecutor 和上层无需感知。
        """
        start = time.time()
        try:
            success, result, error = await self._mcp_registry.call_tool(
                self._raw_tool_name, params
            )
            if not success:
                return ToolResult(
                    success=False,
                    content=error or "MCP tool call failed (no error message)",
                    execution_time=time.time() - start,
                    error_type="MCPError",
                )
            return ToolResult(
                success=True,
                content=str(result) if result is not None else "",
                execution_time=time.time() - start,
            )
        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                content=f"MCP tool '{self.exposed_name}' timed out",
                execution_time=time.time() - start,
                error_type="TimeoutError",
            )
        except Exception as e:
            logger.exception("MCP tool call failed: %s", self.exposed_name)
            return ToolResult(
                success=False,
                content=str(e),
                execution_time=time.time() - start,
                error_type=type(e).__name__,
            )

    def name(self) -> str:
        return self.exposed_name

    def description(self) -> str:
        # 在 description 前标注 source，让 LLM 知道这是 MCP 工具（便于用户理解 agent 选了谁）
        return f"[MCP/{self._server_id}] {self._description}"

    def input_schema(self) -> Dict[str, Any]:
        return self._input_schema


async def discover_and_register_mcp_tools(
    registry,  # mini_harness.tools.registry.ToolRegistry
    mcp_registry: MCPToolRegistry,
    config_path: Optional[str] = None,
) -> Dict[str, Any]:
    """从 mcp_servers.json 加载 server 配置，discover tools，注册到 ToolRegistry。

    Args:
        registry: mini_harness 的 ToolRegistry
        mcp_registry: MCPToolRegistry 实例（外面 new 进来或复用）
        config_path: mcp_servers.json 路径，None 则不加载任何 server

    Returns:
        一个 status dict：{"enabled_servers": [...], "tools_registered": [...], "errors": [...]}
    """
    import json
    import os

    from mini_harness.mcp.integration import MCPServerConfig

    status = {
        "enabled_servers": [],
        "tools_registered": [],
        "errors": [],
    }

    if not config_path or not os.path.exists(config_path):
        return status

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except (json.JSONDecodeError, IOError, OSError) as e:
        status["errors"].append(f"failed to read {config_path}: {e}")
        return status

    servers_cfg = cfg.get("servers", [])

    # 1. 注册所有 enabled server
    for srv in servers_cfg:
        if not srv.get("enabled", False):
            continue
        # 跳过以 _ 开头的字段（如 _note / _comment）
        server_fields = {k: v for k, v in srv.items() if not k.startswith("_")}
        try:
            server_config = MCPServerConfig(**server_fields)
            await mcp_registry.add_server(server_config)
            status["enabled_servers"].append({
                "server_id": srv["server_id"],
                "transport_type": srv.get("transport_type", "?"),
            })
        except Exception as e:
            status["errors"].append(
                f"failed to add server {srv.get('server_id', '?')}: {e}"
            )

    if not status["enabled_servers"]:
        return status

    # 2. discover tools (force=True，跳过 5min 缓存)
    try:
        await mcp_registry.discover_tools(force=True)
    except Exception as e:
        status["errors"].append(f"discover_tools failed: {e}")
        return status

    # 3. 为每个 discovered tool 创建 MCPToolWrapper 并注册到 ToolRegistry
    for tool_name in list(mcp_registry.tool_to_servers.keys()):
        schema = await mcp_registry.get_tool_schema(tool_name)
        if schema is None:
            status["errors"].append(f"failed to get schema for {tool_name}")
            continue
        wrapper = MCPToolWrapper(mcp_registry, schema)
        registry.register(wrapper)
        status["tools_registered"].append(wrapper.exposed_name)

    return status