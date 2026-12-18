import { useEffect, useState } from 'react';
import { getHealth } from '../api/client';

export function BackendStatus() {
  const [status, setStatus] = useState('Backend wird geprüft …');
  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      setStatus('Backend antwortet nicht rechtzeitig');
      controller.abort();
    }, 5000);
    getHealth(controller.signal)
      .then(() => { if (!controller.signal.aborted) setStatus('Backend erreichbar'); })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('Backend momentan nicht erreichbar');
      })
      .finally(() => window.clearTimeout(timeout));
    return () => { controller.abort(); window.clearTimeout(timeout); };
  }, []);
  return <p role="status">{status}</p>;
}
