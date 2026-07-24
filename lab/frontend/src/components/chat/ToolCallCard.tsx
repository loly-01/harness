import { useState } from 'react';
import type { ToolCallUI } from '../../lib/types';

const STATUS_MAP: Record<ToolCallUI['status'], { dot: string; label: string }> = {
  pending: { dot: 'idle', label: '待执行' },
  running: { dot: 'info', label: '执行中' },
  success: { dot: 'ok', label: '成功' },
  error: { dot: 'err', label: '失败' },
};

const ICON_MAP: Record<string, string> = {
  calculator: '🧮',
  datetime: '📅',
  gaode_map: '🗺️',
  flight_search: '✈️',
  translate: '🌐',
  web_search: '🔍',
  web_fetch: '🌍',
  memo: '📝',
  todo: '✅',
  random: '🎲',
  unit_convert: '📏',
  hash: '🔐',
  qrcode: '🎫',
  base64: '🔣',
  file_read: '📄',
  file_write: '✍️',
  text_summary: '📃',
  life_service: '🎫',
  delegate_task: '🧩',
};

export function ToolCallCard({ tc }: { tc: ToolCallUI }) {
  const [expanded, setExpanded] = useState(false);
  const s = STATUS_MAP[tc.status];
  const icon = ICON_MAP[tc.name] || '🔧';

  const argStr = JSON.stringify(tc.arguments, null, 2);
  const truncated = tc.content && tc.content.length > 400;
  const displayContent = expanded || !truncated ? tc.content : tc.content?.slice(0, 400) + '\n... [truncated]';

  return (
    <div
      className="glass rounded-lg overflow-hidden animate-tool-in border border-border-subtle"
      style={{
        borderLeftWidth: 3,
        borderLeftColor:
          tc.status === 'success' ? '#10B981' :
          tc.status === 'error' ? '#EF4444' :
          tc.status === 'running' ? '#3B82F6' :
          'rgba(255,255,255,0.16)',
      }}
    >
      {/* Header */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full px-3 py-2 flex items-center gap-2.5 hover:bg-white/[0.03] transition-colors text-left"
      >
        <span className="text-base">{icon}</span>
        <span className="font-mono text-[13px] text-fg-primary flex-1 truncate">{tc.name}</span>
        <span className={`status-dot status-dot-${s.dot} ${tc.status === 'running' ? 'animate-breathe' : ''}`} />
        <span className="text-[11px] text-fg-tertiary">{s.label}</span>
        {tc.executionTime !== undefined && (
          <span className="text-[10px] text-fg-tertiary font-mono ml-1">{Math.round(tc.executionTime * 1000)}ms</span>
        )}
        <span className={`text-fg-tertiary text-xs transition-transform ${expanded ? 'rotate-90' : ''}`}>›</span>
      </button>

      {/* Expanded content */}
      {expanded && (
        <div className="border-t border-border-subtle px-3 py-2 space-y-2 animate-fade-in">
          <div>
            <div className="text-[10px] text-fg-tertiary uppercase mb-1">Arguments</div>
            <pre className="text-[11px] font-mono bg-black/40 rounded px-2 py-1.5 overflow-x-auto text-fg-secondary">
              {argStr}
            </pre>
          </div>
          {tc.content && (
            <div>
              <div className="text-[10px] text-fg-tertiary uppercase mb-1 flex items-center justify-between">
                <span>Output</span>
                {truncated && (
                  <button
                    onClick={(e) => { e.stopPropagation(); setExpanded(true); }}
                    className="text-accent-primary normal-case"
                  >
                    展开全部
                  </button>
                )}
              </div>
              <pre className="text-[11px] font-mono bg-black/40 rounded px-2 py-1.5 overflow-x-auto text-fg-secondary max-h-48 overflow-y-auto whitespace-pre-wrap">
                {displayContent}
              </pre>
            </div>
          )}
          {tc.errorType && (
            <div className="text-[11px] text-status-err">错误类型：{tc.errorType}</div>
          )}
        </div>
      )}
    </div>
  );
}