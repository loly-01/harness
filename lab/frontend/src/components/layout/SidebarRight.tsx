import { useStore } from '../../lib/store';
import { useHealth } from '../../lib/hooks';

export function SidebarRight() {
  const status = useStore((s) => s.status);
  const tokens = useStore((s) => s.tokens);
  const messages = useStore((s) => s.messages);
  const sessionId = useStore((s) => s.sessionId);
  const health = useHealth();

  const totalToolCalls = messages.reduce((sum, m) => sum + m.toolCalls.length, 0);
  const completedToolCalls = messages.reduce(
    (sum, m) => sum + m.toolCalls.filter((t) => t.status === 'success' || t.status === 'error').length,
    0
  );
  const toolStats = messages
    .flatMap((m) => m.toolCalls)
    .reduce<Record<string, number>>((acc, t) => {
      acc[t.name] = (acc[t.name] || 0) + 1;
      return acc;
    }, {});
  const topTools = Object.entries(toolStats).sort((a, b) => b[1] - a[1]).slice(0, 5);

  return (
    <aside className="glass border-l border-border-subtle w-80 flex flex-col py-4 z-10 relative overflow-y-auto">
      {/* Context status card */}
      <div className="px-4 mb-4">
        <div className="text-[10px] uppercase tracking-wider text-fg-tertiary px-1 mb-2">当前状态</div>
        <div className="glass-elevated rounded-xl p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-xs text-fg-tertiary">Session</span>
            <span className="font-mono text-xs text-fg-secondary">{sessionId || '—'}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-xs text-fg-tertiary">Turn</span>
            <span className="font-mono text-xs text-fg-primary">
              {messages.filter((m) => m.role === 'assistant').length}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-xs text-fg-tertiary">Status</span>
            <span className="text-xs flex items-center gap-1.5">
              <span className={`status-dot status-dot-${
                status === 'thinking' || status === 'streaming' ? 'info' :
                status === 'error' ? 'err' : 'ok'
              } ${status === 'thinking' || status === 'streaming' ? 'animate-breathe' : ''}`} />
              <span className="text-fg-primary">{status}</span>
            </span>
          </div>
          <div className="pt-2 mt-2 border-t border-border-subtle">
            <div className="flex items-center justify-between text-xs">
              <span className="text-fg-tertiary">Tokens</span>
              <span className="font-mono text-fg-primary">
                {(tokens.prompt + tokens.completion).toLocaleString()}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs mt-1">
              <span className="text-fg-tertiary">prompt / completion</span>
              <span className="font-mono text-fg-secondary">
                {tokens.prompt.toLocaleString()} / {tokens.completion.toLocaleString()}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Tools used this session */}
      <div className="px-4 mb-4">
        <div className="text-[10px] uppercase tracking-wider text-fg-tertiary px-1 mb-2">工具调用</div>
        <div className="glass-elevated rounded-xl p-4 space-y-2">
          <div className="flex items-baseline justify-between">
            <span className="text-xs text-fg-tertiary">总数</span>
            <span className="text-xl font-semibold font-mono text-fg-primary">{totalToolCalls}</span>
          </div>
          <div className="flex items-baseline justify-between text-xs">
            <span className="text-fg-tertiary">已完成</span>
            <span className="font-mono text-status-ok">{completedToolCalls}</span>
          </div>
          {topTools.length > 0 && (
            <div className="pt-2 mt-2 border-t border-border-subtle space-y-1.5">
              <div className="text-[10px] text-fg-tertiary uppercase">Top tools</div>
              {topTools.map(([name, count]) => (
                <div key={name} className="flex items-center gap-2 text-xs">
                  <span className="font-mono text-fg-secondary flex-1 truncate">{name}</span>
                  <span className="font-mono text-fg-primary">×{count}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Memory status (V2 placeholder) */}
      <div className="px-4 mb-4">
        <div className="text-[10px] uppercase tracking-wider text-fg-tertiary px-1 mb-2">长期记忆</div>
        <div className="glass-elevated rounded-xl p-4 text-xs text-fg-secondary">
          <div className="flex items-center justify-between">
            <span>User profile</span>
            <span className="font-mono text-fg-tertiary">3</span>
          </div>
          <div className="flex items-center justify-between mt-1">
            <span>Project</span>
            <span className="font-mono text-fg-tertiary">1</span>
          </div>
          <div className="flex items-center justify-between mt-1">
            <span>Episodic</span>
            <span className="font-mono text-fg-tertiary">0</span>
          </div>
          <div className="text-[10px] text-fg-tertiary mt-2 italic">
            V2 接入后将自动展示 consolidation 摘要
          </div>
        </div>
      </div>

      {/* Backend info */}
      {health && (
        <div className="px-4 mt-auto">
          <div className="text-[10px] uppercase tracking-wider text-fg-tertiary px-1 mb-2">Backend</div>
          <div className="glass-elevated rounded-xl p-3 text-xs space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-fg-tertiary">Model</span>
              <span className="font-mono text-fg-secondary">{health.model}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-fg-tertiary">Tools</span>
              <span className="font-mono text-fg-secondary">{health.tool_count}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-fg-tertiary">Fallback</span>
              <span className={health.fallback_enabled ? 'text-status-ok' : 'text-fg-tertiary'}>
                {health.fallback_enabled ? '✓ ready' : '—'}
              </span>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}