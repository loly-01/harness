/**
 * lib/store.ts - Zustand state：消息 + 事件流 + token 统计 + 会话管理
 */

import { create } from 'zustand';
import type { Message, ToolCallUI, AgentStatus, AnyEvent } from './types';
import { fetchSessions, loadSession, deleteSession, type SessionSummary } from './api';

interface State {
  status: AgentStatus;
  messages: Message[];
  currentTurnToolCalls: ToolCallUI[];
  model: string;
  sessionId: string;
  tokens: { prompt: number; completion: number };
  isStreaming: boolean;
  lastError: string | null;
  sessions: SessionSummary[];
  sessionsLoading: boolean;

  // actions
  setStatus: (s: AgentStatus) => void;
  setModel: (m: string) => void;
  setSessionId: (id: string) => void;
  setLastError: (msg: string | null) => void;
  addUserMessage: (content: string) => string;
  startAssistantMessage: () => string;
  appendAssistantText: (id: string, text: string) => void;
  finalizeAssistantText: (id: string) => void;
  addOrUpdateToolCall: (id: string, name: string, args: any, status: ToolCallUI['status']) => void;
  completeToolCall: (id: string, content: string, isError: boolean, errorType: string | null, executionTime: number) => void;
  setTokens: (prompt: number, completion: number) => void;
  resetConversation: () => void;
  refreshSessions: () => Promise<void>;
  switchSession: (sessionId: string) => Promise<void>;
  deleteSession: (sessionId: string) => Promise<void>;
}

export const useStore = create<State>((set, get) => ({
  status: 'idle',
  messages: [],
  currentTurnToolCalls: [],
  model: 'MiniMax-M3',
  sessionId: '',
  tokens: { prompt: 0, completion: 0 },
  isStreaming: false,
  lastError: null,
  sessions: [],
  sessionsLoading: false,

  setStatus: (status) => set({ status, isStreaming: status === 'thinking' || status === 'streaming' }),
  setModel: (model) => set({ model }),
  setSessionId: (sessionId) => set({ sessionId }),
  setLastError: (lastError) => set({ lastError }),

  addUserMessage: (content) => {
    const msg: Message = {
      id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
      role: 'user',
      content,
      toolCalls: [],
      timestamp: Date.now(),
      status: 'done',
    };
    set((s) => ({ messages: [...s.messages, msg], currentTurnToolCalls: [] }));
    return msg.id;
  },

  startAssistantMessage: () => {
    const msg: Message = {
      id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
      role: 'assistant',
      content: '',
      toolCalls: [],
      timestamp: Date.now(),
      status: 'streaming',
    };
    set((s) => ({ messages: [...s.messages, msg], currentTurnToolCalls: [] }));
    return msg.id;
  },

  appendAssistantText: (id, text) => {
    set((s) => ({
      messages: s.messages.map((m) => (m.id === id ? { ...m, content: m.content + text } : m)),
    }));
  },

  finalizeAssistantText: (id) => {
    set((s) => ({
      messages: s.messages.map((m) => (m.id === id ? { ...m, status: 'done' } : m)),
    }));
  },

  addOrUpdateToolCall: (id, name, args, status) => {
    set((s) => {
      const tc: ToolCallUI = { id, name, arguments: args, status };
      const msg = s.messages[s.messages.length - 1];
      if (!msg || msg.role !== 'assistant') return s;

      const existing = msg.toolCalls.find((t) => t.id === id);
      let nextCalls;
      if (existing) {
        nextCalls = msg.toolCalls.map((t) =>
          (t.id === id ? { ...t, status, ...(args ? { arguments: args } : {}) } : t)
        );
      } else {
        nextCalls = [...msg.toolCalls, tc];
      }
      return {
        messages: s.messages.map((m) => (m.id === msg.id ? { ...m, toolCalls: nextCalls } : m)),
      };
    });
  },

  completeToolCall: (id, content, isError, errorType, executionTime) => {
    set((s) => {
      const msg = s.messages[s.messages.length - 1];
      if (!msg || msg.role !== 'assistant') return s;
      return {
        messages: s.messages.map((m) =>
          m.id === msg.id
            ? {
                ...m,
                toolCalls: m.toolCalls.map((t) =>
                  t.id === id
                    ? { ...t, status: isError ? 'error' : 'success', content, errorType, executionTime }
                    : t
                ),
              }
            : m
        ),
      };
    });
  },

  setTokens: (prompt, completion) => set({ tokens: { prompt, completion } }),

  resetConversation: () =>
    set({
      messages: [],
      currentTurnToolCalls: [],
      status: 'idle',
      tokens: { prompt: 0, completion: 0 },
      lastError: null,
      sessionId: '',
    }),

  refreshSessions: async () => {
    set({ sessionsLoading: true });
    try {
      const sessions = await fetchSessions();
      set({ sessions, sessionsLoading: false });
    } catch (e) {
      console.error('Failed to refresh sessions:', e);
      set({ sessions: [], sessionsLoading: false });
    }
  },

  switchSession: async (sessionId) => {
    try {
      const detail = await loadSession(sessionId);
      // 把后端 messages 转成前端 Message 类型（简化：按 role + content 重建）
      const messages: Message[] = [];
      for (const m of detail.messages) {
        if (m.role === 'system') continue;
        messages.push({
          id: `${m.role}_${messages.length}_${Date.now()}`,
          role: m.role,
          content: m.content || '',
          toolCalls: [],
          timestamp: Date.now(),
          status: 'done',
        });
      }
      set({
        messages,
        sessionId: detail.session_id,
        status: 'done',
        isStreaming: false,
        lastError: null,
      });
      // 刷新列表把当前会话顶到最前
      await get().refreshSessions();
    } catch (e) {
      console.error('Failed to switch session:', e);
      set({ lastError: `切换会话失败：${(e as Error).message}` });
    }
  },

  deleteSession: async (sessionId) => {
    try {
      await deleteSession(sessionId);
      // 如果删的是当前会话，重置
      if (get().sessionId === sessionId) {
        get().resetConversation();
      }
      await get().refreshSessions();
    } catch (e) {
      console.error('Failed to delete session:', e);
      set({ lastError: `删除会话失败：${(e as Error).message}` });
    }
  },
}));

/**
 * 把 SSE event 分发到 store actions
 */
export function dispatchEvent(event: AnyEvent, actions: ReturnType<typeof useStore.getState>) {
  switch (event.event_type) {
    case 'agent_start':
      actions.setSessionId(event.metadata.session_id);
      actions.setModel(event.metadata.model);
      actions.startAssistantMessage();
      actions.setStatus('thinking');
      break;
    case 'turn_start':
      actions.setStatus('thinking');
      break;
    case 'text_response': {
      const msgs = actions.messages;
      const lastMsg = msgs[msgs.length - 1];
      if (lastMsg && lastMsg.role === 'assistant' && lastMsg.status === 'streaming') {
        actions.appendAssistantText(lastMsg.id, event.metadata.text);
      }
      actions.setStatus('streaming');
      break;
    }
    case 'tool_execute':
      actions.addOrUpdateToolCall(
        event.metadata.tool_id,
        event.metadata.tool_name,
        event.metadata.tool_arguments,
        'running'
      );
      break;
    case 'tool_result':
      actions.completeToolCall(
        event.metadata.tool_id,
        event.metadata.content,
        event.metadata.is_error,
        event.metadata.error_type,
        event.metadata.execution_time
      );
      break;
    case 'turn_end':
      // 等下一轮或 agent_end
      break;
    case 'agent_end':
      actions.setTokens(event.metadata.tokens_prompt, event.metadata.tokens_completion);
      {
        const msgs = actions.messages;
        const lastMsg = msgs[msgs.length - 1];
        if (lastMsg && lastMsg.role === 'assistant') {
          actions.finalizeAssistantText(lastMsg.id);
        }
      }
      actions.setStatus('done');
      break;
    case 'error':
      actions.setStatus('error');
      actions.setLastError(`SSE error: ${event.metadata.error}`);
      break;
  }
}