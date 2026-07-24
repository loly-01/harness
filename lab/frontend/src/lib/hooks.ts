/**
 * lib/hooks.ts - React hooks 工具
 */

import { useEffect, useState } from 'react';
import { fetchHealth, HealthInfo } from './api';

export function useHealth(): HealthInfo | null {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  useEffect(() => {
    let cancelled = false;
    const update = () => fetchHealth().then((h) => !cancelled && setHealth(h)).catch(() => {});
    update();
    const id = setInterval(update, 15000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);
  return health;
}

// Backwards-compat alias (some components import this name)
export const useHealthFallback = useHealth;