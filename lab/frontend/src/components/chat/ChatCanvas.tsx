import { useEffect, useRef, useState } from 'react';
import { useStore, dispatchEvent } from '../../lib/store';
import { streamChat, uploadImage } from '../../lib/api';
import { UserMessage } from './UserMessage';
import { AssistantMessage } from './AssistantMessage';
import { ThinkingIndicator } from './ThinkingIndicator';

const PLACEHOLDERS = [
  '问点什么...',
  '查明天北京到上海的航班...',
  '帮我把 README.md 总结成 5 个要点...',
  '东京明天的天气怎么样...',
  '算一下 2 的 32 次方...',
];

export function ChatCanvas() {
  const messages = useStore((s) => s.messages);
  const status = useStore((s) => s.status);
  const lastError = useStore((s) => s.lastError);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, status]);

  const showThinking = (status === 'thinking' || status === 'streaming') && messages[messages.length - 1]?.role === 'assistant' && !messages[messages.length - 1]?.content;

  const isEmpty = messages.length === 0;

  return (
    <main className="flex-1 relative z-10 overflow-hidden flex flex-col min-h-0">
      {/* 错误 banner — 任何 fetch / SSE 错误都会立刻显示在这里 */}
      {lastError && (
        <div className="flex-shrink-0 bg-red-500/10 border-b border-red-500/30 px-6 py-2.5 flex items-center gap-3">
          <span className="text-red-400 text-base">⚠️</span>
          <div className="flex-1 min-w-0">
            <div className="text-xs text-red-300 font-semibold">请求失败</div>
            <div className="text-xs text-red-400/80 font-mono truncate" title={lastError}>{lastError}</div>
          </div>
          <button
            onClick={() => useStore.getState().setLastError(null)}
            className="text-red-400 hover:text-red-200 text-lg px-2"
            title="关闭"
          >
            ✕
          </button>
        </div>
      )}
      {/* Empty state */}
      {isEmpty && (
        <div className="flex-1 flex flex-col items-center justify-center px-8 text-center">
          <div className="breathe-glow relative mb-6">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-accent-primary via-accent-secondary to-accent-tertiary flex items-center justify-center font-bold text-2xl shadow-glow">
              M
            </div>
          </div>
          <h1 className="text-3xl font-semibold mb-2 text-gradient">MiniHarness</h1>
          <p className="text-sm text-fg-tertiary mb-8 max-w-md">
            一个 AI Native 的 agent 工作台。把 LLM 思考、工具调用、sub-agent 派发，
            以前所未有的清晰度呈现给你。
          </p>
          <div className="grid grid-cols-2 gap-2 max-w-2xl w-full">
            {[
              { icon: '✈️', title: '查航班', desc: '北京到成都，明天' },
              { icon: '🌤️', title: '查天气', desc: '东京下周的天气' },
              { icon: '🧮', title: '算一下', desc: '365 × 24 × 60' },
              { icon: '🌐', title: '翻译', desc: '"Hello World" 三语' },
            ].map((s, i) => (
              <button
                key={i}
                onClick={() => useStore.getState().addUserMessage(s.desc)}
                className="hover-glow glass rounded-xl p-3 text-left border border-border-subtle hover:border-border-hover"
              >
                <div className="text-xl mb-1">{s.icon}</div>
                <div className="text-sm text-fg-primary font-medium">{s.title}</div>
                <div className="text-xs text-fg-tertiary mt-0.5">{s.desc}</div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Messages */}
      {!isEmpty && (
        <div ref={scrollRef} className="flex-1 min-h-0 overflow-y-auto px-6 py-8">
          <div className="max-w-3xl mx-auto space-y-6">
            {messages.map((m) =>
              m.role === 'user' ? (
                <UserMessage key={m.id} message={m} />
              ) : (
                <AssistantMessage key={m.id} message={m} />
              )
            )}
            {showThinking && (
              <div className="flex justify-start">
                <div className="max-w-[85%] min-w-0 flex-1 pl-8">
                  <ThinkingIndicator />
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Message input - flex-shrink-0 保证不被压缩 */}
      <div className="flex-shrink-0">
        <MessageInput />
      </div>
    </main>
  );
}

function MessageInput() {
  const messages = useStore((s) => s.messages);
  const status = useStore((s) => s.status);
  const isStreaming = status === 'thinking' || status === 'streaming';
  const textRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState('');
  const [placeholderIdx, setPlaceholderIdx] = useState(0);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (isStreaming) return;
    const id = setInterval(() => {
      setPlaceholderIdx((i) => (i + 1) % PLACEHOLDERS.length);
    }, 4000);
    return () => clearInterval(id);
  }, [isStreaming]);

  useEffect(() => {
    const el = textRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
  }, [value]);

  const handleImageSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // 预览
    const reader = new FileReader();
    reader.onload = (ev) => setImagePreview(ev.target?.result as string);
    reader.readAsDataURL(file);

    // 上传到后端获取 base64
    setUploading(true);
    try {
      const b64 = await uploadImage(file);
      setImageBase64(b64);
    } catch (err) {
      console.error('Image upload failed:', err);
      useStore.getState().setLastError(`图片上传失败: ${err instanceof Error ? err.message : String(err)}`);
      setImagePreview(null);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const clearImage = () => {
    setImagePreview(null);
    setImageBase64(null);
  };

  const send = async () => {
    const text = value.trim();
    const hasImage = !!imageBase64;
    if ((!text && !hasImage) || isStreaming || uploading) return;

    const sendText = text || (hasImage ? '请描述这张图片' : '');
    const sendImage = imageBase64;
    setValue('');
    clearImage();
    useStore.getState().setLastError(null);
    useStore.getState().addUserMessage(sendText + (sendImage ? ' [📷]' : ''));
    try {
      await streamChat(sendText, {
        onEvent: (e) => dispatchEvent(e, useStore.getState()),
        onStatus: (s) => useStore.getState().setStatus(s),
        onError: (err) => {
          console.error('[send] stream error:', err);
          const msg = err instanceof Error ? `${err.name}: ${err.message}` : String(err);
          useStore.getState().setLastError(msg);
        },
        onDone: () => {},
      }, undefined, sendImage ?? undefined);
    } catch (err) {
      console.error('[send] caught:', err);
      const msg = err instanceof Error ? `${err.name}: ${err.message}` : String(err);
      useStore.getState().setLastError(msg);
    }
  };

  return (
    <div className="border-t border-border-subtle bg-bg-primary/40 backdrop-blur px-6 py-4">
      <div className="max-w-3xl mx-auto">
        <div className="glass-elevated rounded-2xl border border-border-subtle focus-within:border-accent-primary/50 transition-colors">
          {/* 图片预览 */}
          {imagePreview && (
            <div className="px-4 pt-3">
              <div className="relative inline-block">
                <img
                  src={imagePreview}
                  alt="预览"
                  className="max-h-32 max-w-full rounded-lg border border-border-subtle"
                />
                {uploading && (
                  <div className="absolute inset-0 bg-black/50 rounded-lg flex items-center justify-center">
                    <span className="text-white text-xs">上传中...</span>
                  </div>
                )}
                <button
                  onClick={clearImage}
                  className="absolute -top-2 -right-2 w-5 h-5 rounded-full bg-red-500 text-white text-xs flex items-center justify-center hover:bg-red-400"
                  title="移除图片"
                >
                  ✕
                </button>
              </div>
            </div>
          )}

          <textarea
            ref={textRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            placeholder={PLACEHOLDERS[placeholderIdx]}
            disabled={isStreaming}
            rows={1}
            className="w-full bg-transparent px-4 pt-3 pb-1 text-[15px] text-fg-primary placeholder-fg-tertiary outline-none resize-none max-h-48 disabled:opacity-50"
          />
          <div className="flex items-center justify-between px-3 pb-2 pt-1">
            <div className="flex items-center gap-2">
              {/* 图片上传按钮（MiniMax-M3 多模态） */}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleImageSelect}
                className="hidden"
              />
              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={isStreaming || uploading}
                className="text-fg-tertiary hover:text-accent-primary transition-colors disabled:opacity-50 disabled:cursor-not-allowed p-1"
                title="上传图片（MiniMax-M3 多模态）"
              >
                📷
              </button>
              <div className="text-[10px] text-fg-tertiary">
                Enter 发送 · Shift+Enter 换行
              </div>
            </div>
            <button
              onClick={send}
              disabled={(!value.trim() && !imageBase64) || isStreaming || uploading}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                (!value.trim() && !imageBase64) || isStreaming || uploading
                  ? 'bg-white/[0.04] text-fg-tertiary cursor-not-allowed'
                  : 'bg-gradient-to-r from-accent-primary to-accent-secondary text-white shadow-glow-soft hover:scale-[1.02] hover:shadow-glow active:scale-100'
              }`}
            >
              {isStreaming ? (
                <span className="flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-white animate-breathe" />
                  生成中
                </span>
              ) : (
                '发送 →'
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}