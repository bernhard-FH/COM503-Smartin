import { useEffect, useState } from 'react';
import { getHealth } from '../api/client';

type Status = 'checking' | 'online' | 'offline';

const TIMEOUT_MS = 5_000;
const INTERVAL_MS = 30_000;
const LABELS: Record<Status, string> = {
  checking: 'Backend wird geprüft …',
  online: 'Backend erreichbar',
  offline: 'Backend nicht erreichbar',
};

/** Prüft beim Einblenden und danach alle 30 s, ob das Backend antwortet. */
export function BackendStatus() {
  const [status, setStatus] = useState<Status>('checking');
  useEffect(() => {
    let active = true;
    let controller: AbortController | null = null;
    let next: number | undefined;

    async function check() {
      const current = new AbortController();
      controller = current;
      const timeout = window.setTimeout(() => current.abort(), TIMEOUT_MS);
      let result: Status = 'offline';
      try {
        await getHealth(current.signal);
        result = 'online';
      } catch { /* Fehler oder Zeitüberschreitung: nicht erreichbar */ }
      window.clearTimeout(timeout);
      if (!active) return;
      setStatus(result);
      next = window.setTimeout(() => void check(), INTERVAL_MS);
    }

    void check();
    return () => { active = false; controller?.abort(); window.clearTimeout(next); };
  }, []);
  return <p className="backend-status" role="status">
    <span className={`status-dot ${status}`} aria-hidden="true" />{LABELS[status]}
  </p>;
}
