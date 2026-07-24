/**
 * lib/api.ts - SSE 客户端（使用浏览器原生 EventSource）
 *
 * 关键洞察：
 *   之前用 fetch + reader.read() / r.text() 都会卡死，因为 SSE 流永远不关闭。
 *   EventSource 是浏览器原生 SSE API，每个 event 到达立刻回调，无需等流结束。
 *
 *   EventSource 只支持 GET → 后端加 /api/chat/stream?user_message=xxx
 *   与 POST /api/chat 返回完全相同的 SSE 事件流，区别只在 HTTP method。
 */

import type { AnyEvent, AgentStatus } from './types';

export interface HealthInfo {
  status: string;
  model: string;
  tool_count: number;
  mcp_servers: number;
  mcp_tools: number;
  fallback_enabled: boolean;
}

const API_BASE = 'http://127.0.0.1:8004';

export async function fetchHealth(): Promise<HealthInfo> {
  const r = await fetch(`${API_BASE}/api/health`);
  if (!r.ok) throw new Error(`Health check failed: ${r.status}`);
  return r.json();
}

// ====== Session management ======

export interface SessionSummary {
  session_id: string;
  title: string;
  message_count: number;
  updated_at: string;
}

export interface SessionDetail {
  session_id: string;
  title: string;
  messages: any[];
  created_at: string | null;
  updated_at: string | null;
}

export async function fetchSessions(): Promise<SessionSummary[]> {
  const r = await fetch(`${API_BASE}/api/sessions`);
  if (!r.ok) throw new Error(`Failed to fetch sessions: ${r.status}`);
  return r.json();
}

export async function loadSession(sessionId: string): Promise<SessionDetail> {
  const r = await fetch(`${API_BASE}/api/sessions/${encodeURIComponent(sessionId)}`);
  if (!r.ok) throw new Error(`Failed to load session: ${r.status}`);
  return r.json();
}

export async function deleteSession(sessionId: string): Promise<void> {
  const r = await fetch(`${API_BASE}/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
  if (!r.ok) throw new Error(`Failed to delete session: ${r.status}`);
}

export type StreamHandlers = {
  onEvent: (event: AnyEvent) => void;
  onStatus: (status: AgentStatus) => void;
  onError: (error: Error) => void;
  onDone: () => void;
};

/**
 * 用 EventSource（浏览器原生 SSE）订阅 chat 流
 *
 * 为什么选 EventSource：
 *   - 浏览器专为 SSE 设计，稳定了 10+ 年
 *   - 每个 event 到达立刻回调，无需等流关闭
 *   - 自动处理 reconnect（但我们这里每个 chat 用完就 close）
 *   - 完全绕开 fetch + reader.read() 的所有 chunked-encoding 坑
 */
export async function streamChat(
  userMessage: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
  imageBase64?: string
): Promise<void> {
  console.log('[SSE] → chat:', userMessage, imageBase64 ? '(with image)' : '');

  handlers.onStatus('thinking');

  let eventCount = 0;
  let source: EventSource | null = null;

  // 有图片时用 POST + fetch stream（EventSource 不支持 POST）
  if (imageBase64) {
    try {
      const resp = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_message: userMessage,
          image_base64: imageBase64,
        }),
        signal,
      });

      if (!resp.ok || !resp.body) {
        throw new Error(`POST /api/chat failed: ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split('\n\n');
        buffer = chunks.pop() || '';

        for (const chunk of chunks) {
          const lines = chunk.split('\n');
          const dataLine = lines.find(l => l.startsWith('data: '));
          if (!dataLine) continue;

          try {
            const event = JSON.parse(dataLine.slice(6)) as AnyEvent;
            eventCount++;
            if (eventCount <= 3 || eventCount % 5 === 0) {
              const preview = (event.metadata as any).tool_name
                || (event.metadata as any).text?.slice(0, 40)
                || '';
              console.log('[SSE] event', eventCount, event.event_type, preview);
            }
            handlers.onEvent(event);

            if (event.event_type === 'agent_end') {
              console.log('[SSE] stream end (POST), total events:', eventCount);
              handlers.onStatus('done');
              handlers.onDone();
              return;
            }
          } catch (parseErr) {
            console.warn('[SSE] parse fail:', parseErr, dataLine);
          }
        }
      }

      handlers.onStatus('done');
      handlers.onDone();
    } catch (err) {
      console.error('[SSE] POST error:', err);
      handlers.onStatus('error');
      handlers.onError(err instanceof Error ? err : new Error(String(err)));
    }
    return;
  }

  // 无图片时用 EventSource（GET，更高效）
  const url = `${API_BASE}/api/chat/stream?user_message=${encodeURIComponent(userMessage)}`;

  // EventSource 构造（同步，立即返回）
  source = new EventSource(url);

  // Abort 支持（用户取消）
  if (signal) {
    signal.addEventListener('abort', () => {
      console.log('[SSE] aborted by signal');
      source?.close();
      handlers.onStatus('idle');
    });
  }

  // onopen：连接建立
  source.onopen = () => {
    console.log('[SSE] connection opened');
  };

  // onerror：连接失败
  source.onerror = (err) => {
    console.error('[SSE] error:', err);
    source?.close();
    const error = new Error('SSE connection error');
    handlers.onStatus('error');
    handlers.onError(error);
  };

  // 监听任意 event type（后端用 event.event_type.value 区分）
  const eventTypes = [
    'agent_start',
    'turn_start',
    'tool_execute',
    'tool_result',
    'text_response',
    'turn_end',
    'agent_end',
    'error',
  ];

  eventTypes.forEach((eventType) => {
    source!.addEventListener(eventType, (e) => {
      try {
        const event = JSON.parse((e as MessageEvent).data) as AnyEvent;
        eventCount++;
        if (eventCount <= 3 || eventCount % 5 === 0) {
          const preview = (event.metadata as any).tool_name
            || (event.metadata as any).text?.slice(0, 40)
            || '';
          console.log('[SSE] event', eventCount, event.event_type, preview);
        }
        handlers.onEvent(event);

        // agent_end 后关闭连接（避免 EventSource 自动 reconnect）
        if (event.event_type === 'agent_end') {
          source?.close();
          console.log('[SSE] stream end, total events:', eventCount);
          handlers.onStatus('done');
          handlers.onDone();
        }
      } catch (parseErr) {
        console.warn('[SSE] parse fail:', parseErr, (e as MessageEvent).data);
      }
    });
  });

  // 默认 onmessage 兜底（后端 event 字段没设置时）
  source.onmessage = (e) => {
    console.warn('[SSE] message (no event name):', e.data);
  };
}

/**
 * 上传图片到后端，返回 base64 字符串
 */
export async function uploadImage(file: File): Promise<string> {
  const formData = new FormData();
  formData.append('file', file);

  const resp = await fetch(`${API_BASE}/api/upload_image`, {
    method: 'POST',
    body: formData,
  });

  if (!resp.ok) {
    const errData = await resp.json().catch(() => ({}));
    throw new Error(errData.detail || `Upload failed: ${resp.status}`);
  }

  const data = await resp.json();
  return data.image_base64;
}