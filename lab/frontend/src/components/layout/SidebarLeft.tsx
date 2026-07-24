/**
 * SidebarLeft - 左侧导航栏（新对话 + 会话历史）
 */

import { useEffect } from 'react';
import { useStore } from '../../lib/store';

export function SidebarLeft() {
  const sessions = useStore((s) => s.sessions);
  const sessionsLoading = useStore((s) => s.sessionsLoading);
  const currentSessionId = useStore((s) => s.sessionId);
  const status = useStore((s) => s.status);
  const isStreaming = useStore((s) => s.isStreaming);
  const refreshSessions = useStore((s) => s.refreshSessions);
  const switchSession = useStore((s) => s.switchSession);
  const deleteSession = useStore((s) => s.deleteSession);
  const resetConversation = useStore((s) => s.resetConversation);

  // 组件挂载时刷新会话列表
  useEffect(() => {
    refreshSessions();
  }, [refreshSessions]);

  // SSE 完成后也刷新（新会话会出现在顶部）
  useEffect(() => {
    if (status === 'done' || status === 'error') {
      refreshSessions();
    }
  }, [status, refreshSessions]);

  const handleNewChat = () => {
    if (isStreaming) return;
    resetConversation();
  };

  const formatTime = (isoString: string): string => {
    try {
      const date = new Date(isoString);
      const now = new Date();
      const diffMs = now.getTime() - date.getTime();
      const diffMin = Math.floor(diffMs / 60000);

      if (diffMin < 1) return '刚刚';
      if (diffMin < 60) return `${diffMin}分钟前`;
      const diffH = Math.floor(diffMin / 60);
      if (diffH < 24) return `${diffH}小时前`;
      const diffD = Math.floor(diffH / 24);
      if (diffD < 7) return `${diffD}天前`;
      return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
    } catch {
      return '';
    }
  };

  return (
    <aside className="glass flex w-64 shrink-0 flex-col border-r border-border-subtle">
      {/* 新对话按钮 */}
      <div className="p-3">
        <button
          onClick={handleNewChat}
          disabled={isStreaming}
          className="flex w-full items-center gap-2 rounded-xl bg-accent-primary px-4 py-2.5 text-sm font-medium text-white shadow-glow transition-all hover:bg-accent-secondary disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span className="text-lg">+</span>
          <span>新对话</span>
        </button>
      </div>

      {/* 会话列表 */}
      <div className="flex-1 overflow-y-auto px-3 pb-3">
        <h2 className="mb-2 px-2 text-xs font-semibold uppercase tracking-wider text-fg-tertiary">
          会话历史
        </h2>

        {sessionsLoading && sessions.length === 0 ? (
          <div className="px-2 py-4 text-center text-xs text-fg-tertiary">加载中...</div>
        ) : sessions.length === 0 ? (
          <div className="px-2 py-4 text-center text-xs text-fg-tertiary">
            暂无会话
            <br />
            发送第一条消息开始对话
          </div>
        ) : (
          <div className="space-y-1">
            {sessions.map((session) => {
              const isActive = session.session_id === currentSessionId;
              return (
                <div
                  key={session.session_id}
                  className={`group relative cursor-pointer rounded-lg px-3 py-2.5 transition-all ${
                    isActive
                      ? 'bg-bg-elevated border border-border-hover'
                      : 'hover:bg-bg-surface'
                  }`}
                  onClick={() => !isStreaming && switchSession(session.session_id)}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium text-fg-primary">
                        {session.title}
                      </div>
                      <div className="mt-0.5 flex items-center gap-2 text-xs text-fg-tertiary">
                        <span>{formatTime(session.updated_at)}</span>
                        <span>·</span>
                        <span>{session.message_count}条消息</span>
                      </div>
                    </div>

                    {/* 删除按钮（hover 显示） */}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        if (!isStreaming && confirm('确定删除此会话？')) {
                          deleteSession(session.session_id);
                        }
                      }}
                      className="shrink-0 rounded p-1 text-fg-tertiary opacity-0 transition-opacity hover:bg-bg-primary hover:text-status-err group-hover:opacity-100"
                      title="删除会话"
                    >
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2" />
                      </svg>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 底部信息 */}
      <div className="border-t border-border-subtle p-3 text-xs text-fg-tertiary">
        <div className="flex items-center justify-between">
          <span>MiniHarness Web</span>
          <span>v0.1.0</span>
        </div>
      </div>
    </aside>
  );
}
