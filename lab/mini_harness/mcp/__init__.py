"""MiniHarness MCP集成模块"""

from .integration import MCPToolRegistry, MiniHarnessWithMCP
from .tool_wrapper import MCPToolWrapper, discover_and_register_mcp_tools

__all__ = [
    "MCPToolRegistry",
    "MiniHarnessWithMCP",
    "MCPToolWrapper",
    "discover_and_register_mcp_tools",
]
