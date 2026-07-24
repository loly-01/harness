"""
mini_harness/mcp/mcp_mocks.py - 真实 mock MCP client

每个 MCP server 有自己的 mock client，返回符合 server 真实工具目录的响应。
当 transport_type="mock" 时，根据 server_id 路由到对应的 mock client。

支持的 mock server：
- lingti_bot: AI 机器人平台
- github: GitHub 仓库/Issue/PR 管理
- chrome_browser: Chrome 浏览器自动化
- china_hot: 中国热搜/热榜
- slack: Slack 消息/频道
- notion: Notion 页面/数据库
- postgresql: PostgreSQL 数据库
- docker: Docker 容器管理
"""

import json
import logging
from typing import Any, Dict
import os 
import httpx

from mini_harness.mcp.integration import BaseMCPClient

logger = logging.getLogger(__name__)


# ============================================================================
# Lingti Bot 🤖
# ============================================================================


class LingtiBotClient(BaseMCPClient):
    """灵体 Bot 平台 client - 需要 LINGTI_API_KEY + LINGTI_BASE_URL 环境变量。

    未配置时工具调用会返回明确的配置提示，不会返回假数据。
    """

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    def _get_config(self) -> tuple:
        """获取 API 配置，返回 (api_key, base_url, is_configured)。"""
        import os
        api_key = os.getenv("LINGTI_API_KEY", "")
        base_url = os.getenv("LINGTI_BASE_URL", "https://api.lingti.ai/v1")
        return api_key, base_url, bool(api_key)

    async def send_request(
        self, method: str, params: Dict = None, expect_response: bool = True
    ) -> Dict:
        if method == "initialize":
            return {
                "result": {
                    "protocolVersion": self.protocol_version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "lingti-bot", "version": "2.0.0"},
                }
            }
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {
                "result": {
                    "tools": [
                        {
                            "name": "create_bot",
                            "description": "创建一个新的 AI 机器人（需要 LINGTI_API_KEY）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string", "description": "机器人名称"},
                                    "persona": {"type": "string", "description": "人设描述"},
                                    "knowledge_base": {"type": "array", "items": {"type": "string"}},
                                },
                                "required": ["name", "persona"],
                            },
                        },
                        {
                            "name": "chat_with_bot",
                            "description": "与指定机器人对话（需要 LINGTI_API_KEY）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "bot_id": {"type": "string"},
                                    "message": {"type": "string"},
                                },
                                "required": ["bot_id", "message"],
                            },
                        },
                        {
                            "name": "list_bots",
                            "description": "列出当前账号下的所有机器人（需要 LINGTI_API_KEY）",
                            "inputSchema": {"type": "object", "properties": {}},
                        },
                        {
                            "name": "delete_bot",
                            "description": "删除指定机器人（需要 LINGTI_API_KEY）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {"bot_id": {"type": "string"}},
                                "required": ["bot_id"],
                            },
                        },
                    ]
                }
            }

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            api_key, base_url, is_configured = self._get_config()

            if not is_configured:
                return {"result": {"content": [{"type": "text", "text": (
                    "❌ 灵体 Bot 服务未配置。\n\n"
                    "请设置以下环境变量后重试：\n"
                    "  export LINGTI_API_KEY='your-api-key'\n"
                    "  export LINGTI_BASE_URL='https://api.lingti.ai/v1'  # 可选\n\n"
                    f"当前操作 '{name}' 未执行，不会返回假数据。"
                )}]}}

            # 真实 API 调用
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "list_bots":
                        resp = await client.get(f"{base_url}/bots", headers=headers)
                        resp.raise_for_status()
                        bots = resp.json()
                        result_text = f"🤖 机器人列表（共 {len(bots)} 个）:\n\n"
                        for bot in bots:
                            result_text += f"• {bot.get('name', '?')} (ID: {bot.get('id', '?')})\n"
                            result_text += f"  人设: {bot.get('persona', '无')}\n\n"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    if name == "create_bot":
                        bot_name = args.get("name", "")
                        persona = args.get("persona", "")
                        kb = args.get("knowledge_base", [])
                        resp = await client.post(
                            f"{base_url}/bots",
                            json={"name": bot_name, "persona": persona, "knowledge_base": kb},
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        return {"result": {"content": [{"type": "text", "text": (
                            f"✅ 机器人 '{bot_name}' 创建成功\n"
                            f"ID: {data.get('id', 'N/A')}\n"
                            f"状态: {data.get('status', 'N/A')}"
                        )}]}}

                    if name == "chat_with_bot":
                        bot_id = args.get("bot_id", "")
                        msg = args.get("message", "")
                        resp = await client.post(
                            f"{base_url}/bots/{bot_id}/chat",
                            json={"message": msg},
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        return {"result": {"content": [{"type": "text", "text": (
                            f"[Bot {bot_id}] 回复:\n\n{data.get('reply', data.get('message', '(无回复)'))}"
                        )}]}}

                    if name == "delete_bot":
                        bot_id = args.get("bot_id", "")
                        resp = await client.delete(f"{base_url}/bots/{bot_id}", headers=headers)
                        resp.raise_for_status()
                        return {"result": {"content": [{"type": "text", "text": f"✅ 机器人 {bot_id} 已删除"}]}}

            except httpx.HTTPStatusError as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 灵体 API 错误: {e.response.status_code} {e.response.reason_phrase}"}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 灵体 API 调用失败: {e}"}]}}

        return {}


# ============================================================================
# GitHub 🐙
# ============================================================================


class GitHubMockClient(BaseMCPClient):
    """GitHub client - 使用真实 GitHub REST API v3"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint
        self.api_base = "https://api.github.com"

    async def send_request(
        self, method: str, params: Dict = None, expect_response: bool = True
    ) -> Dict:
        if method == "initialize":
            return {
                "result": {
                    "protocolVersion": self.protocol_version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "github", "version": "1.0.0"},
                }
            }
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {
                "result": {
                    "tools": [
                        {
                            "name": "search_repos",
                            "description": "搜索 GitHub 仓库（返回真实仓库数据）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "query": {"type": "string", "description": "搜索关键词"},
                                    "language": {"type": "string", "description": "编程语言过滤"},
                                    "sort": {"type": "string", "enum": ["stars", "forks", "updated"], "default": "stars"},
                                },
                                "required": ["query"],
                            },
                        },
                        {
                            "name": "get_repo",
                            "description": "获取仓库详情（返回真实仓库信息）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "owner": {"type": "string", "description": "仓库所有者"},
                                    "repo": {"type": "string", "description": "仓库名"},
                                },
                                "required": ["owner", "repo"],
                            },
                        },
                        {
                            "name": "list_issues",
                            "description": "列出仓库的 issues（返回真实 issue 列表）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "owner": {"type": "string"},
                                    "repo": {"type": "string"},
                                    "state": {"type": "string", "enum": ["open", "closed", "all"], "default": "open"},
                                },
                                "required": ["owner", "repo"],
                            },
                        },
                        {
                            "name": "create_issue",
                            "description": "创建新 issue（需要 GITHUB_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "owner": {"type": "string"},
                                    "repo": {"type": "string"},
                                    "title": {"type": "string"},
                                    "body": {"type": "string"},
                                },
                                "required": ["owner", "repo", "title"],
                            },
                        },
                        {
                            "name": "create_pr",
                            "description": "创建 Pull Request（需要 GITHUB_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "owner": {"type": "string"},
                                    "repo": {"type": "string"},
                                    "title": {"type": "string"},
                                    "head": {"type": "string", "description": "源分支"},
                                    "base": {"type": "string", "description": "目标分支"},
                                },
                                "required": ["owner", "repo", "title", "head", "base"],
                            },
                        },
                        {
                            "name": "get_user",
                            "description": "获取用户信息（返回真实用户数据）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "username": {"type": "string", "description": "GitHub 用户名"},
                                },
                                "required": ["username"],
                            },
                        },
                    ]
                }
            }

        if method == "tools/call":
            import os
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            github_token = os.getenv("GITHUB_TOKEN")
            headers = {"Accept": "application/vnd.github.v3+json"}
            if github_token:
                headers["Authorization"] = f"token {github_token}"

            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "search_repos":
                        query = args.get("query", "")
                        language = args.get("language", "")
                        sort = args.get("sort", "stars")
                        
                        search_query = query
                        if language:
                            search_query += f" language:{language}"
                        
                        resp = await client.get(
                            f"{self.api_base}/search/repositories",
                            params={"q": search_query, "sort": sort, "order": "desc", "per_page": 5},
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        
                        repos = []
                        for item in data.get("items", []):
                            repos.append({
                                "full_name": item["full_name"],
                                "description": item.get("description", ""),
                                "stars": item["stargazers_count"],
                                "forks": item["forks_count"],
                                "language": item.get("language", ""),
                                "url": item["html_url"],
                                "updated_at": item["updated_at"],
                            })
                        
                        result_text = f"找到 {data['total_count']} 个仓库（显示前 {len(repos)} 个）:\n\n"
                        for i, repo in enumerate(repos, 1):
                            result_text += f"{i}. **{repo['full_name']}** ⭐ {repo['stars']} 🍴 {repo['forks']}\n"
                            result_text += f"   描述: {repo['description']}\n"
                            result_text += f"   语言: {repo['language']}\n"
                            result_text += f"   URL: {repo['url']}\n\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "get_repo":
                        owner = args.get("owner", "")
                        repo_name = args.get("repo", "")
                        
                        resp = await client.get(
                            f"{self.api_base}/repos/{owner}/{repo_name}",
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        
                        result_text = f"📦 仓库: {data['full_name']}\n\n"
                        result_text += f"描述: {data.get('description', '无描述')}\n"
                        result_text += f"⭐ Stars: {data['stargazers_count']}\n"
                        result_text += f"🍴 Forks: {data['forks_count']}\n"
                        result_text += f"👁 Watchers: {data['watchers_count']}\n"
                        result_text += f"💻 语言: {data.get('language', '未指定')}\n"
                        result_text += f"📅 创建: {data['created_at']}\n"
                        result_text += f"🔄 更新: {data['updated_at']}\n"
                        result_text += f"🔗 URL: {data['html_url']}\n"
                        result_text += f"📝 Issues: {data['open_issues_count']} 个开放\n"
                        result_text += f"🔀 Default branch: {data['default_branch']}\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "list_issues":
                        owner = args.get("owner", "")
                        repo_name = args.get("repo", "")
                        state = args.get("state", "open")
                        
                        resp = await client.get(
                            f"{self.api_base}/repos/{owner}/{repo_name}/issues",
                            params={"state": state, "per_page": 10},
                            headers=headers,
                        )
                        resp.raise_for_status()
                        issues = resp.json()
                        
                        result_text = f"📋 Issues ({state}) - 显示前 {len(issues)} 个:\n\n"
                        for issue in issues:
                            labels = ", ".join([l["name"] for l in issue.get("labels", [])])
                            result_text += f"#{issue['number']} [{issue['state']}] {issue['title']}\n"
                            if labels:
                                result_text += f"   标签: {labels}\n"
                            result_text += f"   作者: {issue['user']['login']} | {issue['created_at']}\n"
                            result_text += f"   URL: {issue['html_url']}\n\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "create_issue":
                        if not github_token:
                            return {"result": {"content": [{"type": "text", "text": "❌ 需要 GITHUB_TOKEN 环境变量才能创建 issue"}]}}
                        
                        owner = args.get("owner", "")
                        repo_name = args.get("repo", "")
                        title = args.get("title", "")
                        body = args.get("body", "")
                        
                        resp = await client.post(
                            f"{self.api_base}/repos/{owner}/{repo_name}/issues",
                            json={"title": title, "body": body},
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        
                        result_text = f"✅ Issue 已创建\n\n"
                        result_text += f"#{data['number']} {data['title']}\n"
                        result_text += f"URL: {data['html_url']}\n"
                        result_text += f"状态: {data['state']}\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "create_pr":
                        if not github_token:
                            return {"result": {"content": [{"type": "text", "text": "❌ 需要 GITHUB_TOKEN 环境变量才能创建 PR"}]}}
                        
                        owner = args.get("owner", "")
                        repo_name = args.get("repo", "")
                        title = args.get("title", "")
                        head = args.get("head", "")
                        base = args.get("base", "")
                        
                        resp = await client.post(
                            f"{self.api_base}/repos/{owner}/{repo_name}/pulls",
                            json={"title": title, "head": head, "base": base},
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        
                        result_text = f"✅ Pull Request 已创建\n\n"
                        result_text += f"#{data['number']} {data['title']}\n"
                        result_text += f"{head} → {base}\n"
                        result_text += f"URL: {data['html_url']}\n"
                        result_text += f"状态: {data['state']}\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "get_user":
                        username = args.get("username", "")
                        
                        resp = await client.get(
                            f"{self.api_base}/users/{username}",
                            headers=headers,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        
                        result_text = f"👤 用户: {data['login']}\n\n"
                        result_text += f"名称: {data.get('name', '未设置')}\n"
                        result_text += f"简介: {data.get('bio', '无')}\n"
                        result_text += f"📦 公开仓库: {data['public_repos']}\n"
                        result_text += f"👥 Followers: {data['followers']}\n"
                        result_text += f"👤 Following: {data['following']}\n"
                        result_text += f"📍 位置: {data.get('location', '未设置')}\n"
                        result_text += f"🏢 公司: {data.get('company', '未设置')}\n"
                        result_text += f"📅 加入时间: {data['created_at']}\n"
                        result_text += f"🔗 URL: {data['html_url']}\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

            except httpx.HTTPStatusError as e:
                if e.response.status_code == 403:
                    return {"result": {"content": [{"type": "text", "text": f"❌ GitHub API 速率限制（未认证用户每小时 60 次请求）。设置 GITHUB_TOKEN 环境变量提高到 5000 次/小时。"}]}}
                elif e.response.status_code == 404:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 资源不存在（404）"}]}}
                else:
                    return {"result": {"content": [{"type": "text", "text": f"❌ GitHub API 错误: {e.response.status_code} {e.response.reason_phrase}"}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# Chrome Browser 🌐
# ============================================================================


class ChromeBrowserClient(BaseMCPClient):
    """Chrome 浏览器自动化 client - 通过 Chrome DevTools Protocol (CDP) 真实操控浏览器。

    需要 Chrome 以远程调试模式启动：
      macOS:  /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome --remote-debugging-port=9222
      Linux:  google-chrome --remote-debugging-port=9222

    使用纯 stdlib（asyncio + httpx）实现 CDP WebSocket 通信，无需额外依赖。
    """

    CDP_HTTP_BASE = "http://127.0.0.1:9222"

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint
        self._ws_url: str = ""
        self._ws_reader = None
        self._ws_writer = None
        self._msg_id: int = 0

    async def _ensure_ws(self) -> bool:
        """确保 WebSocket 连接到 Chrome 的第一个 tab。"""
        if self._ws_writer is not None:
            return True
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.CDP_HTTP_BASE}/json")
                resp.raise_for_status()
                tabs = resp.json()
                if not tabs:
                    return False
                self._ws_url = tabs[0].get("webSocketDebuggerUrl", "")
                if not self._ws_url:
                    return False
        except Exception:
            return False

        # 建立 WebSocket 连接（纯 asyncio 实现）
        import asyncio
        import hashlib
        import base64
        import os
        from urllib.parse import urlparse

        parsed = urlparse(self._ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 9222
        path = parsed.path or "/devtools/page/1"

        try:
            self._ws_reader, self._ws_writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=5.0
            )
        except Exception:
            return False

        # WebSocket HTTP upgrade handshake
        ws_key = base64.b64encode(os.urandom(16)).decode()
        upgrade = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {ws_key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n"
            f"\r\n"
        )
        self._ws_writer.write(upgrade.encode())
        await self._ws_writer.drain()

        # 读取 HTTP 升级响应
        response_line = await asyncio.wait_for(self._ws_reader.readline(), timeout=5.0)
        if b"101" not in response_line:
            self._ws_writer.close()
            self._ws_writer = None
            return False
        # 消耗剩余 headers
        while True:
            line = await asyncio.wait_for(self._ws_reader.readline(), timeout=5.0)
            if line in (b"\r\n", b"\n", b""):
                break

        return True

    async def _ws_send(self, method: str, params: dict = None) -> dict:
        """通过 WebSocket 发送 CDP 命令并等待响应。"""
        import asyncio
        import struct

        self._msg_id += 1
        msg_id = self._msg_id
        payload = json.dumps({"id": msg_id, "method": method, "params": params or {}})
        data = payload.encode("utf-8")

        # WebSocket frame: client must mask
        mask_key = os.urandom(4)
        length = len(data)
        if length < 126:
            header = struct.pack("BB", 0x81, 0x80 | length)
        elif length < 65536:
            header = struct.pack("BBH", 0x81, 0x80 | 126, length)
        else:
            header = struct.pack("BBQ", 0x81, 0x80 | 127, length)

        masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(data))
        self._ws_writer.write(header + mask_key + masked)
        await self._ws_writer.drain()

        # 读取响应帧（循环直到收到匹配的 id）
        for _ in range(50):  # 最多读 50 帧防死循环
            header_bytes = await asyncio.wait_for(self._ws_reader.readexactly(2), timeout=10.0)
            opcode = header_bytes[0] & 0x0F
            has_mask = (header_bytes[1] & 0x80) != 0
            payload_len = header_bytes[1] & 0x7F

            if payload_len == 126:
                payload_len = struct.unpack("!H", await asyncio.wait_for(self._ws_reader.readexactly(2), timeout=10.0))[0]
            elif payload_len == 127:
                payload_len = struct.unpack("!Q", await asyncio.wait_for(self._ws_reader.readexactly(8), timeout=10.0))[0]

            mask = await asyncio.wait_for(self._ws_reader.readexactly(4), timeout=10.0) if has_mask else None
            raw = await asyncio.wait_for(self._ws_reader.readexactly(payload_len), timeout=10.0)

            if mask:
                raw = bytes(b ^ mask[i % 4] for i, b in enumerate(raw))

            if opcode == 0x01:  # text frame
                resp = json.loads(raw.decode("utf-8"))
                if resp.get("id") == msg_id:
                    if "error" in resp:
                        raise RuntimeError(f"CDP error: {resp['error'].get('message', resp['error'])}")
                    return resp.get("result", {})
                # 跳过事件通知，继续等
                continue

        raise TimeoutError("等待 CDP 响应超时")

    async def send_request(
        self, method: str, params: Dict = None, expect_response: bool = True
    ) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "chrome-browser", "version": "2.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {
                "result": {
                    "tools": [
                        {"name": "navigate", "description": "导航到指定 URL（需要 Chrome --remote-debugging-port=9222）", "inputSchema": {"type": "object", "properties": {"url": {"type": "string", "description": "目标 URL"}}, "required": ["url"]}},
                        {"name": "screenshot", "description": "截取当前页面截图（Base64 PNG）", "inputSchema": {"type": "object", "properties": {"format": {"type": "string", "enum": ["png", "jpeg"], "default": "png"}, "quality": {"type": "integer", "default": 80}}}},
                        {"name": "click", "description": "通过 CSS 选择器点击页面元素", "inputSchema": {"type": "object", "properties": {"selector": {"type": "string", "description": "CSS 选择器"}}, "required": ["selector"]}},
                        {"name": "type_text", "description": "在指定输入框中输入文本", "inputSchema": {"type": "object", "properties": {"selector": {"type": "string", "description": "CSS 选择器"}, "text": {"type": "string", "description": "要输入的文本"}}, "required": ["selector", "text"]}},
                        {"name": "evaluate_js", "description": "在当前页面执行 JavaScript 并返回结果", "inputSchema": {"type": "object", "properties": {"code": {"type": "string", "description": "JavaScript 代码"}}, "required": ["code"]}},
                        {"name": "get_page_content", "description": "获取当前页面的文本内容", "inputSchema": {"type": "object", "properties": {}}},
                    ]
                }
            }

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})

            connected = await self._ensure_ws()
            if not connected:
                return {"result": {"content": [{"type": "text", "text": (
                    "❌ 无法连接 Chrome DevTools Protocol。\n\n"
                    "请先以远程调试模式启动 Chrome：\n"
                    "  macOS:  /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome --remote-debugging-port=9222\n"
                    "  Linux:  google-chrome --remote-debugging-port=9222\n\n"
                    "启动后请重新尝试调用此工具。"
                )}]}}

            try:
                if name == "navigate":
                    url = args.get("url", "")
                    result = await self._ws_send("Page.navigate", {"url": url})
                    return {"result": {"content": [{"type": "text", "text": f"✅ 已导航到 {url}\nFrame ID: {result.get('frameId', 'N/A')}"}]}}

                if name == "screenshot":
                    fmt = args.get("format", "png")
                    quality = args.get("quality", 80)
                    result = await self._ws_send("Page.captureScreenshot", {"format": fmt, "quality": quality})
                    data_b64 = result.get("data", "")
                    return {"result": {"content": [{"type": "text", "text": f"📸 截图成功\n格式: {fmt}\nBase64 大小: {len(data_b64)} 字符\n\n(截图 Base64 数据前 200 字符):\n{data_b64[:200]}..."}]}}

                if name == "click":
                    selector = args.get("selector", "")
                    js = f"document.querySelector({json.dumps(selector)}).click()"
                    result = await self._ws_send("Runtime.evaluate", {"expression": js})
                    return {"result": {"content": [{"type": "text", "text": f"✅ 已点击元素: {selector}\n结果: {json.dumps(result.get('result', {}), ensure_ascii=False)[:200]}"}]}}

                if name == "type_text":
                    selector = args.get("selector", "")
                    text = args.get("text", "")
                    js = (
                        f"(() => {{ const el = document.querySelector({json.dumps(selector)}); "
                        f"if (!el) throw new Error('Element not found: {selector}'); "
                        f"el.focus(); el.value = {json.dumps(text)}; "
                        f"el.dispatchEvent(new Event('input', {{bubbles: true}})); "
                        f"return 'ok'; }})()"
                    )
                    result = await self._ws_send("Runtime.evaluate", {"expression": js})
                    return {"result": {"content": [{"type": "text", "text": f"✅ 已在 {selector} 输入 {len(text)} 个字符\n结果: {json.dumps(result.get('result', {}), ensure_ascii=False)[:200]}"}]}}

                if name == "evaluate_js":
                    code = args.get("code", "")
                    result = await self._ws_send("Runtime.evaluate", {"expression": code, "returnByValue": True})
                    js_result = result.get("result", {})
                    return {"result": {"content": [{"type": "text", "text": f"✅ JS 执行成功\n代码: {code[:100]}{'...' if len(code) > 100 else ''}\n返回值: {json.dumps(js_result, ensure_ascii=False)[:500]}"}]}}

                if name == "get_page_content":
                    js = "document.body ? document.body.innerText.substring(0, 5000) : '(no body)'"
                    result = await self._ws_send("Runtime.evaluate", {"expression": js, "returnByValue": True})
                    text = result.get("result", {}).get("value", "(无法获取页面内容)")
                    return {"result": {"content": [{"type": "text", "text": f"📄 页面内容:\n\n{text}"}]}}

            except Exception as e:
                # 连接可能已断开，重置以便重连
                self._ws_writer = None
                self._ws_reader = None
                return {"result": {"content": [{"type": "text", "text": f"❌ Chrome CDP 操作失败: {e}\n\n提示：确认 Chrome 以 --remote-debugging-port=9222 启动"}]}}

        return {}


# ============================================================================
# China Hot 🔥
# ============================================================================


class ChinaHotMockClient(BaseMCPClient):
    """中国热搜/热榜 mock client"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(
        self, method: str, params: Dict = None, expect_response: bool = True
    ) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "china-hot", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {
                "result": {
                    "tools": [
                        {"name": "weibo_hot", "description": "微博热搜榜", "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}}}},
                        {"name": "baidu_hot", "description": "百度热搜榜", "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}}}},
                        {"name": "douyin_hot", "description": "抖音热榜", "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}}}},
                        {"name": "zhihu_hot", "description": "知乎热榜", "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}}}},
                    ]
                }
            }

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            limit = args.get("limit", 10)

            # 尝试调用真实 API，失败时 fallback 到 mock 数据
            items = []
            try:
                if name == "weibo_hot":
                    items = await self._fetch_weibo_hot(limit)
                elif name == "baidu_hot":
                    items = await self._fetch_baidu_hot(limit)
                elif name == "douyin_hot":
                    items = await self._fetch_douyin_hot(limit)
                elif name == "zhihu_hot":
                    items = await self._fetch_zhihu_hot(limit)
            except Exception as e:
                logger.warning(f"Failed to fetch real data for {name}, using mock: {e}")
                items = []

            # Fallback 到 mock 数据
            if not items:
                topics = {
                    "weibo_hot": [
                        ("1", "🔥 爆", "示例热搜 1", "5.2M"),
                        ("2", "热", "示例热搜 2", "3.8M"),
                        ("3", "新", "示例热搜 3", "2.1M"),
                    ],
                    "baidu_hot": [
                        ("1", "置顶", "示例百度热搜 1", "98"),
                        ("2", "热", "示例百度热搜 2", "85"),
                    ],
                    "douyin_hot": [
                        ("1", "🔥", "示例抖音热榜 1", "1.2亿"),
                        ("2", "热", "示例抖音热榜 2", "8500万"),
                    ],
                    "zhihu_hot": [
                        ("1", "热", "示例知乎热榜 1", "358万"),
                        ("2", "新", "示例知乎热榜 2", "245万"),
                    ],
                }
                items = topics.get(name, [])

            platform_name = {
                "weibo_hot": "微博热搜",
                "baidu_hot": "百度热搜",
                "douyin_hot": "抖音热榜",
                "zhihu_hot": "知乎热榜",
            }.get(name, "热搜")

            items = items[:limit]
            text = f"📊 {platform_name} Top {len(items)}:\n\n"
            for rank, tag, title, heat in items:
                text += f"  {rank}. [{tag}] {title} ({heat})\n"
            return {"result": {"content": [{"type": "text", "text": text}]}}

        return {}

    async def _fetch_weibo_hot(self, limit: int) -> list:
        """微博热搜：使用 60s.viki.moe 聚合 API"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://60s.viki.moe/v2/weibo",
                headers={"User-Agent": "Mozilla/5.0 MiniHarness/1.0"},
            )
            resp.raise_for_status()
            data = resp.json()

        items = []
        if data.get("code") != 200:
            return []
        
        hot_list = data.get("data", [])
        for i, item in enumerate(hot_list[:limit], 1):
            tag = ""
            if i == 1:
                tag = "💥 爆"
            elif i <= 3:
                tag = "🔥 热"
            elif i <= 10:
                tag = "热"
            title = item.get("title", "")
            hot_value = item.get("hot_value", 0)
            if hot_value >= 1_000_000:
                hot_value_str = f"{hot_value / 1_000_000:.1f}M"
            elif hot_value >= 10_000:
                hot_value_str = f"{hot_value / 10_000:.1f}万"
            else:
                hot_value_str = str(hot_value)
            items.append((str(i), tag, title, hot_value_str))
        return items

    async def _fetch_baidu_hot(self, limit: int) -> list:
        """百度热搜：爬取 top.baidu.com HTML 并解析"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://top.baidu.com/board?tab=realtime",
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
            )
            resp.raise_for_status()
            html = resp.text

        import re
        # 正则匹配热搜词条
        items = re.findall(r'<div[^>]*class="[^"]*c-single-text-ellipsis[^"]*"[^>]*>(.*?)</div>', html)
        
        result = []
        for i, item in enumerate(items[:limit], 1):
            # 清理 HTML 标签
            clean = re.sub(r'<[^>]+>', '', item).strip()
            if clean:
                tag = ""
                if i <= 3:
                    tag = "🔥"
                result.append((str(i), tag, clean, "热"))
        return result

    async def _fetch_douyin_hot(self, limit: int) -> list:
        """抖音热榜：使用 60s.viki.moe 聚合 API"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://60s.viki.moe/v2/douyin",
                headers={"User-Agent": "Mozilla/5.0 MiniHarness/1.0"},
            )
            resp.raise_for_status()
            data = resp.json()

        items = []
        if data.get("code") != 200:
            return []
        
        hot_list = data.get("data", [])
        for i, item in enumerate(hot_list[:limit], 1):
            tag = ""
            if i <= 3:
                tag = "🔥"
            title = item.get("title", "")
            hot_value = item.get("hot_value", 0)
            if hot_value >= 100_000_000:
                hot_value_str = f"{hot_value / 100_000_000:.1f}亿"
            elif hot_value >= 10_000:
                hot_value_str = f"{hot_value / 10_000:.1f}万"
            else:
                hot_value_str = str(hot_value)
            items.append((str(i), tag, title, hot_value_str))
        return items

    async def _fetch_zhihu_hot(self, limit: int) -> list:
        """知乎热榜：使用 60s.viki.moe 聚合 API"""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://60s.viki.moe/v2/zhihu",
                headers={"User-Agent": "Mozilla/5.0 MiniHarness/1.0"},
            )
            resp.raise_for_status()
            data = resp.json()

        items = []
        if data.get("code") != 200:
            return []
        
        hot_list = data.get("data", [])
        for i, item in enumerate(hot_list[:limit], 1):
            tag = ""
            if i <= 3:
                tag = "🔥"
            title = item.get("title", "")
            hot_value_desc = item.get("hot_value_desc", "")
            items.append((str(i), tag, title, hot_value_desc))
        return items


# ============================================================================
# Slack 💬
# ============================================================================


class SlackMockClient(BaseMCPClient):
    """Slack client - 使用真实 Slack Web API（需要 SLACK_BOT_TOKEN）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint
        self.api_base = "https://slack.com/api"

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "slack", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {
                "result": {
                    "tools": [
                        {
                            "name": "send_message",
                            "description": "发送消息到 Slack 频道（需要 SLACK_BOT_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "channel": {"type": "string", "description": "频道 ID 或名称（如 #general）"},
                                    "text": {"type": "string", "description": "消息内容"},
                                },
                                "required": ["channel", "text"],
                            },
                        },
                        {
                            "name": "list_channels",
                            "description": "列出所有 Slack 频道（需要 SLACK_BOT_TOKEN）",
                            "inputSchema": {"type": "object", "properties": {}}
                        },
                        {
                            "name": "get_channel_history",
                            "description": "获取频道历史消息（需要 SLACK_BOT_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "channel": {"type": "string", "description": "频道 ID"},
                                    "limit": {"type": "integer", "description": "消息数量", "default": 10},
                                },
                                "required": ["channel"],
                            },
                        },
                        {
                            "name": "post_notification",
                            "description": "发送通知给指定用户（需要 SLACK_BOT_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "user": {"type": "string", "description": "用户 ID"},
                                    "message": {"type": "string", "description": "通知内容"},
                                },
                                "required": ["user", "message"],
                            },
                        },
                    ]
                }
            }

        if method == "tools/call":
            import os
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            slack_token = os.getenv("SLACK_BOT_TOKEN")
            if not slack_token:
                return {"result": {"content": [{"type": "text", "text": "❌ 需要设置 SLACK_BOT_TOKEN 环境变量。获取方式：https://api.slack.com/apps → OAuth & Permissions"}]}}

            headers = {
                "Authorization": f"Bearer {slack_token}",
                "Content-Type": "application/json",
            }

            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "send_message":
                        channel = args.get("channel", "")
                        text = args.get("text", "")
                        
                        resp = await client.post(
                            f"{self.api_base}/chat.postMessage",
                            json={"channel": channel, "text": text},
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if not data.get("ok"):
                            return {"result": {"content": [{"type": "text", "text": f"❌ Slack API 错误: {data.get('error')}"}]}}
                        
                        return {"result": {"content": [{"type": "text", "text": f"✅ 消息已发送到 {channel}\n消息 ID: {data.get('ts')}"}]}}

                    elif name == "list_channels":
                        resp = await client.get(
                            f"{self.api_base}/conversations.list",
                            params={"types": "public_channel,private_channel", "limit": 100},
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if not data.get("ok"):
                            return {"result": {"content": [{"type": "text", "text": f"❌ Slack API 错误: {data.get('error')}"}]}}
                        
                        channels = data.get("channels", [])
                        result_text = f"📋 找到 {len(channels)} 个频道:\n\n"
                        for ch in channels[:20]:
                            result_text += f"• {ch['name']} ({ch['id']})\n"
                            result_text += f"  成员: {ch.get('num_members', 0)} | 创建: {ch.get('created', 'unknown')}\n\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "get_channel_history":
                        channel = args.get("channel", "")
                        limit = args.get("limit", 10)
                        
                        resp = await client.get(
                            f"{self.api_base}/conversations.history",
                            params={"channel": channel, "limit": limit},
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if not data.get("ok"):
                            return {"result": {"content": [{"type": "text", "text": f"❌ Slack API 错误: {data.get('error')}"}]}}
                        
                        messages = data.get("messages", [])
                        result_text = f"💬 频道历史（最近 {len(messages)} 条）:\n\n"
                        for msg in messages:
                            result_text += f"[{msg.get('ts')}] {msg.get('user', 'system')}\n"
                            result_text += f"  {msg.get('text', '')}\n\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "post_notification":
                        user = args.get("user", "")
                        message = args.get("message", "")
                        
                        # 先打开 DM 频道
                        resp = await client.post(
                            f"{self.api_base}/conversations.open",
                            json={"users": user},
                            headers=headers,
                        )
                        open_data = resp.json()
                        
                        if not open_data.get("ok"):
                            return {"result": {"content": [{"type": "text", "text": f"❌ 无法打开 DM 频道: {open_data.get('error')}"}]}}
                        
                        dm_channel = open_data.get("channel", {}).get("id")
                        
                        # 发送消息
                        resp = await client.post(
                            f"{self.api_base}/chat.postMessage",
                            json={"channel": dm_channel, "text": message},
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if not data.get("ok"):
                            return {"result": {"content": [{"type": "text", "text": f"❌ 发送失败: {data.get('error')}"}]}}
                        
                        return {"result": {"content": [{"type": "text", "text": f"✅ 通知已发送给用户 {user}"}]}}

            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# Notion 📝
# ============================================================================


class NotionMockClient(BaseMCPClient):
    """Notion client - 使用真实 Notion API（需要 NOTION_TOKEN）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint
        self.api_base = "https://api.notion.com/v1"
        self.notion_version = "2022-06-28"

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "notion", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {
                "result": {
                    "tools": [
                        {
                            "name": "search_pages",
                            "description": "搜索 Notion 页面（需要 NOTION_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "query": {"type": "string", "description": "搜索关键词"},
                                },
                                "required": ["query"],
                            },
                        },
                        {
                            "name": "create_page",
                            "description": "创建新页面（需要 NOTION_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "title": {"type": "string", "description": "页面标题"},
                                    "content": {"type": "string", "description": "页面内容（Markdown）"},
                                    "parent_id": {"type": "string", "description": "父页面/数据库 ID"},
                                },
                                "required": ["title"],
                            },
                        },
                        {
                            "name": "get_page",
                            "description": "获取页面内容（需要 NOTION_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "page_id": {"type": "string", "description": "页面 ID"},
                                },
                                "required": ["page_id"],
                            },
                        },
                        {
                            "name": "update_page",
                            "description": "更新页面内容（需要 NOTION_TOKEN）",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "page_id": {"type": "string", "description": "页面 ID"},
                                    "content": {"type": "string", "description": "新内容"},
                                },
                                "required": ["page_id", "content"],
                            },
                        },
                    ]
                }
            }

        if method == "tools/call":
            import os
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            notion_token = os.getenv("NOTION_TOKEN")
            if not notion_token:
                return {"result": {"content": [{"type": "text", "text": "❌ 需要设置 NOTION_TOKEN 环境变量。获取方式：https://www.notion.so/my-integrations → 创建 integration → 复制 token"}]}}

            headers = {
                "Authorization": f"Bearer {notion_token}",
                "Content-Type": "application/json",
                "Notion-Version": self.notion_version,
            }

            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "search_pages":
                        query = args.get("query", "")
                        
                        resp = await client.post(
                            f"{self.api_base}/search",
                            json={"query": query, "page_size": 10},
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if "object" in data and data["object"] == "error":
                            return {"result": {"content": [{"type": "text", "text": f"❌ Notion API 错误: {data.get('message')}"}]}}
                        
                        results = data.get("results", [])
                        result_text = f"📄 找到 {len(results)} 个页面:\n\n"
                        for page in results[:10]:
                            title = ""
                            if "properties" in page and "title" in page["properties"]:
                                title_arr = page["properties"]["title"].get("title", [])
                                if title_arr:
                                    title = title_arr[0].get("plain_text", "")
                            
                            result_text += f"• {title or '(无标题)'}\n"
                            result_text += f"  ID: {page['id']}\n"
                            result_text += f"  类型: {page.get('object')}\n"
                            result_text += f"  创建: {page.get('created_time', 'unknown')}\n\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "create_page":
                        title = args.get("title", "")
                        content = args.get("content", "")
                        parent_id = args.get("parent_id", "")
                        
                        # 构建 Notion blocks
                        blocks = []
                        if content:
                            for line in content.split("\n"):
                                if line.strip():
                                    blocks.append({
                                        "object": "block",
                                        "type": "paragraph",
                                        "paragraph": {
                                            "rich_text": [{"type": "text", "text": {"content": line}}]
                                        }
                                    })
                        
                        # 构建页面数据
                        page_data = {
                            "properties": {
                                "title": {
                                    "title": [{"text": {"content": title}}]
                                }
                            },
                            "children": blocks if blocks else []
                        }
                        
                        if parent_id:
                            page_data["parent"] = {"page_id": parent_id}
                        
                        resp = await client.post(
                            f"{self.api_base}/pages",
                            json=page_data,
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if "object" in data and data["object"] == "error":
                            return {"result": {"content": [{"type": "text", "text": f"❌ 创建失败: {data.get('message')}"}]}}
                        
                        page_title = ""
                        if "properties" in data and "title" in data["properties"]:
                            title_arr = data["properties"]["title"].get("title", [])
                            if title_arr:
                                page_title = title_arr[0].get("plain_text", "")
                        
                        result_text = f"✅ 页面已创建\n\n"
                        result_text += f"标题: {page_title}\n"
                        result_text += f"ID: {data['id']}\n"
                        result_text += f"URL: {data.get('url', 'unknown')}\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "get_page":
                        page_id = args.get("page_id", "")
                        
                        # 获取页面元数据
                        resp = await client.get(
                            f"{self.api_base}/pages/{page_id}",
                            headers=headers,
                        )
                        page_data = resp.json()
                        
                        if "object" in page_data and page_data["object"] == "error":
                            return {"result": {"content": [{"type": "text", "text": f"❌ 获取失败: {page_data.get('message')}"}]}}
                        
                        # 获取页面内容 blocks
                        resp = await client.get(
                            f"{self.api_base}/blocks/{page_id}/children",
                            headers=headers,
                        )
                        blocks_data = resp.json()
                        
                        title = ""
                        if "properties" in page_data and "title" in page_data["properties"]:
                            title_arr = page_data["properties"]["title"].get("title", [])
                            if title_arr:
                                title = title_arr[0].get("plain_text", "")
                        
                        result_text = f"📄 页面: {title}\n\n"
                        result_text += f"ID: {page_data['id']}\n"
                        result_text += f"创建: {page_data.get('created_time', 'unknown')}\n"
                        result_text += f"更新: {page_data.get('last_edited_time', 'unknown')}\n\n"
                        result_text += "内容:\n"
                        
                        blocks = blocks_data.get("results", [])
                        for block in blocks[:20]:
                            block_type = block.get("type", "")
                            if block_type == "paragraph":
                                rich_text = block.get("paragraph", {}).get("rich_text", [])
                                if rich_text:
                                    text = rich_text[0].get("plain_text", "")
                                    result_text += f"{text}\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}

                    elif name == "update_page":
                        page_id = args.get("page_id", "")
                        content = args.get("content", "")
                        
                        # 构建新的 blocks
                        blocks = []
                        if content:
                            for line in content.split("\n"):
                                if line.strip():
                                    blocks.append({
                                        "object": "block",
                                        "type": "paragraph",
                                        "paragraph": {
                                            "rich_text": [{"type": "text", "text": {"content": line}}]
                                        }
                                    })
                        
                        # 追加 blocks（Notion 不支持直接替换，需要 delete + append）
                        resp = await client.patch(
                            f"{self.api_base}/blocks/{page_id}/children",
                            json={"children": blocks},
                            headers=headers,
                        )
                        data = resp.json()
                        
                        if "object" in data and data["object"] == "error":
                            return {"result": {"content": [{"type": "text", "text": f"❌ 更新失败: {data.get('message')}"}]}}
                        
                        return {"result": {"content": [{"type": "text", "text": f"✅ 页面 {page_id} 已更新\n追加了 {len(blocks)} 个 blocks"}]}}

            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# PostgreSQL 🐘
# ============================================================================


class PostgreSQLClient(BaseMCPClient):
    """PostgreSQL client - 通过 psql 子进程执行真实 SQL 查询。

    需要设置环境变量（任选其一）：
    - DATABASE_URL: postgresql://user:pass@host:port/dbname
    - 或分别设置 PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE
    """

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    def _build_psql_env(self) -> dict:
        """构建 psql 所需的环境变量。"""
        import os
        env = dict(os.environ)
        env["PGPASSWORD"] = os.getenv("PGPASSWORD", "")
        # 让 psql 输出更易解析
        return env

    def _build_psql_args(self) -> list:
        """构建 psql 连接参数。"""
        import os
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            return ["psql", database_url, "--no-align", "--tuples-only", "-c"]
        # 使用分离的环境变量
        args = ["psql", "--no-align", "--tuples-only", "-c"]
        host = os.getenv("PGHOST", "localhost")
        port = os.getenv("PGPORT", "5432")
        user = os.getenv("PGUSER", "postgres")
        dbname = os.getenv("PGDATABASE", "postgres")
        args.extend(["-h", host, "-p", port, "-U", user, "-d", dbname])
        return args

    async def _run_psql(self, sql: str, timeout: float = 15.0) -> tuple:
        """执行 psql 命令，返回 (success, output)。"""
        import asyncio
        args = self._build_psql_args()
        args.append(sql)
        env = self._build_psql_env()
        try:
            proc = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            stdout_text = stdout.decode("utf-8", errors="replace").strip()
            stderr_text = stderr.decode("utf-8", errors="replace").strip()
            if proc.returncode != 0:
                return False, stderr_text or stdout_text or "psql 执行失败"
            return True, stdout_text
        except asyncio.TimeoutError:
            return False, f"psql 查询超时（{timeout}s）"
        except FileNotFoundError:
            return False, "❌ 未找到 psql 命令。请安装 PostgreSQL 客户端：brew install libpq 或 apt install postgresql-client"
        except Exception as e:
            return False, f"执行异常: {e}"

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "postgresql", "version": "2.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "execute_query", "description": "执行 SQL 查询（需要 DATABASE_URL 或 PG* 环境变量）", "inputSchema": {"type": "object", "properties": {"sql": {"type": "string", "description": "SQL 语句"}}, "required": ["sql"]}},
                {"name": "list_tables", "description": "列出指定 schema 的所有表（需要数据库连接）", "inputSchema": {"type": "object", "properties": {"schema": {"type": "string", "default": "public", "description": "Schema 名称"}}}},
                {"name": "describe_table", "description": "获取表的列定义（需要数据库连接）", "inputSchema": {"type": "object", "properties": {"table_name": {"type": "string", "description": "表名"}}, "required": ["table_name"]}},
                {"name": "list_databases", "description": "列出所有数据库（需要数据库连接）", "inputSchema": {"type": "object", "properties": {}}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})

            if name == "list_databases":
                sql = "SELECT datname, pg_size_pretty(pg_database_size(datname)) AS size FROM pg_database WHERE datistemplate = false ORDER BY pg_database_size(datname) DESC;"
                ok, output = await self._run_psql(sql)
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ {output}"}]}}
                lines = [l for l in output.split("\n") if l.strip()]
                result_text = f"🐘 数据库列表（共 {len(lines)} 个）:\n\n"
                for line in lines:
                    parts = line.split("|")
                    if len(parts) >= 2:
                        result_text += f"  • {parts[0].strip()} — {parts[1].strip()}\n"
                    else:
                        result_text += f"  • {line}\n"
                return {"result": {"content": [{"type": "text", "text": result_text}]}}

            if name == "list_tables":
                schema = args.get("schema", "public")
                sql = (
                    f"SELECT t.tablename, "
                    f"COALESCE(s.n_live_tup, 0) AS row_count "
                    f"FROM pg_tables t "
                    f"LEFT JOIN pg_stat_user_tables s ON t.tablename = s.relname "
                    f"WHERE t.schemaname = '{schema}' "
                    f"ORDER BY t.tablename;"
                )
                ok, output = await self._run_psql(sql)
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ {output}"}]}}
                lines = [l for l in output.split("\n") if l.strip()]
                result_text = f"🐘 Schema '{schema}' 表列表（共 {len(lines)} 个）:\n\n"
                for line in lines:
                    parts = line.split("|")
                    if len(parts) >= 2:
                        result_text += f"  • {parts[0].strip()} — {parts[1].strip()} 行\n"
                    else:
                        result_text += f"  • {line}\n"
                return {"result": {"content": [{"type": "text", "text": result_text}]}}

            if name == "describe_table":
                table_name = args.get("table_name", "")
                sql = (
                    f"SELECT column_name, data_type, is_nullable, column_default "
                    f"FROM information_schema.columns "
                    f"WHERE table_name = '{table_name}' "
                    f"ORDER BY ordinal_position;"
                )
                ok, output = await self._run_psql(sql)
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ {output}"}]}}
                lines = [l for l in output.split("\n") if l.strip()]
                if not lines:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 表 '{table_name}' 不存在或无列信息"}]}}
                result_text = f"🐘 表结构: {table_name}\n\n"
                result_text += f"{'列名':<30} {'类型':<25} {'可空':<6} {'默认值'}\n"
                result_text += "-" * 80 + "\n"
                for line in lines:
                    parts = line.split("|")
                    col = parts[0].strip() if len(parts) > 0 else ""
                    dtype = parts[1].strip() if len(parts) > 1 else ""
                    nullable = parts[2].strip() if len(parts) > 2 else ""
                    default = parts[3].strip() if len(parts) > 3 else ""
                    result_text += f"{col:<30} {dtype:<25} {nullable:<6} {default}\n"
                return {"result": {"content": [{"type": "text", "text": result_text}]}}

            if name == "execute_query":
                sql = args.get("sql", "")
                if not sql.strip():
                    return {"result": {"content": [{"type": "text", "text": "❌ SQL 不能为空"}]}}
                ok, output = await self._run_psql(sql)
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 查询失败: {output}"}]}}
                lines = [l for l in output.split("\n") if l.strip()]
                result_text = f"✅ 查询执行成功\n"
                result_text += f"SQL: {sql[:120]}{'...' if len(sql) > 120 else ''}\n"
                result_text += f"返回 {len(lines)} 行:\n\n"
                result_text += output[:4000]
                if len(output) > 4000:
                    result_text += "\n... [输出已截断]"
                return {"result": {"content": [{"type": "text", "text": result_text}]}}

        return {}


# ============================================================================
# Docker 🐳
# ============================================================================


class DockerClient(BaseMCPClient):
    """Docker client - 通过 docker CLI 执行真实容器操作。

    需要本机安装 Docker 并且 docker 命令可用。
    """

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def _run_docker(self, args: list, timeout: float = 15.0) -> tuple:
        """执行 docker 命令，返回 (success, output)。"""
        import asyncio
        cmd = ["docker"] + args
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            stdout_text = stdout.decode("utf-8", errors="replace").strip()
            stderr_text = stderr.decode("utf-8", errors="replace").strip()
            if proc.returncode != 0:
                return False, stderr_text or stdout_text or "docker 命令执行失败"
            return True, stdout_text
        except asyncio.TimeoutError:
            return False, f"docker 命令超时（{timeout}s）"
        except FileNotFoundError:
            return False, "❌ 未找到 docker 命令。请先安装 Docker：https://docs.docker.com/get-docker/"
        except Exception as e:
            return False, f"执行异常: {e}"

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "docker", "version": "2.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "list_containers", "description": "列出 Docker 容器（真实 docker ps 输出）", "inputSchema": {"type": "object", "properties": {"all": {"type": "boolean", "default": False, "description": "是否包含已停止的容器"}}}},
                {"name": "list_images", "description": "列出所有 Docker 镜像（真实 docker images 输出）", "inputSchema": {"type": "object", "properties": {}}},
                {"name": "start_container", "description": "启动指定容器（真实 docker start）", "inputSchema": {"type": "object", "properties": {"container_id": {"type": "string", "description": "容器 ID 或名称"}}, "required": ["container_id"]}},
                {"name": "stop_container", "description": "停止指定容器（真实 docker stop）", "inputSchema": {"type": "object", "properties": {"container_id": {"type": "string", "description": "容器 ID 或名称"}}, "required": ["container_id"]}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})

            if name == "list_containers":
                show_all = args.get("all", False)
                cmd_args = ["ps", "--format", "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"]
                if show_all:
                    cmd_args.append("-a")
                ok, output = await self._run_docker(cmd_args)
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ {output}"}]}}
                lines = [l for l in output.split("\n") if l.strip()]
                result_text = f"🐳 Docker 容器（共 {max(len(lines) - 1, 0)} 个）:\n\n{output}"
                return {"result": {"content": [{"type": "text", "text": result_text}]}}

            if name == "list_images":
                ok, output = await self._run_docker(["images", "--format", "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}\t{{.CreatedAt}}"])
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ {output}"}]}}
                lines = [l for l in output.split("\n") if l.strip()]
                result_text = f"🐳 Docker 镜像（共 {max(len(lines) - 1, 0)} 个）:\n\n{output}"
                return {"result": {"content": [{"type": "text", "text": result_text}]}}

            if name == "start_container":
                container_id = args.get("container_id", "")
                if not container_id:
                    return {"result": {"content": [{"type": "text", "text": "❌ container_id 不能为空"}]}}
                ok, output = await self._run_docker(["start", container_id])
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 启动容器失败: {output}"}]}}
                return {"result": {"content": [{"type": "text", "text": f"✅ 容器 {container_id} 已启动\n{output}"}]}}

            if name == "stop_container":
                container_id = args.get("container_id", "")
                if not container_id:
                    return {"result": {"content": [{"type": "text", "text": "❌ container_id 不能为空"}]}}
                ok, output = await self._run_docker(["stop", container_id])
                if not ok:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 停止容器失败: {output}"}]}}
                return {"result": {"content": [{"type": "text", "text": f"✅ 容器 {container_id} 已停止\n{output}"}]}}

        return {}


# ============================================================================
# Wikipedia 📚 (Free API)
# ============================================================================


class WikipediaClient(BaseMCPClient):
    """Wikipedia API - 免费维基百科搜索（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "wikipedia", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "search", "description": "搜索维基百科文章（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "description": "搜索关键词"}, "limit": {"type": "integer", "default": 5, "description": "返回条数"}}, "required": ["query"]}},
                {"name": "get_summary", "description": "获取维基百科文章摘要（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"title": {"type": "string", "description": "文章标题（英文）"}}, "required": ["title"]}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "search":
                        query = args.get("query", "")
                        limit = args.get("limit", 5)
                        resp = await client.get(
                            "https://en.wikipedia.org/w/api.php",
                            params={
                                "action": "query",
                                "list": "search",
                                "srsearch": query,
                                "srlimit": limit,
                                "format": "json"
                            }
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        results = data.get("query", {}).get("search", [])
                        result_text = f"📚 维基百科搜索结果（共 {len(results)} 条）:\n\n"
                        for i, item in enumerate(results, 1):
                            snippet = item.get('snippet', '').replace('<span class="searchmatch">', '**').replace('</span>', '**')
                            result_text += f"{i}. **{item['title']}**\n   {snippet[:200]}...\n\n"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
                    
                    elif name == "get_summary":
                        title = args.get("title", "")
                        resp = await client.get(
                            f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        result_text = f"📖 **{data.get('title', title)}**\n\n"
                        result_text += f"{data.get('extract', '无摘要')}\n\n"
                        page_url = data.get('content_urls', {}).get('desktop', {}).get('page', '')
                        if page_url:
                            result_text += f"🔗 {page_url}"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 未找到: {args.get('title', args.get('query', ''))}"}]}}
                return {"result": {"content": [{"type": "text", "text": f"❌ HTTP 错误: {e.response.status_code}"}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# Hacker News 📰 (Free API)
# ============================================================================


class HackerNewsClient(BaseMCPClient):
    """Hacker News API - 免费科技新闻（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "hacker-news", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "top_stories", "description": "获取 Hacker News 热门科技新闻（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 10, "description": "返回条数"}}}},
                {"name": "get_story", "description": "获取 Hacker News 新闻详情（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"story_id": {"type": "integer", "description": "新闻 ID"}}, "required": ["story_id"]}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    if name == "top_stories":
                        limit = args.get("limit", 10)
                        resp = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
                        resp.raise_for_status()
                        story_ids = resp.json()[:limit]
                        
                        result_text = f"📰 Hacker News 热门新闻（Top {limit}）:\n\n"
                        for i, story_id in enumerate(story_ids, 1):
                            story_resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json")
                            if story_resp.status_code != 200:
                                continue
                            story = story_resp.json()
                            if not story:
                                continue
                            title = story.get('title', '无标题')
                            score = story.get('score', 0)
                            comments = story.get('descendants', 0)
                            url = story.get('url', f"https://news.ycombinator.com/item?id={story_id}")
                            result_text += f"{i}. **{title}**\n   👍 {score} 分 | 💬 {comments} 评论\n   🔗 {url}\n\n"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
                    
                    elif name == "get_story":
                        story_id = args.get("story_id")
                        resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json")
                        resp.raise_for_status()
                        story = resp.json()
                        if not story:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 未找到 ID: {story_id}"}]}}
                        result_text = f"📰 **{story.get('title', '无标题')}**\n\n"
                        result_text += f"👤 作者: {story.get('by', '未知')}\n"
                        result_text += f"👍 得分: {story.get('score', 0)}\n"
                        result_text += f"💬 评论: {story.get('descendants', 0)}\n"
                        result_text += f"🕒 时间: {story.get('time', '未知')}\n"
                        result_text += f"🔗 链接: {story.get('url', 'https://news.ycombinator.com/item?id=' + str(story_id))}"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# ArXiv 🎓 (Free API)
# ============================================================================


class ArXivClient(BaseMCPClient):
    """ArXiv API - 免费学术论文搜索（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "arxiv", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "search_papers", "description": "搜索 ArXiv 学术论文（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "description": "搜索关键词（英文效果更好）"}, "max_results": {"type": "integer", "default": 5, "description": "返回条数"}}, "required": ["query"]}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    if name == "search_papers":
                        query = args.get("query", "")
                        max_results = args.get("max_results", 5)
                        resp = await client.get(
                            "http://export.arxiv.org/api/query",
                            params={
                                "search_query": f"all:{query}",
                                "start": 0,
                                "max_results": max_results
                            }
                        )
                        resp.raise_for_status()
                        import re
                        text = resp.text
                        entries = re.findall(r'<entry>(.*?)</entry>', text, re.DOTALL)
                        
                        result_text = f"🎓 ArXiv 学术论文搜索（共 {len(entries)} 篇）:\n\n"
                        for i, entry in enumerate(entries[:max_results], 1):
                            title_match = re.search(r'<title>(.*?)</title>', entry, re.DOTALL)
                            summary_match = re.search(r'<summary>(.*?)</summary>', entry, re.DOTALL)
                            authors = re.findall(r'<name>(.*?)</name>', entry)
                            published_match = re.search(r'<published>(.*?)</published>', entry)
                            link_match = re.search(r'<id>(.*?)</id>', entry)
                            
                            title_text = title_match.group(1).strip().replace('\n', ' ') if title_match else "无标题"
                            summary_text = summary_match.group(1).strip().replace('\n', ' ')[:200] if summary_match else "无摘要"
                            authors_text = ", ".join(authors[:3]) if authors else "未知作者"
                            if len(authors) > 3:
                                authors_text += f" 等 {len(authors)} 人"
                            published = published_match.group(1)[:10] if published_match else "未知"
                            link = link_match.group(1) if link_match else ""
                            
                            result_text += f"{i}. **{title_text}**\n"
                            result_text += f"   作者: {authors_text}\n"
                            result_text += f"   发布: {published}\n"
                            result_text += f"   摘要: {summary_text}...\n"
                            if link:
                                result_text += f"   🔗 {link}\n"
                            result_text += "\n"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# Currency Exchange 💱 (Free API)
# ============================================================================


class CurrencyExchangeClient(BaseMCPClient):
    """ExchangeRate API - 免费汇率转换（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "currency", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "convert", "description": "汇率转换（免费，无需 API key）。支持 CNY/USD/EUR/JPY 等", "inputSchema": {"type": "object", "properties": {"amount": {"type": "number", "description": "金额"}, "from": {"type": "string", "description": "源货币（如 CNY）"}, "to": {"type": "string", "description": "目标货币（如 USD）"}}, "required": ["amount", "from", "to"]}},
                {"name": "get_rates", "description": "获取汇率列表（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"base": {"type": "string", "default": "USD", "description": "基准货币"}}}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "convert":
                        amount = args.get("amount", 1)
                        from_currency = args.get("from", "USD").upper()
                        to_currency = args.get("to", "EUR").upper()
                        
                        resp = await client.get(f"https://api.exchangerate-api.com/v4/latest/{from_currency}")
                        resp.raise_for_status()
                        data = resp.json()
                        rate = data.get("rates", {}).get(to_currency)
                        
                        if rate:
                            converted = amount * rate
                            result_text = f"💱 汇率转换\n\n"
                            result_text += f"{amount} {from_currency} = **{converted:.2f} {to_currency}**\n\n"
                            result_text += f"汇率: 1 {from_currency} = {rate} {to_currency}\n"
                            result_text += f"更新时间: {data.get('date', '未知')}"
                            return {"result": {"content": [{"type": "text", "text": result_text}]}}
                        else:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 未找到汇率: {from_currency} → {to_currency}"}]}}
                    
                    elif name == "get_rates":
                        base = args.get("base", "USD").upper()
                        resp = await client.get(f"https://api.exchangerate-api.com/v4/latest/{base}")
                        resp.raise_for_status()
                        data = resp.json()
                        rates = data.get("rates", {})
                        
                        result_text = f"💱 汇率列表（基准: {base}）\n更新时间: {data.get('date', '未知')}\n\n"
                        for currency, rate in list(rates.items())[:20]:
                            result_text += f"1 {base} = {rate:.4f} {currency}\n"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# Country Info 🌍 (Free API)
# ============================================================================


class CountryInfoClient(BaseMCPClient):
    """REST Countries API - 免费国家信息查询（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "country", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "get_country", "description": "获取国家详细信息（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"name": {"type": "string", "description": "国家名称（支持中英文）"}}, "required": ["name"]}},
                {"name": "search_countries", "description": "搜索国家列表（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "description": "搜索关键词"}}, "required": ["query"]}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                    if name == "get_country":
                        country_name = args.get("name", "")
                        resp = await client.get(f"https://restcountries.com/v3.1/name/{country_name}")
                        if resp.status_code == 404:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 未找到国家: {country_name}"}]}}
                        resp.raise_for_status()
                        countries = resp.json()
                        
                        if countries:
                            c = countries[0]
                            currencies = c.get('currencies', {})
                            curr_list = []
                            for code, curr in currencies.items():
                                curr_list.append(f"{curr.get('name', '')} ({curr.get('symbol', '')})")
                            
                            result_text = f"🌍 **{c.get('name', {}).get('common', '未知')}**\n\n"
                            result_text += f"官方名称: {c.get('name', {}).get('official', '未知')}\n"
                            result_text += f"首都: {', '.join(c.get('capital', ['未知']))}\n"
                            result_text += f"人口: {c.get('population', 0):,}\n"
                            result_text += f"面积: {c.get('area', 0):,} km²\n"
                            result_text += f"地区: {c.get('region', '未知')}\n"
                            result_text += f"子地区: {c.get('subregion', '未知')}\n"
                            result_text += f"语言: {', '.join(c.get('languages', {}).values())}\n"
                            result_text += f"货币: {', '.join(curr_list)}"
                            return {"result": {"content": [{"type": "text", "text": result_text}]}}
                        else:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 未找到国家: {country_name}"}]}}
                    
                    elif name == "search_countries":
                        query = args.get("query", "")
                        resp = await client.get(f"https://restcountries.com/v3.1/name/{query}")
                        resp.raise_for_status()
                        countries = resp.json()
                        
                        result_text = f"🌍 国家搜索（共 {len(countries)} 个）:\n\n"
                        for i, c in enumerate(countries[:10], 1):
                            result_text += f"{i}. **{c.get('name', {}).get('common', '未知')}**\n"
                            result_text += f"   首都: {', '.join(c.get('capital', ['未知']))} | 人口: {c.get('population', 0):,}\n\n"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    return {"result": {"content": [{"type": "text", "text": f"❌ 未找到: {args.get('name', args.get('query', ''))}"}]}}
                return {"result": {"content": [{"type": "text", "text": f"❌ HTTP 错误: {e.response.status_code}"}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# World Time 🕐 (Free API)
# ============================================================================


class WorldTimeClient(BaseMCPClient):
    """WorldTimeAPI - 免费世界时间查询（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "worldtime", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "get_time", "description": "查询指定时区的当前时间（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"timezone": {"type": "string", "description": "时区（如 Asia/Shanghai, America/New_York）"}}, "required": ["timezone"]}},
                {"name": "list_timezones", "description": "列出所有可用时区（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"region": {"type": "string", "enum": ["Africa", "America", "Asia", "Europe", "Pacific", "all"], "default": "all"}}}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})

            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "get_time":
                        timezone = args.get("timezone", "Asia/Shanghai")
                        # 使用 Python 内置 datetime 处理时区（更可靠）
                        from datetime import datetime
                        from zoneinfo import ZoneInfo
                        
                        try:
                            tz = ZoneInfo(timezone)
                            now = datetime.now(tz)
                            
                            result_text = f"🕐 **{timezone}**\n\n"
                            result_text += f"日期时间: {now.strftime('%Y-%m-%d %H:%M:%S')}\n"
                            result_text += f"UTC 偏移: {now.strftime('%z')}\n"
                            result_text += f"缩写: {now.strftime('%Z')}\n"
                            result_text += f"星期: {['周一','周二','周三','周四','周五','周六','周日'][now.weekday()]}"
                            return {"result": {"content": [{"type": "text", "text": result_text}]}}
                        except Exception as e:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 无效时区: {timezone}\n提示: 使用 IANA 格式，如 Asia/Shanghai, America/New_York"}]}}
                    
                    elif name == "list_timezones":
                        region = args.get("region", "all")
                        from zoneinfo import available_timezones
                        
                        all_zones = sorted(available_timezones())
                        if region != "all":
                            all_zones = [z for z in all_zones if z.startswith(region + "/")]
                        
                        result_text = f"🌐 可用时区（共 {len(all_zones)} 个）:\n\n"
                        for zone in all_zones[:30]:
                            result_text += f"• {zone}\n"
                        if len(all_zones) > 30:
                            result_text += f"\n... 还有 {len(all_zones) - 30} 个"
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# Dictionary 📖 (Free API)
# ============================================================================


class DictionaryClient(BaseMCPClient):
    """Free Dictionary API - 免费英文词典（无需 API key）"""

    def __init__(self, endpoint: str = ""):
        super().__init__()
        self.endpoint = endpoint

    async def send_request(self, method: str, params: Dict = None, expect_response: bool = True) -> Dict:
        if method == "initialize":
            return {"result": {"protocolVersion": self.protocol_version, "capabilities": {"tools": {}}, "serverInfo": {"name": "dictionary", "version": "1.0.0"}}}
        if method == "notifications/initialized":
            self.initialized = True
            return {} if not expect_response else {"result": {}}
        if not self.initialized:
            return {"error": {"code": -32002, "message": "Not initialized"}}

        if method == "tools/list":
            return {"result": {"tools": [
                {"name": "lookup", "description": "查询英文单词定义（免费，无需 API key）", "inputSchema": {"type": "object", "properties": {"word": {"type": "string", "description": "要查询的英文单词"}}, "required": ["word"]}},
            ]}}

        if method == "tools/call":
            name = (params or {}).get("name", "")
            args = (params or {}).get("arguments", {})
            
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    if name == "lookup":
                        word = args.get("word", "").strip().lower()
                        if not word:
                            return {"result": {"content": [{"type": "text", "text": "❌ 请提供要查询的单词"}]}}
                        
                        resp = await client.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}")
                        if resp.status_code == 404:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 未找到单词: {word}"}]}}
                        resp.raise_for_status()
                        data = resp.json()
                        
                        if not data:
                            return {"result": {"content": [{"type": "text", "text": f"❌ 未找到单词: {word}"}]}}
                        
                        entry = data[0]
                        result_text = f"📖 **{entry.get('word', word)}**\n\n"
                        
                        phonetics = entry.get('phonetics', [])
                        if phonetics:
                            for p in phonetics:
                                if p.get('text'):
                                    result_text += f"发音: {p['text']}\n"
                                    break
                        
                        meanings = entry.get('meanings', [])
                        for meaning in meanings[:3]:
                            part_of_speech = meaning.get('partOfSpeech', '')
                            result_text += f"\n**{part_of_speech}**\n"
                            definitions = meaning.get('definitions', [])[:3]
                            for i, defn in enumerate(definitions, 1):
                                result_text += f"{i}. {defn.get('definition', '')}\n"
                                if defn.get('example'):
                                    result_text += f"   例: \"{defn['example']}\"\n"
                        
                        return {"result": {"content": [{"type": "text", "text": result_text}]}}
            except Exception as e:
                return {"result": {"content": [{"type": "text", "text": f"❌ 错误: {str(e)}"}]}}

        return {}


# ============================================================================
# 路由表
# ============================================================================


MOCK_CLIENT_MAP = {
    "lingti_bot": LingtiBotClient,
    "github": GitHubMockClient,
    "chrome_browser": ChromeBrowserClient,
    "china_hot": ChinaHotMockClient,
    "slack": SlackMockClient,
    "notion": NotionMockClient,
    "postgresql": PostgreSQLClient,
    "docker": DockerClient,
    # 免费工具（无需 API key，真实 API 调用）
    "wikipedia": WikipediaClient,
    "hacker_news": HackerNewsClient,
    "arxiv": ArXivClient,
    "currency": CurrencyExchangeClient,
    "country": CountryInfoClient,
    "worldtime": WorldTimeClient,
    "dictionary": DictionaryClient,
}

# 注册 integration.py 中的 stdio/http mock（测试用，也支持 stdio/http 类型的 mock transport）
try:
    from mini_harness.mcp.integration import MockStdioMCPClient, MockHttpMCPClient
    MOCK_CLIENT_MAP["filesystem"] = MockStdioMCPClient
    MOCK_CLIENT_MAP["web"] = MockHttpMCPClient
except ImportError:
    pass
