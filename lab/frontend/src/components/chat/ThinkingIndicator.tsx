export function ThinkingIndicator() {
  return (
    <div className="flex items-center gap-2 text-fg-tertiary text-xs animate-fade-in">
      <div className="breathe-glow relative">
        <div className="flex gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-accent-primary animate-breathe" style={{ animationDelay: '0ms' }} />
          <span className="w-1.5 h-1.5 rounded-full bg-accent-primary animate-breathe" style={{ animationDelay: '200ms' }} />
          <span className="w-1.5 h-1.5 rounded-full bg-accent-primary animate-breathe" style={{ animationDelay: '400ms' }} />
        </div>
      </div>
      <span>agent 思考中</span>
    </div>
  );
}