import type { Message } from '../../lib/types';

export function UserMessage({ message }: { message: Message }) {
  return (
    <div className="flex justify-end animate-fade-in">
      <div className="max-w-[80%]">
        <div className="glass-elevated rounded-2xl rounded-br-md px-4 py-2.5">
          <p className="text-[15px] text-fg-primary whitespace-pre-wrap leading-relaxed">{message.content}</p>
        </div>
        <div className="text-[10px] text-fg-tertiary text-right mt-1 px-1">
          {new Date(message.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}
        </div>
      </div>
    </div>
  );
}