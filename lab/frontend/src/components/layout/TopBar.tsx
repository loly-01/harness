import { useEffect, useState } from 'react';
import { useStore } from '../../lib/store';
import { fetchHealth, HealthInfo } from '../../lib/api';

export function TopBar() {
  const status = useStore((s) => s.status);
  const model = useStore((s) => s.model);
  const tokens = useStore((s) => s.tokens);
  const [health, setHealth] = useState<HealthInfo | null>(null);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(console.error);
    const id = setInterval(() => {
      fetchHealth().then(setHealth).catch(() => {});
    }, 15000);
    return () => clearInterval(id);
  }, []);

  const statusLabel: Record<string, { dot: string; text: string }> = {
    idle: { dot: 'idle', text: '空闲' },
    thinking: { dot: 'info', text: '思考中' },
    streaming: { dot: 'info', text: '生成中' },
    done: { dot: 'ok', text: '就绪' },
    error: { dot: 'err', text: '错误' },
  };
  const s = statusLabel[status];

  return (
    <header className="glass border-b border-border-subtle h-12 flex items-center px-5 z-10 relative">
      {/* Logo */}
      <div className="flex items-center gap-2.5">
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-accent-primary to-accent-secondary flex items-center justify-center font-bold text-sm shadow-glow-soft">
          M
        </div>
        <div className="flex flex-col leading-tight">
          <span className="text-[15px] font-semibold text-fg-primary tracking-tight">MiniHarness</span>
          <span className="text-[10px] text-fg-tertiary uppercase tracking-wider">Agent Workbench</span>
        </div>
      </div>

      <div className="mx-5 h-6 w-px bg-border-subtle" />

      {/* Status */}
      <div className="flex items-center gap-2">
        <span className={`status-dot status-dot-${s.dot} ${status === 'thinking' || status === 'streaming' ? 'animate-breathe' : ''}`} />
        <span className="text-xs text-fg-secondary">{s.text}</span>
      </div>

      <div className="mx-4 h-6 w-px bg-border-subtle" />

      {/* Model */}
      <div className="flex items-center gap-1.5 text-xs text-fg-secondary">
        <span className="text-fg-tertiary">模型</span>
        <span className="font-mono text-fg-primary">{model}</span>
        {health?.fallback_enabled && (
          <span className="ml-2 px-1.5 py-0.5 rounded text-[10px] bg-status-ok/10 text-status-ok border border-status-ok/20">
            fallback ready
          </span>
        )}
      </div>

      <div className="flex-1" />

      {/* Tools / MCP stats */}
      {health && (
        <div className="flex items-center gap-3 text-xs text-fg-tertiary">
          <div className="flex items-center gap-1">
            <span>🔧</span>
            <span className="font-mono">{health.tool_count}</span>
            <span>tools</span>
          </div>
          {health.mcp_servers > 0 && (
            <div className="flex items-center gap-1">
              <span>🔌</span>
              <span className="font-mono">{health.mcp_servers}</span>
              <span className="font-mono">/</span>
              <span className="font-mono">{health.mcp_tools}</span>
              <span>MCP</span>
            </div>
          )}
        </div>
      )}

      <div className="mx-4 h-6 w-px bg-border-subtle" />

      {/* Tokens */}
      <div className="flex items-center gap-2 text-xs">
        <span className="text-fg-tertiary">tokens</span>
        <span className="font-mono text-fg-primary">
          {(tokens.prompt + tokens.completion).toLocaleString()}
        </span>
      </div>
    </header>
  );
}