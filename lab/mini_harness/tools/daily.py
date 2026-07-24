"""
mini_harness/tools/daily.py - Daily utility tools
"""

import ast
import base64
import hashlib
import math
import operator
import os
import random
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo, available_timezones

from mini_harness.core.tool import Tool, ToolResult


# ============ DateTimeTool ============


class DateTimeTool(Tool):
    """日期时间工具：获取当前时间、时区转换、日期计算。"""

    TZ_ALIASES = {
        "beijing": "Asia/Shanghai",
        "shanghai": "Asia/Shanghai",
        "tokyo": "Asia/Tokyo",
        "london": "Europe/London",
        "newyork": "America/New_York",
        "la": "America/Los_Angeles",
        "losangeles": "America/Los_Angeles",
        "paris": "Europe/Paris",
        "sydney": "Australia/Sydney",
        "moscow": "Europe/Moscow",
        "dubai": "Asia/Dubai",
        "singapore": "Asia/Singapore",
        "utc": "UTC",
    }

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        action = params.get("action", "now")

        try:
            if action == "now":
                tz_name = self._resolve_tz(params.get("timezone", "Asia/Shanghai"))
                now = datetime.now(ZoneInfo(tz_name))
                lines = [
                    f"📅 当前时间（{tz_name}）",
                    f"   日期: {now.strftime('%Y-%m-%d %A')}",
                    f"   时间: {now.strftime('%H:%M:%S')}",
                    f"   ISO:  {now.isoformat()}",
                    f"   Unix: {int(now.timestamp())}",
                ]
                return ToolResult(True, "\n".join(lines), time.time() - start)

            elif action == "convert":
                src_tz = self._resolve_tz(params.get("from_timezone", "UTC"))
                dst_tz = self._resolve_tz(params.get("to_timezone", "Asia/Shanghai"))
                dt_str = params.get("datetime", "")
                try:
                    dt = datetime.fromisoformat(dt_str)
                except ValueError:
                    return ToolResult(False, f"无法解析日期: {dt_str}", time.time() - start, "ValueError")
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=ZoneInfo(src_tz))
                converted = dt.astimezone(ZoneInfo(dst_tz))
                return ToolResult(
                    True,
                    f"{dt.isoformat()} → {converted.isoformat()}\n"
                    f"({src_tz} → {dst_tz})",
                    time.time() - start,
                )

            elif action == "diff":
                d1_str = params.get("date1", "")
                d2_str = params.get("date2", "")
                try:
                    d1 = datetime.fromisoformat(d1_str)
                    d2 = datetime.fromisoformat(d2_str)
                except ValueError as e:
                    return ToolResult(False, f"日期解析失败: {e}", time.time() - start, "ValueError")
                delta = d2 - d1
                lines = [
                    f"📅 日期差",
                    f"   {d1_str} → {d2_str}",
                    f"   天数: {delta.days} 天",
                    f"   小时: {delta.total_seconds() / 3600:.1f} 小时",
                    f"   秒数: {int(delta.total_seconds())} 秒",
                ]
                return ToolResult(True, "\n".join(lines), time.time() - start)

            elif action == "add":
                dt_str = params.get("datetime", "")
                days = params.get("days", 0)
                hours = params.get("hours", 0)
                minutes = params.get("minutes", 0)
                try:
                    dt = datetime.fromisoformat(dt_str)
                except ValueError as e:
                    return ToolResult(False, f"日期解析失败: {e}", time.time() - start, "ValueError")
                result = dt + timedelta(days=days, hours=hours, minutes=minutes)
                return ToolResult(True, f"{dt_str} + {days}d {hours}h {minutes}m = {result.isoformat()}", time.time() - start)

            else:
                return ToolResult(False, f"未知操作: {action}，支持: now/convert/diff/add", time.time() - start)

        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    def _resolve_tz(self, name: str) -> str:
        lower = name.lower().replace(" ", "").replace("_", "")
        if lower in self.TZ_ALIASES:
            return self.TZ_ALIASES[lower]
        if name in available_timezones():
            return name
        raise ValueError(f"未知时区: {name}")

    def name(self) -> str:
        return "datetime"

    def description(self) -> str:
        return "Get current time, convert timezones, or calculate date differences. Actions: now, convert, diff, add."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["now", "convert", "diff", "add"], "default": "now"},
                "timezone": {"type": "string", "description": "Timezone name or alias (e.g. beijing, tokyo, UTC)"},
                "from_timezone": {"type": "string"},
                "to_timezone": {"type": "string"},
                "datetime": {"type": "string", "description": "ISO format datetime"},
                "date1": {"type": "string"},
                "date2": {"type": "string"},
                "days": {"type": "integer"},
                "hours": {"type": "integer"},
                "minutes": {"type": "integer"},
            },
        }


# ============ CalculatorTool ============


_SAFE_FUNCS = {
    "abs": abs, "round": round, "min": min, "max": max, "sum": sum,
    "pow": pow, "int": int, "float": float,
    "sqrt": math.sqrt, "log": math.log, "log2": math.log2, "log10": math.log10,
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan, "atan2": math.atan2,
    "ceil": math.ceil, "floor": math.floor,
    "factorial": math.factorial, "gcd": math.gcd,
    "pi": math.pi, "e": math.e, "tau": math.tau, "inf": math.inf,
}

_SAFE_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
    ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
    ast.LShift: operator.lshift, ast.RShift: operator.rshift,
}


class _SafeEval(ast.NodeVisitor):
    """安全的数学表达式求值器（不使用 eval）。"""

    def visit_Expression(self, node):
        return self.visit(node.body)

    def visit_Constant(self, node):
        if isinstance(node.value, (int, float, complex)):
            return node.value
        raise ValueError(f"不支持的常量: {node.value!r}")

    def visit_Name(self, node):
        if node.id in _SAFE_FUNCS:
            val = _SAFE_FUNCS[node.id]
            if isinstance(val, (int, float)):
                return val
        raise ValueError(f"未定义的变量: {node.id}")

    def visit_BinOp(self, node):
        op_type = type(node.op)
        if op_type not in _SAFE_OPS:
            raise ValueError(f"不支持的运算符: {op_type.__name__}")
        return _SAFE_OPS[op_type](self.visit(node.left), self.visit(node.right))

    def visit_UnaryOp(self, node):
        op_type = type(node.op)
        if op_type not in _SAFE_OPS:
            raise ValueError(f"不支持的运算符: {op_type.__name__}")
        return _SAFE_OPS[op_type](self.visit(node.operand))

    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name):
            raise ValueError("不支持的函数调用形式")
        fname = node.func.id
        if fname not in _SAFE_FUNCS:
            raise ValueError(f"未定义的函数: {fname}")
        func = _SAFE_FUNCS[fname]
        if not callable(func):
            raise ValueError(f"{fname} 不是函数")
        args = [self.visit(a) for a in node.args]
        return func(*args)

    def generic_visit(self, node):
        raise ValueError(f"不支持的语法: {type(node).__name__}")


class CalculatorTool(Tool):
    """数学计算器：支持四则运算、三角函数、对数等。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        expr = params.get("expression", "")
        try:
            tree = ast.parse(expr, mode="eval")
            result = _SafeEval().visit(tree)
            return ToolResult(True, f"{expr} = {result}", time.time() - start)
        except Exception as e:
            return ToolResult(False, f"计算错误: {e}", time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "calculator"

    def description(self) -> str:
        return (
            "Evaluate mathematical expressions safely. Supports +,-,*,/,//,%,** and functions: "
            "sqrt, log, sin, cos, tan, abs, round, min, max, factorial, gcd. Constants: pi, e."
        )

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Math expression, e.g. 'sqrt(2)*pi' or '(1+2)**3'"},
            },
            "required": ["expression"],
        }


# ============ UnitConvertTool ============


_LENGTH_TO_M = {
    "mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
    "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344,
    "li": 500.0, "chi": 1 / 3, "cun": 1 / 30,
}
_WEIGHT_TO_G = {
    "mg": 0.001, "g": 1.0, "kg": 1000.0, "t": 1e6,
    "oz": 28.3495, "lb": 453.592, "jin": 500.0, "liang": 50.0,
}
_TEMP_UNITS = {"c", "f", "k"}


class UnitConvertTool(Tool):
    """单位换算工具：长度、重量、温度。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        category = params.get("category", "").lower()
        value = params.get("value")
        from_unit = params.get("from_unit", "").lower()
        to_unit = params.get("to_unit", "").lower()

        if value is None:
            return ToolResult(False, "缺少 value 参数", time.time() - start)

        try:
            value = float(value)
        except (TypeError, ValueError):
            return ToolResult(False, f"value 必须是数字: {value}", time.time() - start)

        try:
            if category == "temperature" or (from_unit in _TEMP_UNITS and to_unit in _TEMP_UNITS):
                result = self._convert_temp(value, from_unit, to_unit)
            elif category == "length" or (from_unit in _LENGTH_TO_M and to_unit in _LENGTH_TO_M):
                meters = value * _LENGTH_TO_M[from_unit]
                result = meters / _LENGTH_TO_M[to_unit]
            elif category == "weight" or (from_unit in _WEIGHT_TO_G and to_unit in _WEIGHT_TO_G):
                grams = value * _WEIGHT_TO_G[from_unit]
                result = grams / _WEIGHT_TO_G[to_unit]
            else:
                supported = (
                    f"length: {list(_LENGTH_TO_M.keys())}\n"
                    f"weight: {list(_WEIGHT_TO_G.keys())}\n"
                    f"temperature: c, f, k"
                )
                return ToolResult(False, f"不支持的换算: {from_unit}→{to_unit}\n支持的单位:\n{supported}", time.time() - start)

            return ToolResult(True, f"{value} {from_unit} = {result:.6g} {to_unit}", time.time() - start)

        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    def _convert_temp(self, value: float, f: str, t: str) -> float:
        celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}.get(f)
        if celsius is None:
            raise ValueError(f"未知温度单位: {f}")
        return {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[t]

    def name(self) -> str:
        return "unit_convert"

    def description(self) -> str:
        return "Convert units. Categories: length (mm/cm/m/km/in/ft/yd/mi/li/chi/cun), weight (mg/g/kg/t/oz/lb/jin/liang), temperature (c/f/k)."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": ["length", "weight", "temperature"]},
                "value": {"type": "number", "description": "Value to convert"},
                "from_unit": {"type": "string"},
                "to_unit": {"type": "string"},
            },
            "required": ["value", "from_unit", "to_unit"],
        }


# ============ RandomTool ============


class RandomTool(Tool):
    """随机工具：随机数、随机选择、掷骰子、UUID。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        action = params.get("action", "number")

        try:
            if action == "number":
                lo = params.get("min", 1)
                hi = params.get("max", 100)
                return ToolResult(True, f"🎲 随机数 [{lo}, {hi}]: {random.randint(lo, hi)}", time.time() - start)

            elif action == "choice":
                items = params.get("items", [])
                if not items:
                    return ToolResult(False, "items 不能为空", time.time() - start)
                return ToolResult(True, f"🎯 随机选择: {random.choice(items)}", time.time() - start)

            elif action == "shuffle":
                items = list(params.get("items", []))
                if not items:
                    return ToolResult(False, "items 不能为空", time.time() - start)
                random.shuffle(items)
                return ToolResult(True, f"🔀 随机打乱: {items}", time.time() - start)

            elif action == "dice":
                n = params.get("count", 1)
                sides = params.get("sides", 6)
                rolls = [random.randint(1, sides) for _ in range(min(n, 100))]
                return ToolResult(True, f"🎲 {n}d{sides}: {rolls} (总和: {sum(rolls)})", time.time() - start)

            elif action == "uuid":
                return ToolResult(True, f"🔑 UUID: {secrets.token_hex(16)}", time.time() - start)

            elif action == "password":
                length = params.get("length", 16)
                length = min(max(length, 8), 128)
                chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*"
                pw = "".join(secrets.choice(chars) for _ in range(length))
                return ToolResult(True, f"🔐 密码 ({length}位): {pw}", time.time() - start)

            else:
                return ToolResult(False, f"未知操作: {action}，支持: number/choice/shuffle/dice/uuid/password", time.time() - start)

        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "random"

    def description(self) -> str:
        return "Random utilities. Actions: number (random int), choice (pick from list), shuffle, dice (roll NdS), uuid, password."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["number", "choice", "shuffle", "dice", "uuid", "password"]},
                "min": {"type": "integer"},
                "max": {"type": "integer"},
                "items": {"type": "array", "items": {}},
                "count": {"type": "integer", "description": "Number of dice"},
                "sides": {"type": "integer", "description": "Sides per die"},
                "length": {"type": "integer", "description": "Password length"},
            },
        }


# ============ HashTool ============


class HashTool(Tool):
    """哈希工具：计算文本的 MD5、SHA1、SHA256、SHA512。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        text = params.get("text", "")
        algorithm = params.get("algorithm", "sha256").lower()

        algos = {"md5": hashlib.md5, "sha1": hashlib.sha1, "sha256": hashlib.sha256, "sha512": hashlib.sha512}
        if algorithm not in algos:
            return ToolResult(False, f"不支持的算法: {algorithm}，支持: {list(algos.keys())}", time.time() - start)

        h = algos[algorithm](text.encode("utf-8")).hexdigest()
        return ToolResult(True, f"{algorithm.upper()}: {h}", time.time() - start)

    def name(self) -> str:
        return "hash"

    def description(self) -> str:
        return "Compute hash of text. Algorithms: md5, sha1, sha256, sha512."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to hash"},
                "algorithm": {"type": "string", "enum": ["md5", "sha1", "sha256", "sha512"], "default": "sha256"},
            },
            "required": ["text"],
        }


# ============ Base64Tool ============


class Base64Tool(Tool):
    """Base64 编解码工具。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        action = params.get("action", "encode")
        text = params.get("text", "")

        try:
            if action == "encode":
                encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
                return ToolResult(True, f"Base64 编码:\n{encoded}", time.time() - start)
            elif action == "decode":
                decoded = base64.b64decode(text).decode("utf-8")
                return ToolResult(True, f"Base64 解码:\n{decoded}", time.time() - start)
            else:
                return ToolResult(False, f"未知操作: {action}，支持: encode/decode", time.time() - start)
        except Exception as e:
            return ToolResult(False, f"错误: {e}", time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "base64"

    def description(self) -> str:
        return "Encode or decode Base64 text."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["encode", "decode"]},
                "text": {"type": "string", "description": "Text to encode/decode"},
            },
            "required": ["text"],
        }


# ============ QRCodeTool ============


class QRCodeTool(Tool):
    """二维码生成工具：将文本/URL 编码为终端可显示的二维码。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        text = params.get("text", "")

        if not text:
            return ToolResult(False, "text 不能为空", time.time() - start)

        try:
            import qrcode
            qr = qrcode.QRCode(box_size=1, border=1)
            qr.add_data(text)
            qr.make(fit=True)

            import io
            buf = io.StringIO()
            qr.print_ascii(out=buf, invert=True)
            ascii_art = buf.getvalue()

            return ToolResult(True, f"📱 二维码内容: {text}\n\n{ascii_art}", time.time() - start)

        except ImportError:
            return ToolResult(False, "需要安装 qrcode 库: pip install qrcode", time.time() - start, "ImportError")
        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "qrcode"

    def description(self) -> str:
        return "Generate a QR code in terminal ASCII art from text or URL."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text or URL to encode"},
            },
            "required": ["text"],
        }


# ============ TranslateTool ============


class TranslateTool(Tool):
    """翻译工具：使用 Google Translate 免费接口。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        import httpx

        start = time.time()
        text = params.get("text", "")
        target_lang = params.get("target_lang", "zh")
        source_lang = params.get("source_lang", "auto")

        if not text:
            return ToolResult(False, "text 不能为空", time.time() - start)

        try:
            url = "https://translate.googleapis.com/translate_a/single"
            resp = await httpx.AsyncClient(timeout=30).get(
                url,
                params={
                    "client": "gtx",
                    "sl": source_lang,
                    "tl": target_lang,
                    "dt": "t",
                    "q": text,
                },
            )
            resp.raise_for_status()
            data = resp.json()

            translated_parts = [seg[0] for seg in data[0] if seg[0]]
            translated = "".join(translated_parts)
            detected_lang = data[2] if len(data) > 2 else source_lang

            return ToolResult(
                True,
                f"🌐 翻译 ({detected_lang} → {target_lang})\n"
                f"原文: {text}\n译文: {translated}",
                time.time() - start,
            )
        except Exception as e:
            return ToolResult(False, f"翻译失败: {e}", time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "translate"

    def description(self) -> str:
        return "Translate text between languages using Google Translate. Common codes: zh(Chinese), en(English), ja(Japanese), ko(Korean), fr(French), de(German), es(Spanish)."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to translate"},
                "target_lang": {"type": "string", "description": "Target language code", "default": "zh"},
                "source_lang": {"type": "string", "description": "Source language code (auto to detect)", "default": "auto"},
            },
            "required": ["text"],
        }


# ============ WebSearchTool ============


class WebSearchTool(Tool):
    """网络搜索工具：使用 DuckDuckGo 即时答案 API。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        import httpx

        start = time.time()
        query = params.get("query", "")

        if not query:
            return ToolResult(False, "query 不能为空", time.time() - start)

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(
                    "https://api.duckduckgo.com/",
                    params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
                    headers={"User-Agent": "MiniHarness/0.1"},
                )
                resp.raise_for_status()
                data = resp.json()

            parts = []
            if data.get("AbstractText"):
                parts.append(f"📖 摘要: {data['AbstractText']}")
                if data.get("AbstractSource"):
                    parts.append(f"   来源: {data['AbstractSource']} ({data.get('AbstractURL', '')})")

            if data.get("Answer"):
                parts.append(f"💡 答案: {data['Answer']}")

            related = data.get("RelatedTopics", [])
            if related:
                parts.append("\n🔗 相关结果:")
                for i, topic in enumerate(related[:8]):
                    if isinstance(topic, dict) and topic.get("Text"):
                        parts.append(f"  {i+1}. {topic['Text'][:200]}")
                        if topic.get("FirstURL"):
                            parts.append(f"     {topic['FirstURL']}")

            if not parts:
                parts.append(f"未找到关于「{query}」的即时答案。建议用 web_fetch 工具访问 https://duckduckgo.com/?q={query} 获取更多信息。")

            return ToolResult(True, "\n".join(parts), time.time() - start)

        except Exception as e:
            return ToolResult(False, f"搜索失败: {e}", time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "web_search"

    def description(self) -> str:
        return "Search the web using DuckDuckGo. Returns instant answers, abstracts, and related topics."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
            },
            "required": ["query"],
        }


# ============ TextSummaryTool ============


class TextSummaryTool(Tool):
    """文本摘要工具：提取文本的关键信息（简易 Extractive 摘要）。"""

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        text = params.get("text", "")
        max_sentences = params.get("max_sentences", 5)

        if not text:
            return ToolResult(False, "text 不能为空", time.time() - start)

        try:
            import re

            sentences = re.split(r'(?<=[。！？.!?\n])\s*', text)
            sentences = [s.strip() for s in sentences if len(s.strip()) > 10]

            if not sentences:
                return ToolResult(True, f"原文（{len(text)} 字符）:\n{text[:500]}", time.time() - start)

            # 词频统计
            words = re.findall(r'\w+', text.lower())
            word_freq = {}
            for w in words:
                if len(w) > 2:
                    word_freq[w] = word_freq.get(w, 0) + 1

            # 句子评分
            scored = []
            for i, sent in enumerate(sentences):
                score = sum(word_freq.get(w, 0) for w in re.findall(r'\w+', sent.lower()) if len(w) > 2)
                if i == 0:
                    score *= 1.5
                scored.append((score, i, sent))

            scored.sort(key=lambda x: (-x[0], x[1]))
            top = sorted(scored[:max_sentences], key=lambda x: x[1])

            summary = "\n".join(f"- {s[2]}" for s in top)

            return ToolResult(
                True,
                f"📝 摘要（从 {len(sentences)} 句中提取 {len(top)} 句）:\n{summary}",
                time.time() - start,
            )

        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    def name(self) -> str:
        return "text_summary"

    def description(self) -> str:
        return "Extract a concise summary from long text by selecting the most important sentences."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to summarize"},
                "max_sentences": {"type": "integer", "description": "Max sentences in summary", "default": 5},
            },
            "required": ["text"],
        }


# ============ FlightTool ============


CITY_IATA = {
    "北京": "PEK", "beijing": "PEK",
    "上海": "SHA", "shanghai": "SHA",
    "广州": "CAN", "guangzhou": "CAN",
    "深圳": "SZX", "shenzhen": "SZX",
    "成都": "CTU", "chengdu": "CTU",
    "重庆": "CKG", "chongqing": "CKG",
    "杭州": "HGH", "hangzhou": "HGH",
    "武汉": "WUH", "wuhan": "WUH",
    "西安": "XIY", "xian": "XIY",
    "南京": "NKG", "nanjing": "NKG",
    "长沙": "CSX", "changsha": "CSX",
    "青岛": "TAO", "qingdao": "TAO",
    "厦门": "XMN", "xiamen": "XMN",
    "昆明": "KMG", "kunming": "KMG",
    "大连": "DLC", "dalian": "DLC",
    "三亚": "SYX", "sanya": "SYX",
    "海口": "HAK", "haikou": "HAK",
    "哈尔滨": "HRB", "harbin": "HRB",
    "天津": "TSN", "tianjin": "TSN",
    "郑州": "CGO", "zhengzhou": "CGO",
    "贵阳": "KWE", "guiyang": "KWE",
    "福州": "FOC", "fuzhou": "FOC",
    "南宁": "NNG", "nanning": "NNG",
    "合肥": "HFE", "hefei": "HFE",
    "兰州": "LHW", "lanzhou": "LHW",
    "乌鲁木齐": "URC", "urumqi": "URC",
    "拉萨": "LXA", "lhasa": "LXA",
    "东京": "NRT", "tokyo": "NRT",
    "大阪": "KIX", "osaka": "KIX",
    "首尔": "ICN", "seoul": "ICN",
    "曼谷": "BKK", "bangkok": "BKK",
    "新加坡": "SIN", "singapore": "SIN",
    "香港": "HKG", "hongkong": "HKG", "hong kong": "HKG",
    "台北": "TPE", "taipei": "TPE",
    "纽约": "JFK", "new york": "JFK", "newyork": "JFK",
    "伦敦": "LHR", "london": "LHR",
    "巴黎": "CDG", "paris": "CDG",
    "洛杉矶": "LAX", "los angeles": "LAX", "losangeles": "LAX",
    "旧金山": "SFO", "san francisco": "SFO", "sanfrancisco": "SFO",
    "悉尼": "SYD", "sydney": "SYD",
    "迪拜": "DXB", "dubai": "DXB",
}

IATA_CITY = {v: k for k, v in CITY_IATA.items() if k == k.lower() or not k[0].isascii()}


def _resolve_iata(name: str) -> Optional[str]:
    """Resolve city name (Chinese/English/IATA) to IATA code."""
    name = name.strip()
    if len(name) == 3 and name.isascii() and name.isupper():
        return name
    return CITY_IATA.get(name) or CITY_IATA.get(name.lower())


class FlightTool(Tool):
    """航班查询工具：查询两个城市之间的航班信息。

    支持两种模式：
    1. Amadeus API（需配置 AMADEUS_API_KEY + AMADEUS_API_SECRET）— 返回真实航班数据
    2. Web Search 回退（无需配置）— 通过搜索引擎获取航班参考信息
    """

    AMADEUS_AUTH_URL = "https://test.api.amadeus.com/v1/security/oauth2/token"
    AMADEUS_FLIGHT_URL = "https://test.api.amadeus.com/v2/shopping/flight-offers"

    def __init__(self):
        self.api_key = os.getenv("AMADEUS_API_KEY", "")
        self.api_secret = os.getenv("AMADEUS_API_SECRET", "")
        self._token: Optional[str] = None
        self._token_expiry: float = 0

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        start = time.time()
        origin = params.get("origin", "")
        destination = params.get("destination", "")
        date = params.get("date", "")
        adults = params.get("adults", 1)
        max_results = params.get("max_results", 5)

        if not origin or not destination:
            return ToolResult(False, "origin 和 destination 不能为空", time.time() - start)

        origin_iata = _resolve_iata(origin)
        dest_iata = _resolve_iata(destination)

        if not origin_iata:
            supported = ", ".join(sorted(set(
                k for k in CITY_IATA if not k[0].isascii() or k[0].isupper()
            )))
            return ToolResult(
                False,
                f"无法识别出发城市: {origin}\n支持的城市: {supported}",
                time.time() - start,
            )
        if not dest_iata:
            return ToolResult(False, f"无法识别目的城市: {destination}", time.time() - start)

        if not date:
            from datetime import datetime, timedelta
            date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        # Try Amadeus API first
        if self.api_key and self.api_secret:
            result = await self._search_amadeus(
                origin_iata, dest_iata, date, adults, max_results, start
            )
            if result is not None:
                return result

        # Fallback: web search
        return await self._search_web(origin, destination, date, origin_iata, dest_iata, start)

    async def _search_amadeus(
        self, origin: str, dest: str, date: str, adults: int, max_results: int, start: float
    ) -> Optional[ToolResult]:
        """Search flights via Amadeus Self-Service API."""
        import httpx

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                # Get/refresh token
                if not self._token or time.time() >= self._token_expiry:
                    resp = await client.post(
                        self.AMADEUS_AUTH_URL,
                        data={
                            "grant_type": "client_credentials",
                            "client_id": self.api_key,
                            "client_secret": self.api_secret,
                        },
                    )
                    resp.raise_for_status()
                    token_data = resp.json()
                    self._token = token_data["access_token"]
                    self._token_expiry = time.time() + token_data.get("expires_in", 1799) - 60

                # Search flights
                resp = await client.get(
                    self.AMADEUS_FLIGHT_URL,
                    headers={"Authorization": f"Bearer {self._token}"},
                    params={
                        "originLocationCode": origin,
                        "destinationLocationCode": dest,
                        "departureDate": date,
                        "adults": adults,
                        "max": max_results,
                    },
                )
                resp.raise_for_status()
                data = resp.json()

            offers = data.get("data", [])
            if not offers:
                return ToolResult(
                    True,
                    f"✈️ {origin}→{dest} ({date}): 未找到航班",
                    time.time() - start,
                )

            lines = [f"✈️ {origin}→{dest} ({date}) 共 {len(offers)} 个航班:\n"]
            for i, offer in enumerate(offers, 1):
                itins = offer.get("itineraries", [])
                if not itins:
                    continue
                seg = itins[0].get("segments", [{}])[0]
                price = offer.get("price", {})
                carrier = seg.get("carrierCode", "?")
                flight_no = seg.get("number", "")
                dep = seg.get("departure", {}).get("at", "?")[:16]
                arr = seg.get("arrival", {}).get("at", "?")[:16]
                duration = itins[0].get("duration", "?").replace("PT", "").replace("H", "h").replace("M", "m")
                amount = price.get("total", "?")
                currency = price.get("currency", "CNY")

                lines.append(
                    f"  {i}. {carrier}{flight_no}\n"
                    f"     出发: {dep} → 到达: {arr}\n"
                    f"     飞行时长: {duration} | 价格: {amount} {currency}"
                )

            lines.append(f"\n数据来源: Amadeus Flight API")
            return ToolResult(True, "\n".join(lines), time.time() - start)

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                self._token = None
            return None
        except Exception:
            return None

    async def _search_web(
        self, origin: str, dest: str, date: str, origin_iata: str, dest_iata: str, start: float
    ) -> ToolResult:
        """Fallback when Amadeus API is unavailable: return direct booking links.

        历史说明：之前尝试用 Bing HTML 接口解析实时数据，但 Bing 的 format=json 早已失效，
        返回的 HTML 剥 tag 后命中关键词的全是 JS 模板字符串，没有可用结果；DuckDuckGo
        在境内经常超时。这里改为诚实返回直链，把"实时数据获取"留给用户配 Amadeus key。
        """
        parts = [
            f"✈️ {origin}({origin_iata}) → {dest}({dest_iata})  日期: {date}\n",
            "⚠️ 当前未配置实时航班 API，无法直接获取时刻表。建议通过以下平台直接查询：\n",
            "| 平台 | 链接 |",
            "|------|------|",
            f"| 🛫 携程 | [查看航班](https://flights.ctrip.com/online/list/oneway-{origin_iata}-{dest_iata}?depdate={date}) |",
            f"| 🛫 去哪儿 | [查看航班](https://flight.qunar.com/site/oneway_list.htm?searchDepartureAirport={origin}&searchArrivalAirport={dest}&searchDepartureTime={date}) |",
            "| 🛫 飞猪 | [查看航班](https://www.fliggy.com/flight/domestic) |",
            f"| 🛫 Google Flights | [查看航班](https://www.google.com/travel/flights?q=flights+from+{origin_iata}+to+{dest_iata}+on+{date}) |",
            "",
            "💡 配置 Amadeus API 可在 Agent 内直接获取实时航班数据：",
            "  1. 免费注册 https://developers.amadeus.com（Self-Service 套餐）",
            "  2. 在 .env 中添加: AMADEUS_API_KEY=xxx 和 AMADEUS_API_SECRET=xxx",
        ]

        return ToolResult(True, "\n".join(parts), time.time() - start)

    def name(self) -> str:
        return "flight_search"

    def description(self) -> str:
        return "Search flights between two cities. Supports Chinese city names (北京/上海/成都...), English names, or IATA codes (PEK/SHA/CTU). Returns flight schedules, duration, and prices when Amadeus API is configured."

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "Departure city (e.g. 北京, Beijing, PEK)"},
                "destination": {"type": "string", "description": "Arrival city (e.g. 成都, Chengdu, CTU)"},
                "date": {"type": "string", "description": "Departure date (YYYY-MM-DD), defaults to tomorrow"},
                "adults": {"type": "integer", "description": "Number of passengers", "default": 1},
                "max_results": {"type": "integer", "description": "Max flights to return", "default": 5},
            },
            "required": ["origin", "destination"],
        }


# ============ LifeServiceTool ============


# Service type detection keywords
_SERVICE_KEYWORDS = {
    "movie": ["电影", "影院", "放映", "购票", "排片", "IMAX", "movie", "cinema", "film"],
    "show": ["演出", "演唱会", "话剧", "音乐会", "展览", "live", "concert", "show",
             "门票", "票务", "大麦", "音乐节", "脱口秀", "相声", "歌剧", "舞剧"],
    "food": ["外卖", "点餐", "送餐", "饿了么", "美团", "吃什么", "餐厅", "饭店",
             "美食", "奶茶", "咖啡", "food", "delivery", "order food"],
    "restaurant": ["订座", "预约", "排队", "等位", "推荐餐厅", "附近餐厅",
                   "dining", "restaurant", "reserve"],
    "hotel": ["酒店", "住宿", "民宿", "宾馆", "hotel", "住宿", "入住", "退房"],
    "train": ["火车票", "高铁", "动车", "火车", "12306", "train", "railway"],
}

# Platform link templates
_PLATFORMS = {
    "movie": {
        "猫眼电影": "https://m.maoyan.com/search?kw={query}",
        "淘票票": "https://h5.m.taopiaopiao.com/app/search/index.html?keyword={query}",
        "豆瓣电影": "https://search.douban.com/movie/subject_search?search_text={query}",
    },
    "show": {
        "大麦网": "https://search.damai.cn/searchajax.html?keyword={query}",
        "摩天轮票务": "https://www.moretickets.com/search?keyword={query}",
        "秀动": "https://www.showstart.com/search?keyword={query}",
    },
    "food": {
        "美团外卖": "https://waimai.meituan.com/search?q={query}",
        "饿了么": "https://www.ele.me/search?keyword={query}",
    },
    "restaurant": {
        "大众点评": "https://www.dianping.com/search/keyword/0/{query}",
        "美团": "https://www.meituan.com/s/{query}",
        "高德地图": "https://ditu.amap.com/search?query={query}",
    },
    "hotel": {
        "携程酒店": "https://hotels.ctrip.com/hotels/list?keyword={query}",
        "飞猪酒店": "https://www.fliggy.com/hotel",
        "美团酒店": "https://hotel.meituan.com/search?keyword={query}",
    },
    "train": {
        "12306": "https://kyfw.12306.cn/otn/leftTicket/init",
        "携程火车票": "https://trains.ctrip.com/webapp/train/list?ticketType=0",
        "去哪儿火车票": "https://train.qunar.com/",
    },
}

_SERVICE_LABELS = {
    "movie": "🎬 电影票",
    "show": "🎭 演出/门票",
    "food": "🍜 外卖",
    "restaurant": "🍽️ 餐厅",
    "hotel": "🏨 酒店住宿",
    "train": "🚄 火车票",
}


def _detect_service(query: str) -> str:
    """Detect service type from query keywords."""
    q = query.lower()
    scores = {}
    for service, keywords in _SERVICE_KEYWORDS.items():
        scores[service] = sum(1 for kw in keywords if kw.lower() in q)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "food"


class LifeServiceTool(Tool):
    """生活服务工具：电影票、演出票、外卖、餐厅、酒店、火车票。

    自动识别用户意图，搜索相关信息，生成各平台直达链接。
    支持：movie(电影), show(演出), food(外卖), restaurant(餐厅), hotel(酒店), train(火车票)
    """

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        import httpx

        start = time.time()
        query = params.get("query", "")
        service_type = params.get("service", "")
        city = params.get("city", "")

        if not query:
            return ToolResult(False, "query 不能为空", time.time() - start)

        # Auto-detect if not specified
        if not service_type or service_type == "auto":
            service_type = _detect_service(query)

        if service_type not in _PLATFORMS:
            supported = ", ".join(_PLATFORMS.keys())
            return ToolResult(
                False,
                f"不支持的服务类型: {service_type}\n支持: {supported}",
                time.time() - start,
            )

        label = _SERVICE_LABELS.get(service_type, service_type)
        full_query = f"{city} {query}".strip() if city else query

        # Search via Bing
        search_results = await self._search_bing(full_query, service_type)

        # Build response
        parts = [f"{label} | 搜索: {full_query}\n"]

        if search_results:
            parts.append("📋 搜索结果:")
            for item in search_results:
                parts.append(f"  • {item}")
            parts.append("")

        # Platform links
        parts.append("🔗 平台直达：")
        encoded_query = full_query.replace(" ", "+")
        for platform, url_template in _PLATFORMS[service_type].items():
            url = url_template.replace("{query}", encoded_query)
            parts.append(f"  • {platform}: {url}")

        # Tips based on service type
        tips = self._get_tips(service_type, query, city)
        if tips:
            parts.append(f"\n💡 {tips}")

        return ToolResult(True, "\n".join(parts), time.time() - start)

    async def _search_bing(self, query: str, service_type: str) -> list:
        """Search Bing for relevant results."""
        import httpx
        import re

        try:
            search_query = query
            if service_type == "movie":
                search_query = f"{query} 电影 评分 排片"
            elif service_type == "show":
                search_query = f"{query} 演出 门票 时间 地点"
            elif service_type == "food":
                search_query = f"{query} 外卖 推荐 评分"
            elif service_type == "restaurant":
                search_query = f"{query} 餐厅 推荐 评分 人均"
            elif service_type == "hotel":
                search_query = f"{query} 酒店 价格 评分"
            elif service_type == "train":
                search_query = f"{query} 火车时刻 票价"

            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    "https://cn.bing.com/search",
                    params={"q": search_query},
                    headers={
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) MiniHarness/0.1"
                    },
                )
                if resp.status_code != 200:
                    return []

                text = resp.text
                clean = re.sub(r'<[^>]+>', ' ', text)
                clean = re.sub(r'\s+', ' ', clean).strip()

                # Extract relevant sentences
                type_keywords = {
                    "movie": ["评分", "排片", "票房", "导演", "主演", "上映", "豆瓣", "分钟"],
                    "show": ["门票", "演出", "时间", "地点", "场馆", "票价", "场"],
                    "food": ["评分", "人均", "推荐", "口味", "配送", "分钟"],
                    "restaurant": ["评分", "人均", "推荐", "地址", "营业", "口味"],
                    "hotel": ["评分", "价格", "房间", "地址", "入住", "退房"],
                    "train": ["时刻", "票价", "出发", "到达", "历时", "二等座", "一等座"],
                }
                keywords = type_keywords.get(service_type, [])
                sentences = re.split(r'[。！？\n]', clean)
                relevant = [
                    s.strip() for s in sentences
                    if any(kw in s for kw in keywords) and 15 < len(s.strip()) < 200
                ]
                return relevant[:5]

        except Exception:
            return []

    def _get_tips(self, service_type: str, query: str, city: str) -> str:
        """Get contextual tips."""
        tips = {
            "movie": "建议提前在猫眼/淘票票选座，热门场次容易售罄。IMAX 厅观影体验更佳但价格较高。",
            "show": "热门演出建议在大麦网开售时抢票。注意查看退票政策，部分演出不支持退票。",
            "food": "美团外卖和饿了么经常有满减优惠，可以对比两家价格。高峰期配送可能需要 40-60 分钟。",
            "restaurant": "建议提前在大众点评查看评分和评论，热门餐厅建议电话预约或提前排号。",
            "hotel": "建议对比携程、飞猪、美团三家价格。注意查看取消政策，部分特价房不可取消。",
            "train": "12306 是唯一官方购票渠道，建议提前 15 天购票。候补购票成功率较高。",
        }
        return tips.get(service_type, "")

    def name(self) -> str:
        return "life_service"

    def description(self) -> str:
        return (
            "Search and book daily life services. Auto-detects intent from query. "
            "Services: movie(电影票), show(演出/门票), food(外卖), "
            "restaurant(餐厅), hotel(酒店), train(火车票). "
            "Returns search results and direct platform links."
        )

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query (e.g. '哪吒2', '周杰伦演唱会', '黄焖鸡')"},
                "service": {
                    "type": "string",
                    "enum": ["auto", "movie", "show", "food", "restaurant", "hotel", "train"],
                    "default": "auto",
                    "description": "Service type (auto-detect if not specified)",
                },
                "city": {"type": "string", "description": "City name for location-based search"},
            },
            "required": ["query"],
        }


# ============ GaodeMapTool ============


class GaodeMapTool(Tool):
    """高德地图工具：POI 搜索、路线规划、天气查询、地理编码。

    需要配置 GAODE_API_KEY（免费注册: https://console.amap.com/）
    支持的 action:
    - poi_search: 搜索地点（酒店、餐厅、景点等）
    - route: 路线规划（驾车/公交/步行）
    - weather: 城市天气
    - geocode: 地址转坐标
    """

    BASE_URL = "https://restapi.amap.com/v3"

    def __init__(self):
        self.api_key = os.getenv("GAODE_API_KEY", "")

    async def call(self, params: Dict[str, Any]) -> ToolResult:
        import httpx

        start = time.time()
        action = params.get("action", "poi_search")

        if not self.api_key:
            return ToolResult(
                False,
                "需要配置 GAODE_API_KEY。免费注册: https://console.amap.com/\n"
                "在 .env 中添加: GAODE_API_KEY=你的key",
                time.time() - start,
            )

        try:
            if action == "poi_search":
                return await self._poi_search(params, start)
            elif action == "route":
                return await self._route(params, start)
            elif action == "weather":
                return await self._weather(params, start)
            elif action == "geocode":
                return await self._geocode(params, start)
            else:
                return ToolResult(
                    False,
                    f"未知操作: {action}，支持: poi_search/route/weather/geocode",
                    time.time() - start,
                )
        except Exception as e:
            return ToolResult(False, str(e), time.time() - start, type(e).__name__)

    async def _poi_search(self, params: Dict, start: float) -> ToolResult:
        """搜索 POI（酒店、餐厅、景点等）"""
        import httpx

        keywords = params.get("keywords", "")
        city = params.get("city", "")
        category = params.get("category", "")  # e.g., "酒店", "餐饮", "景点"
        page_size = params.get("page_size", 10)

        if not keywords:
            return ToolResult(False, "keywords 不能为空", time.time() - start)

        # POI type codes: https://lbs.amap.com/api/webservice/download
        type_map = {
            "酒店": "100000", "住宿": "100000", "宾馆": "100000",
            "餐厅": "050000", "餐饮": "050000", "美食": "050000",
            "景点": "110000", "景区": "110000", "旅游": "110000",
            "购物": "060000", "商场": "060000",
            "医院": "090000",
            "学校": "141200",
        }

        types = type_map.get(category, "")

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{self.BASE_URL}/place/text",
                params={
                    "key": self.api_key,
                    "keywords": keywords,
                    "city": city,
                    "types": types,
                    "citylimit": "true" if city else "false",
                    "offset": page_size,
                    "output": "JSON",
                    "extensions": "all",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        if data.get("status") != "1":
            return ToolResult(
                False,
                f"API 错误: {data.get('info', '未知错误')}",
                time.time() - start,
            )

        pois = data.get("pois", [])
        total = data.get("count", "0")

        if not pois:
            return ToolResult(
                True,
                f"📍 未找到「{keywords}」相关结果" + (f"（城市: {city}）" if city else ""),
                time.time() - start,
            )

        lines = [f"📍 找到 {total} 个结果（显示前 {len(pois)} 个）:\n"]

        for i, poi in enumerate(pois, 1):
            name = poi.get("name", "?")
            address = poi.get("address", "暂无地址")
            if isinstance(address, list):
                address = address[0] if address else "暂无地址"
            tel = poi.get("tel", "")
            rating = poi.get("biz_ext", {}).get("rating", "") if isinstance(poi.get("biz_ext"), dict) else ""
            cost = poi.get("biz_ext", {}).get("cost", "") if isinstance(poi.get("biz_ext"), dict) else ""
            distance = poi.get("distance", "")
            location = poi.get("location", "")

            line = f"  {i}. **{name}**"
            if rating:
                line += f"  ⭐ {rating}"
            if cost:
                line += f"  💰 ¥{cost}/人"
            line += f"\n     📍 {address}"
            if tel and tel != "[]":
                line += f"\n     📞 {tel}"
            if distance:
                line += f"\n     📏 距离: {distance}m"
            if location:
                line += f"\n     🗺️ 坐标: {location}"

            lines.append(line)

        return ToolResult(True, "\n".join(lines), time.time() - start)

    async def _route(self, params: Dict, start: float) -> ToolResult:
        """路线规划"""
        import httpx

        origin = params.get("origin", "")  # "lng,lat" or address
        destination = params.get("destination", "")  # "lng,lat" or address
        mode = params.get("mode", "driving")  # driving/transit/walking/riding
        city = params.get("city", "")

        if not origin or not destination:
            return ToolResult(False, "origin 和 destination 不能为空", time.time() - start)

        origin_geo: Optional[Dict[str, str]] = None

        # If not coordinates, geocode first
        if "," not in origin:
            origin_geo = await self._geocode_raw(origin, city)
            if not origin_geo:
                return ToolResult(False, f"无法解析起点地址: {origin}", time.time() - start)
            origin = origin_geo["location"]
            # 所有 mode 都应从起点 geocode 结果推断 city，避免 destination 被同名异地地址坑。
            # （transit API 还额外要求 city 参数）
            if not city and origin_geo.get("city"):
                city = origin_geo["city"]

        if "," not in destination:
            # 必须用 origin 推断出的 city（而非空）来 geocode，
            # 否则同名的异地地址会被匹配到。例如 "春熙路" 在云南昭通、
            # 昆明、贵州凯里都有同名道路，无 city 时会被错误匹配。
            dest_geo = await self._geocode_raw(destination, city)
            if not dest_geo:
                return ToolResult(False, f"无法解析终点地址: {destination}", time.time() - start)
            destination = dest_geo["location"]

        endpoint_map = {
            "driving": "/direction/driving",
            "transit": "/direction/transit/integrated",
            "walking": "/direction/walking",
            "riding": "/direction/riding",
        }
        endpoint = endpoint_map.get(mode, "/direction/driving")

        req_params = {
            "key": self.api_key,
            "origin": origin,
            "destination": destination,
            "output": "JSON",
        }
        if mode == "transit" and city:
            req_params["city"] = city
        elif mode == "transit" and not city:
            return ToolResult(
                False,
                "公交/地铁路线规划必须指定 city（高德 API 强制要求）。"
                "可调用 geocode action 解析起点地址拿到城市，或显式传 city 参数。",
                time.time() - start,
            )

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                f"{self.BASE_URL}{endpoint}",
                params=req_params,
            )
            resp.raise_for_status()
            data = resp.json()

        if data.get("status") != "1":
            return ToolResult(False, f"路线规划失败: {data.get('info', '未知错误')}", time.time() - start)

        route = data.get("route", {})

        # transit 模式：响应在 route.transits（结构与驾车 route.paths 不同）
        if mode == "transit":
            return self._format_transit(route, city, start)

        # 驾车/步行/骑行：route.paths
        paths = route.get("paths", [])
        if not paths:
            return ToolResult(True, "🚗 未找到可行路线", time.time() - start)

        mode_labels = {"driving": "🚗 驾车", "walking": "🚶 步行", "riding": "🚴 骑行"}
        label = mode_labels.get(mode, mode)

        lines = [f"{label} 路线规划（{len(paths)} 条方案）:\n"]

        for i, path in enumerate(paths[:3], 1):
            distance = path.get("distance", "?")
            duration = path.get("duration", "?")
            distance_km = f"{int(distance) / 1000:.1f}km" if distance.isdigit() else distance
            duration_min = f"{int(duration) // 60}分钟" if duration.isdigit() else duration
            strategy = path.get("strategy", "")
            tolls = path.get("tolls", "")

            line = f"  方案 {i}: {distance_km}，约 {duration_min}"
            if tolls and tolls != "0":
                line += f"，过路费 ¥{tolls}"
            if strategy:
                line += f"（{strategy}）"
            lines.append(line)

        return ToolResult(True, "\n".join(lines), time.time() - start)

    @staticmethod
    def _format_transit(route: Dict, city: str, start: float) -> ToolResult:
        """格式化公交/地铁路线（高德 route.transits 响应）

        每个 segment 是一个完整的"出行段"，可能同时包含 walking/bus/railway 三个
        子字段（实际只用其中 1-2 个）。需要把它们逐个展开成可读步骤。
        """
        transits = route.get("transits", [])
        if not transits:
            return ToolResult(
                True,
                f"🚌 {city or ''} 未找到可行的公交/地铁路线（可能需要多次换乘或暂未运营）。",
                time.time() - start,
            )

        lines = [f"🚌 公交/地铁路线（{len(transits)} 条方案）:\n"]

        def _walking_step(w) -> List[str]:
            if not w:
                return []
            items = w if isinstance(w, list) else [w]
            out = []
            for w_item in items:
                if not isinstance(w_item, dict):
                    continue
                d = w_item.get("distance", "?")
                d_m = f"{d}m" if str(d).lstrip("-").isdigit() else d
                instruction = ""
                for st in w_item.get("steps", [])[:1]:
                    instruction = st.get("instruction", "")
                line = f"      🚶 步行 {d_m}"
                if instruction:
                    line += f"（{instruction[:80]}）"
                out.append(line)
            return out

        def _bus_lines(b) -> List[str]:
            if not b or not isinstance(b, dict):
                return []
            buslines = b.get("buslines") or []
            if not buslines:
                return []
            out = []
            for bl in buslines:
                name = bl.get("name", "")
                dep = bl.get("departure_stop", {}).get("name", "")
                arr = bl.get("arrival_stop", {}).get("name", "")
                via_stops = [s.get("name", "") for s in bl.get("via_stops", [])]
                via = " → ".join(via_stops) if via_stops else ""
                via_str = f" 经停: {via}" if via else ""
                out.append(f"      🚌 {name}: {dep} → {arr}{via_str}")
            return out

        def _railway_lines(r) -> List[str]:
            if not r:
                return []
            items = r if isinstance(r, list) else [r]
            out = []
            for rw in items:
                if not isinstance(rw, dict):
                    continue
                # 高德返回的 railway 即使未用也是非空 dict（含 via_stops/alters/spaces 空数组），
                # 需要看 name/dep/arr 是否有真实内容
                name = rw.get("name", "")
                dep = (rw.get("departure_stop") or {}).get("name", "")
                arr = (rw.get("arrival_stop") or {}).get("name", "")
                if not (name or dep or arr):
                    continue
                via_stops = [s.get("name", "") for s in rw.get("via_stops", [])]
                via = " → ".join(via_stops) if via_stops else ""
                via_str = f" 经停: {via}" if via else ""
                out.append(f"      🚇 {name}: {dep} → {arr}{via_str}")
            return out

        for i, t in enumerate(transits[:3], 1):
            duration = t.get("duration", "?")
            walking = t.get("walking_distance", "?")
            cost = t.get("cost", "?")
            duration_min = f"{int(duration) // 60}分钟" if str(duration).isdigit() else duration
            walking_m = f"{walking}m" if str(walking).isdigit() else walking

            header = f"  方案 {i}: 约 {duration_min} | 步行 {walking_m}"
            if cost not in ("?", "", None, 0, "0"):
                header += f" | 票价 ¥{cost}"
            lines.append(header)

            for j, seg in enumerate(t.get("segments", []), 1):
                lines.append(f"    {j}.")
                lines.extend(_walking_step(seg.get("walking")))
                lines.extend(_bus_lines(seg.get("bus")))
                lines.extend(_railway_lines(seg.get("railway")))

        return ToolResult(True, "\n".join(lines), time.time() - start)

    async def _weather(self, params: Dict, start: float) -> ToolResult:
        """天气查询"""
        import httpx

        city = params.get("city", "")
        extensions = params.get("extensions", "all")  # base(实况) / all(预报)

        if not city:
            return ToolResult(False, "city 不能为空", time.time() - start)

        # First get city code
        async with httpx.AsyncClient(timeout=30) as client:
            geo_resp = await client.get(
                f"{self.BASE_URL}/config/district",
                params={"key": self.api_key, "keywords": city, "subdistrict": 0},
            )
            geo_data = geo_resp.json()

            districts = geo_data.get("districts", [])
            if not districts:
                return ToolResult(False, f"未找到城市: {city}", time.time() - start)

            city_code = districts[0].get("adcode", "")
            city_name = districts[0].get("name", city)

            # Query weather
            resp = await client.get(
                f"{self.BASE_URL}/weather/weatherInfo",
                params={
                    "key": self.api_key,
                    "city": city_code,
                    "extensions": extensions,
                    "output": "JSON",
                },
            )
            resp.raise_for_status()
            data = resp.json()

        if data.get("status") != "1":
            return ToolResult(False, f"天气查询失败: {data.get('info', '')}", time.time() - start)

        lives = data.get("lives", [])
        forecasts = data.get("forecasts", [])

        lines = [f"🌤️ {city_name} 天气:\n"]

        if lives:
            live = lives[0]
            lines.append(f"  实况（{live.get('reporttime', '')}）:")
            lines.append(f"  天气: {live.get('weather', '?')} | 温度: {live.get('temperature', '?')}°C")
            lines.append(f"  湿度: {live.get('humidity', '?')}% | 风向: {live.get('winddirection', '?')}风 {live.get('windpower', '?')}级")

        if forecasts:
            forecast = forecasts[0]
            casts = forecast.get("casts", [])
            lines.append(f"\n  未来 {len(casts)} 天预报:")
            for cast in casts[:4]:
                date = cast.get("date", "?")
                day_weather = cast.get("dayweather", "?")
                night_weather = cast.get("nightweather", "?")
                day_temp = cast.get("daytemp", "?")
                night_temp = cast.get("nighttemp", "?")
                lines.append(
                    f"  {date}: {day_weather} {day_temp}°C / {night_weather} {night_temp}°C"
                )

        return ToolResult(True, "\n".join(lines), time.time() - start)

    async def _geocode(self, params: Dict, start: float) -> ToolResult:
        """地理编码：地址转坐标"""
        address = params.get("address", "")
        city = params.get("city", "")

        if not address:
            return ToolResult(False, "address 不能为空", time.time() - start)

        result = await self._geocode_raw(address, city)
        if result:
            addr = result.get("formatted_address") or address
            extra = ""
            if result.get("district"):
                extra = f" ({result['city']} · {result['district']})" if result.get("city") else f" ({result['district']})"
            return ToolResult(
                True,
                f"📍 {addr}{extra}\n坐标: {result['location']}",
                time.time() - start,
            )
        return ToolResult(False, f"无法解析地址: {address}", time.time() - start)

    async def _geocode_raw(self, address: str, city: str = "") -> Optional[Dict[str, str]]:
        """地址转坐标 + 城市

        Returns:
            {"location": "lng,lat", "city": "成都市", "district": "...", "formatted_address": "..."} 或 None
        """
        import httpx

        if not self.api_key:
            return None

        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                f"{self.BASE_URL}/geocode/geo",
                params={
                    "key": self.api_key,
                    "address": address,
                    "city": city,
                    "output": "JSON",
                },
            )
            data = resp.json()

        if data.get("status") == "1":
            geocodes = data.get("geocodes", [])
            if geocodes:
                g = geocodes[0]
                return {
                    "location": g.get("location", ""),
                    "city": g.get("city", ""),
                    "district": g.get("district", ""),
                    "formatted_address": g.get("formatted_address", ""),
                }
        return None

    def name(self) -> str:
        return "gaode_map"

    def description(self) -> str:
        return (
            "Gaode/Amap map tool. Actions: poi_search (search hotels/restaurants/attractions with real data), "
            "route (driving/transit/walking between locations), weather (city weather), geocode (address to coordinates). "
            "Requires GAODE_API_KEY in .env."
        )

    def input_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["poi_search", "route", "weather", "geocode"],
                },
                "keywords": {"type": "string", "description": "POI search keywords"},
                "city": {"type": "string", "description": "City name"},
                "category": {"type": "string", "description": "POI category: 酒店/餐饮/景点/购物"},
                "page_size": {"type": "integer", "default": 10},
                "origin": {"type": "string", "description": "Start point (address or lng,lat)"},
                "destination": {"type": "string", "description": "End point (address or lng,lat)"},
                "mode": {"type": "string", "enum": ["driving", "transit", "walking", "riding"], "default": "driving"},
                "address": {"type": "string", "description": "Address for geocoding"},
                "extensions": {"type": "string", "enum": ["base", "all"], "default": "all"},
            },
        }

