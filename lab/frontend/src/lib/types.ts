/**
 * lib/types.ts - 事件类型（镜像后端 mini_harness/runtime/events.py）
 */

export type EventType =
  | 'agent_start'
  | 'turn_start'
  | 'tool_execute'
  | 'tool_result'
  | 'text_response'
  | 'turn_end'
  | 'agent_end'
  | 'error';

export interface BaseEvent {
  event_type: EventType;
  timestamp: string;
  metadata: Record<string, any>;
}

export interface AgentStartEvent extends BaseEvent {
  event_type: 'agent_start';
  metadata: {
    input_length: number;
    session_id: string;
    model: string;
  };
}

export interface TurnStartEvent extends BaseEvent {
  event_type: 'turn_start';
  metadata: { turn_number: number; session_id: string };
}

export interface TurnEndEvent extends BaseEvent {
  event_type: 'turn_end';
  metadata: { turn_number: number; has_tool_calls: boolean };
}

export interface TextResponseEvent extends BaseEvent {
  event_type: 'text_response';
  metadata: { text: string; turn: number };
}

export interface ToolExecuteEvent extends BaseEvent {
  event_type: 'tool_execute';
  metadata: {
    tool_name: string;
    tool_id: string;
    tool_arguments: Record<string, any>;
    turn: number;
  };
}

export interface ToolResultEvent extends BaseEvent {
  event_type: 'tool_result';
  metadata: {
    tool_id: string;
    tool_name: string;
    is_error: boolean;
    content: string;
    content_length: number;
    error_type: string | null;
    execution_time: number;
    turn: number;
  };
}

export interface AgentEndEvent extends BaseEvent {
  event_type: 'agent_end';
  metadata: {
    session_id: string;
    turn_count: number;
    tokens_prompt: number;
    tokens_completion: number;
    total_tokens: number;
  };
}

export interface ErrorEvent extends BaseEvent {
  event_type: 'error';
  metadata: { error: string; type?: string; turn?: number };
}

export type AnyEvent =
  | AgentStartEvent
  | TurnStartEvent
  | TurnEndEvent
  | TextResponseEvent
  | ToolExecuteEvent
  | ToolResultEvent
  | AgentEndEvent
  | ErrorEvent;

/* === 渲染侧类型 === */

export type AgentStatus = 'idle' | 'thinking' | 'streaming' | 'done' | 'error';

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;          // assistant: 累积文本；user: 输入内容
  toolCalls: ToolCallUI[];  // assistant 才会有
  timestamp: number;
  status?: 'streaming' | 'done' | 'error';
  tokens?: { prompt: number; completion: number };
}

export interface ToolCallUI {
  id: string;
  name: string;
  arguments: Record<string, any>;
  status: 'pending' | 'running' | 'success' | 'error';
  content?: string;
  errorType?: string | null;
  executionTime?: number;
}