import type { Message } from '../../lib/types';
import { ToolCallCard } from './ToolCallCard';

function renderMarkdown(text: string): string {
  // 极简 markdown 渲染（足够覆盖常见用法：粗体、斜体、行内代码、代码块、列表、标题、引用、表格）
  // 用 div + pre 替代 dangerouslySetInnerHTML 是更安全的选择——这里用受控方式简单转义 + 替换
  let html = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  // 代码块
  html = html.replace(/```([\s\S]*?)```/g, (_, code) =>
    `<pre><code>${code.trim()}</code></pre>`
  );

  // 行内代码
  html = html.replace(/`([^`\n]+)`/g, '<code>$1</code>');

  // 标题
  html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>')
             .replace(/^## (.+)$/gm, '<h2>$1</h2>')
             .replace(/^# (.+)$/gm, '<h1>$1</h1>');

  // 引用
  html = html.replace(/^> (.+)$/gm, '<blockquote>$1</blockquote>');

  // 表格（极简）
  html = html.replace(/((?:\|[^\n]+\|\n)+)/g, (block) => {
    const rows = block.trim().split('\n');
    if (rows.length < 2) return block;
    const head = rows[0].split('|').filter(Boolean);
    const sep = rows[1].split('|').filter(Boolean);
    if (sep.some((s) => !/^[-:]+$/.test(s.trim()))) return block;
    const body = rows.slice(2);
    let t = '<table><thead><tr>';
    head.forEach((h) => (t += `<th>${h.trim()}</th>`));
    t += '</tr></thead><tbody>';
    body.forEach((r) => {
      t += '<tr>';
      r.split('|').filter(Boolean).forEach((c) => (t += `<td>${c.trim()}</td>`));
      t += '</tr>';
    });
    return t + '</tbody></table>';
  });

  // 粗体 / 斜体
  html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
             .replace(/\*([^*\n]+)\*/g, '<em>$1</em>');

  // 列表（简化：连续行- 开头 视为 ul）
  html = html.replace(/(?:^|\n)((?:[-*] .+\n?)+)/g, (m, block) => {
    const items = block.trim().split('\n').map((l: string) => `<li>${l.replace(/^[-*] /, '')}</li>`).join('');
    return `\n<ul>${items}</ul>`;
  });
  html = html.replace(/(?:^|\n)((?:\d+\. .+\n?)+)/g, (m, block) => {
    const items = block.trim().split('\n').map((l: string) => `<li>${l.replace(/^\d+\. /, '')}</li>`).join('');
    return `\n<ol>${items}</ol>`;
  });

  // 段落
  html = html.split(/\n\n+/).map((p) => {
    if (/^<(h\d|ul|ol|pre|blockquote|table)/.test(p.trim())) return p;
    return `<p>${p.replace(/\n/g, '<br/>')}</p>`;
  }).join('\n');

  return html;
}

export function AssistantMessage({ message }: { message: Message }) {
  const isStreaming = message.status === 'streaming';
  const hasText = message.content.trim().length > 0;

  return (
    <div className="flex justify-start animate-fade-in">
      <div className="max-w-[85%] min-w-0 flex-1">
        {/* Avatar + name */}
        <div className="flex items-center gap-2 mb-1.5">
          <div className="w-6 h-6 rounded-md bg-gradient-to-br from-accent-primary to-accent-secondary flex items-center justify-center font-bold text-[10px] shadow-glow-soft">
            M
          </div>
          <span className="text-xs text-fg-secondary font-medium">MiniHarness</span>
          {isStreaming && (
            <span className="text-[10px] text-accent-primary flex items-center gap-1">
              <span className="w-1 h-1 rounded-full bg-accent-primary animate-breathe" />
              streaming
            </span>
          )}
        </div>

        {/* Tool calls (always before text in display order) */}
        {message.toolCalls.length > 0 && (
          <div className="space-y-1.5 mb-2">
            {message.toolCalls.map((tc) => (
              <ToolCallCard key={tc.id} tc={tc} />
            ))}
          </div>
        )}

        {/* Text content */}
        {hasText && (
          <div className="prose-chat">
            <div
              dangerouslySetInnerHTML={{ __html: renderMarkdown(message.content) }}
            />
            {isStreaming && <span className="typing-cursor" />}
          </div>
        )}

        {/* Footer */}
        {!isStreaming && (
          <div className="flex items-center gap-2 mt-2">
            <button className="text-[10px] text-fg-tertiary hover:text-fg-primary transition-colors">
              👍
            </button>
            <button className="text-[10px] text-fg-tertiary hover:text-fg-primary transition-colors">
              👎
            </button>
            <button className="text-[10px] text-fg-tertiary hover:text-fg-primary transition-colors">
              📋 复制
            </button>
            <button className="text-[10px] text-fg-tertiary hover:text-fg-primary transition-colors">
              🔄 重新生成
            </button>
            {message.tokens && (
              <span className="text-[10px] text-fg-tertiary font-mono ml-auto">
                {message.tokens.prompt}+{message.tokens.completion} tokens
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}