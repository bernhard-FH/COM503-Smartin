import { useRef, useState } from 'react';
import { getOebbJourneys } from '../api/client';
import { message, stamp } from '../format';
import type { Journey, Stop } from '../types/api';
import { JourneyCard } from './JourneyCard';
import { StopPicker } from './StopPicker';

export function JourneySearch() {
  const [origin, setOrigin] = useState<Stop | null>(null);
  const [destination, setDestination] = useState<Stop | null>(null);
  const [when, setWhen] = useState('');
  const [journeys, setJourneys] = useState<Journey[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  const same = origin !== null && origin.provider_id === destination?.provider_id;
  const ready = origin !== null && destination !== null && !same;

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!origin || !destination || same) return;
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setBusy(true); setError(null); setJourneys(null);
    try {
      // `datetime-local` liefert "YYYY-MM-DDTHH:mm" ohne Zone; das Backend liest es als Wiener Zeit.
      const found = await getOebbJourneys(
        origin.provider_id, destination.provider_id, when || null, current.signal);
      if (!current.signal.aborted) setJourneys(found);
    } catch (e) {
      if (!current.signal.aborted) setError(message(e));
    } finally {
      if (!current.signal.aborted) setBusy(false);
    }
  }

  const fetchedAt = journeys?.[0]?.fetched_at;

  return <div className="board">
    <form onSubmit={onSubmit}>
      <StopPicker id="oebb-from" label="Von" placeholder="z. B. Wien Hbf"
                  value={origin} onChange={(s) => { setOrigin(s); setJourneys(null); }} />
      <StopPicker id="oebb-to" label="Nach" placeholder="z. B. Wr. Neustadt"
                  value={destination} onChange={(s) => { setDestination(s); setJourneys(null); }} />
      <div className="picker">
        <label htmlFor="oebb-when">Abfahrt (Wiener Zeit, leer = jetzt)</label>
        <div className="row">
          <input id="oebb-when" type="datetime-local" value={when}
                 onChange={(e) => setWhen(e.target.value)} />
          <button type="submit" disabled={busy || !ready}>Verbindungen suchen</button>
        </div>
      </div>
      {same && <p className="error" role="alert">Start und Ziel müssen verschieden sein.</p>}
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    {busy && <p role="status">Verbindungen werden gesucht …</p>}
    {journeys && journeys.length === 0 && <p>Keine Verbindung gefunden.</p>}
    {journeys && journeys.length > 0 &&
      <ul className="journeys">{journeys.map((j, i) => <JourneyCard key={i} journey={j} />)}</ul>}
    {fetchedAt && <p className="source">Quelle: ÖBB (HAFAS), Stand {stamp(fetchedAt)}.</p>}
  </div>;
}
