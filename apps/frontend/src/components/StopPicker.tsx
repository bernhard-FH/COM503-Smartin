import { useRef, useState } from 'react';
import { searchOebbStops } from '../api/client';
import { message } from '../format';
import type { Stop } from '../types/api';

interface Props {
  id: string;
  label: string;
  placeholder: string;
  value: Stop | null;
  onChange: (stop: Stop | null) => void;
}

/** Haltestellensuche über ÖBB-HAFAS. Mehrere Treffer: Nutzer wählt, es wird nicht geraten. */
export function StopPicker({ id, label, placeholder, value, onChange }: Props) {
  const [input, setInput] = useState('');
  const [choices, setChoices] = useState<Stop[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  async function search() {
    const query = input.trim();
    controller.current?.abort();
    onChange(null); setChoices(null); setError(null);
    if (query.length < 2) { setError('Bitte mindestens 2 Zeichen eingeben.'); return; }
    const current = new AbortController();
    controller.current = current;
    setBusy(true);
    try {
      const found = await searchOebbStops(query, current.signal);
      if (current.signal.aborted) return;
      setChoices(found);
      if (found.length === 1) onChange(found[0]);
    } catch (e) {
      if (!current.signal.aborted) setError(message(e));
    } finally {
      if (!current.signal.aborted) setBusy(false);
    }
  }

  return <div className="picker">
    <label htmlFor={id}>{label}</label>
    <div className="row">
      <input id={id} value={input} placeholder={placeholder} maxLength={120} autoComplete="off"
             onChange={(e) => setInput(e.target.value)}
             onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void search(); } }} />
      <button type="button" disabled={busy} onClick={() => void search()}>Suchen</button>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {choices && choices.length === 0 && <p>Keine Haltestelle gefunden.</p>}
    {choices && choices.length > 1 && !value && <>
      <p>Mehrere Treffer – welche Haltestelle meinst du?</p>
      <ul className="choices">
        {choices.map((s) => <li key={s.provider_id}>
          <button type="button" onClick={() => onChange(s)}>{s.name}</button>
        </li>)}
      </ul>
    </>}
    {value && <p className="picked">Gewählt: <strong>{value.name}</strong></p>}
  </div>;
}
