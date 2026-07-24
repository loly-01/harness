"""Tests for mini_harness/tools/daily.py - Daily utility tools."""

import math

import pytest

from mini_harness.tools.daily import (
    Base64Tool,
    CalculatorTool,
    DateTimeTool,
    HashTool,
    QRCodeTool,
    RandomTool,
    TextSummaryTool,
    TranslateTool,
    UnitConvertTool,
    WebSearchTool,
)


# ============ CalculatorTool ============


class TestCalculatorTool:
    @pytest.fixture
    def tool(self):
        return CalculatorTool()

    @pytest.mark.asyncio
    async def test_basic_arithmetic(self, tool):
        r = await tool.call({"expression": "2 + 3"})
        assert r.success
        assert "5" in r.content

    @pytest.mark.asyncio
    async def test_power(self, tool):
        r = await tool.call({"expression": "2 ** 10"})
        assert r.success
        assert "1024" in r.content

    @pytest.mark.asyncio
    async def test_sqrt(self, tool):
        r = await tool.call({"expression": "sqrt(144)"})
        assert r.success
        assert "12" in r.content

    @pytest.mark.asyncio
    async def test_trig(self, tool):
        r = await tool.call({"expression": "sin(0)"})
        assert r.success
        assert "0" in r.content

    @pytest.mark.asyncio
    async def test_pi_constant(self, tool):
        r = await tool.call({"expression": "pi"})
        assert r.success
        assert "3.14159" in r.content

    @pytest.mark.asyncio
    async def test_complex_expression(self, tool):
        r = await tool.call({"expression": "sqrt(2) * pi"})
        assert r.success
        val = float(r.content.split("=")[-1].strip())
        assert abs(val - math.sqrt(2) * math.pi) < 0.001

    @pytest.mark.asyncio
    async def test_factorial(self, tool):
        r = await tool.call({"expression": "factorial(5)"})
        assert r.success
        assert "120" in r.content

    @pytest.mark.asyncio
    async def test_invalid_expression(self, tool):
        r = await tool.call({"expression": "import os"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_division_by_zero(self, tool):
        r = await tool.call({"expression": "1 / 0"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_undefined_variable(self, tool):
        r = await tool.call({"expression": "x + 1"})
        assert not r.success

    def test_name(self, tool):
        assert tool.name() == "calculator"

    def test_input_schema(self, tool):
        schema = tool.input_schema()
        assert "expression" in schema["properties"]


# ============ DateTimeTool ============


class TestDateTimeTool:
    @pytest.fixture
    def tool(self):
        return DateTimeTool()

    @pytest.mark.asyncio
    async def test_now_default(self, tool):
        r = await tool.call({"action": "now"})
        assert r.success
        assert "当前时间" in r.content

    @pytest.mark.asyncio
    async def test_now_with_timezone(self, tool):
        r = await tool.call({"action": "now", "timezone": "beijing"})
        assert r.success
        assert "Asia/Shanghai" in r.content

    @pytest.mark.asyncio
    async def test_now_utc(self, tool):
        r = await tool.call({"action": "now", "timezone": "UTC"})
        assert r.success
        assert "UTC" in r.content

    @pytest.mark.asyncio
    async def test_convert(self, tool):
        r = await tool.call({
            "action": "convert",
            "from_timezone": "UTC",
            "to_timezone": "Asia/Shanghai",
            "datetime": "2026-01-01T00:00:00",
        })
        assert r.success
        assert "08:00" in r.content

    @pytest.mark.asyncio
    async def test_diff(self, tool):
        r = await tool.call({
            "action": "diff",
            "date1": "2026-01-01",
            "date2": "2026-01-11",
        })
        assert r.success
        assert "10" in r.content

    @pytest.mark.asyncio
    async def test_add(self, tool):
        r = await tool.call({
            "action": "add",
            "datetime": "2026-01-01T12:00:00",
            "days": 5,
            "hours": 3,
        })
        assert r.success
        assert "2026-01-06" in r.content

    @pytest.mark.asyncio
    async def test_invalid_timezone(self, tool):
        r = await tool.call({"action": "now", "timezone": "Invalid/Zone"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_unknown_action(self, tool):
        r = await tool.call({"action": "unknown"})
        assert not r.success


# ============ UnitConvertTool ============


class TestUnitConvertTool:
    @pytest.fixture
    def tool(self):
        return UnitConvertTool()

    @pytest.mark.asyncio
    async def test_length_m_to_km(self, tool):
        r = await tool.call({"category": "length", "value": 1000, "from_unit": "m", "to_unit": "km"})
        assert r.success
        assert "1" in r.content

    @pytest.mark.asyncio
    async def test_length_ft_to_m(self, tool):
        r = await tool.call({"category": "length", "value": 1, "from_unit": "ft", "to_unit": "m"})
        assert r.success
        assert "0.3048" in r.content

    @pytest.mark.asyncio
    async def test_weight_kg_to_lb(self, tool):
        r = await tool.call({"category": "weight", "value": 1, "from_unit": "kg", "to_unit": "lb"})
        assert r.success

    @pytest.mark.asyncio
    async def test_temp_c_to_f(self, tool):
        r = await tool.call({"category": "temperature", "value": 100, "from_unit": "c", "to_unit": "f"})
        assert r.success
        assert "212" in r.content

    @pytest.mark.asyncio
    async def test_temp_f_to_c(self, tool):
        r = await tool.call({"category": "temperature", "value": 32, "from_unit": "f", "to_unit": "c"})
        assert r.success
        assert "0" in r.content

    @pytest.mark.asyncio
    async def test_chinese_units(self, tool):
        r = await tool.call({"category": "length", "value": 1, "from_unit": "li", "to_unit": "m"})
        assert r.success
        assert "500" in r.content

    @pytest.mark.asyncio
    async def test_missing_value(self, tool):
        r = await tool.call({"category": "length", "from_unit": "m", "to_unit": "km"})
        assert not r.success


# ============ RandomTool ============


class TestRandomTool:
    @pytest.fixture
    def tool(self):
        return RandomTool()

    @pytest.mark.asyncio
    async def test_number_default(self, tool):
        r = await tool.call({"action": "number"})
        assert r.success

    @pytest.mark.asyncio
    async def test_number_range(self, tool):
        r = await tool.call({"action": "number", "min": 10, "max": 20})
        assert r.success

    @pytest.mark.asyncio
    async def test_choice(self, tool):
        r = await tool.call({"action": "choice", "items": ["a", "b", "c"]})
        assert r.success

    @pytest.mark.asyncio
    async def test_choice_empty(self, tool):
        r = await tool.call({"action": "choice", "items": []})
        assert not r.success

    @pytest.mark.asyncio
    async def test_shuffle(self, tool):
        r = await tool.call({"action": "shuffle", "items": [1, 2, 3, 4, 5]})
        assert r.success

    @pytest.mark.asyncio
    async def test_dice(self, tool):
        r = await tool.call({"action": "dice", "count": 3, "sides": 6})
        assert r.success
        assert "3d6" in r.content

    @pytest.mark.asyncio
    async def test_uuid(self, tool):
        r = await tool.call({"action": "uuid"})
        assert r.success
        assert len(r.content.split(": ")[-1]) == 32

    @pytest.mark.asyncio
    async def test_password(self, tool):
        r = await tool.call({"action": "password", "length": 20})
        assert r.success
        assert "20" in r.content


# ============ HashTool ============


class TestHashTool:
    @pytest.fixture
    def tool(self):
        return HashTool()

    @pytest.mark.asyncio
    async def test_sha256(self, tool):
        r = await tool.call({"text": "hello", "algorithm": "sha256"})
        assert r.success
        assert "2cf24dba" in r.content

    @pytest.mark.asyncio
    async def test_md5(self, tool):
        r = await tool.call({"text": "hello", "algorithm": "md5"})
        assert r.success
        assert "5d41402a" in r.content

    @pytest.mark.asyncio
    async def test_sha1(self, tool):
        r = await tool.call({"text": "hello", "algorithm": "sha1"})
        assert r.success

    @pytest.mark.asyncio
    async def test_sha512(self, tool):
        r = await tool.call({"text": "hello", "algorithm": "sha512"})
        assert r.success

    @pytest.mark.asyncio
    async def test_invalid_algorithm(self, tool):
        r = await tool.call({"text": "hello", "algorithm": "invalid"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_empty_text(self, tool):
        r = await tool.call({"text": ""})
        assert r.success


# ============ Base64Tool ============


class TestBase64Tool:
    @pytest.fixture
    def tool(self):
        return Base64Tool()

    @pytest.mark.asyncio
    async def test_encode(self, tool):
        r = await tool.call({"action": "encode", "text": "Hello World"})
        assert r.success
        assert "SGVsbG8gV29ybGQ=" in r.content

    @pytest.mark.asyncio
    async def test_decode(self, tool):
        r = await tool.call({"action": "decode", "text": "SGVsbG8gV29ybGQ="})
        assert r.success
        assert "Hello World" in r.content

    @pytest.mark.asyncio
    async def test_roundtrip(self, tool):
        original = "测试中文 Test 123"
        enc = await tool.call({"action": "encode", "text": original})
        encoded_value = enc.content.split("\n")[1]
        dec = await tool.call({"action": "decode", "text": encoded_value})
        assert dec.success
        assert original in dec.content

    @pytest.mark.asyncio
    async def test_invalid_base64(self, tool):
        r = await tool.call({"action": "decode", "text": "!!!not-base64!!!"})
        assert not r.success

    @pytest.mark.asyncio
    async def test_unknown_action(self, tool):
        r = await tool.call({"action": "invalid", "text": "hello"})
        assert not r.success


# ============ QRCodeTool ============


class TestQRCodeTool:
    @pytest.fixture
    def tool(self):
        return QRCodeTool()

    @pytest.mark.asyncio
    async def test_generate(self, tool):
        r = await tool.call({"text": "https://github.com"})
        assert r.success
        assert "https://github.com" in r.content

    @pytest.mark.asyncio
    async def test_empty_text(self, tool):
        r = await tool.call({"text": ""})
        assert not r.success


# ============ TextSummaryTool ============


class TestTextSummaryTool:
    @pytest.fixture
    def tool(self):
        return TextSummaryTool()

    @pytest.mark.asyncio
    async def test_summary(self, tool):
        text = "这是第一句话，讲的是项目的总体目标和方向。" + "这是关于技术架构设计的详细描述段落。" * 10 + "最后总结一下整个项目的关键结论和下一步计划。"
        r = await tool.call({"text": text, "max_sentences": 3})
        assert r.success
        assert "摘要" in r.content or "句" in r.content

    @pytest.mark.asyncio
    async def test_short_text(self, tool):
        r = await tool.call({"text": "只有一句话"})
        assert r.success

    @pytest.mark.asyncio
    async def test_empty_text(self, tool):
        r = await tool.call({"text": ""})
        assert not r.success
