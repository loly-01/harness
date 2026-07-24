# MiniHarness Web Backend

FastAPI + SSE 后端，把 `examples/simple_agent.py` 的 agent 能力包装成 Server-Sent Events 流。

## 启动

```bash
# 装依赖（项目根或任意位置都行）
pip install -r requirements.txt

# 启动（默认 8000 端口）
uvicorn server:app --reload --port 8000
```

## Endpoints

### `GET /api/health`
健康检查。

### `POST /api/chat`
触发一轮对话，返回 SSE 流。

**请求**：
```json
{ "user_message": "查今天日期" }
```

**响应（SSE）**：
```
event: agent_start
data: {"event_type":"agent_start","timestamp":"...","metadata":{...}}

event: text_response
data: {"event_type":"text_response","metadata":{"text_preview":"..."}}

event: tool_execute
data: {"event_type":"tool_execute","metadata":{"tool_name":"datetime","tool_id":"..."}}

event: tool_result
data: {"event_type":"tool_result","metadata":{"tool_id":"...","is_error":false,"content_length":125}}

event: agent_end
data: {"event_type":"agent_end","metadata":{"session_id":"...","turn_count":1}}
```

## 复用现有能力

- `simple_agent.Agent` / `LLMClient` / `ToolRegistry` / `MemoryBridge`
- `mini_harness.runtime.events` 事件类型
- `mini_harness.runtime.models` 数据模型

## 测试

```bash
# 验证 SSE 流
curl -N -X POST http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"user_message":"查今天日期"}'
```