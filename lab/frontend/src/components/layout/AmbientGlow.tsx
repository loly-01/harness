import { useStore } from '../../lib/store';

export function AmbientGlow() {
  const status = useStore((s) => s.status);
  return <div className={`ambient-glow ${status === 'thinking' ? 'thinking' : status === 'error' ? 'error' : status}`} style={{ top: '20%', left: '40%' }} />;
}