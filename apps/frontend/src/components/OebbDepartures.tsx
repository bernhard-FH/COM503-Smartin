import { useEffect, useState } from 'react';
import { getOebbDepartures } from '../api/client';
import { isDelayed, lineName, message, SHOWN_DEPARTURES, stamp, time } from '../format';
import type { Departure, Stop } from '../types/api';
import { StopPicker } from './StopPicker';

export function OebbDepartures() {
  const [stop, setStop] = useState<Stop | null>(null);
  const [departures, setDepartures] = useState<Departure[] | null>(null);
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDepartures(null); setError(null);
    if (!stop) return;
    const controller = new AbortController();
    setBusy(true);
    getOebbDepartures(stop.provider_id, controller.signal)
      .then(setDepartures)
      .catch((e) => { if (!controller.signal.aborted) setError(message(e)); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [stop, reload]);

  const fetchedAt = departures?.[0]?.fetched_at;

  return <div className="board">
    <StopPicker id="oebb-dep-stop" label="Haltestelle oder Bahnhof" placeholder="z. B. Wien Hbf"
                value={stop} onChange={setStop} />
    {error && <p className="error" role="alert">{error}</p>}
    {busy && !departures && <p role="status">Abfahrten werden geladen …</p>}
    {departures && departures.length === 0 && <p>Keine Abfahrten gemeldet.</p>}
    {departures && departures.length > 0 && <ul className="departures">
      {departures.slice(0, SHOWN_DEPARTURES).map((d, i) => {
        const shown = d.predicted ?? d.planned;
        return <li key={`${d.planned}-${d.line}-${d.stop.provider_id}-${i}`}
                   className={d.cancelled ? 'cancelled' : undefined}>
          <span className="line">{lineName(d.line)}</span>
          <span className="towards">
            {d.towards}
            {d.platform ? ` · Steig ${d.platform}` : ''}
            {d.stop.provider_id !== stop?.provider_id && <small> ({d.stop.name})</small>}
          </span>
          <span className="when">
            {d.cancelled
              ? <><strong>entfällt</strong><small> (geplant {time(d.planned)})</small></>
              : <>
                <strong>{time(shown)}</strong>
                {isDelayed(d.planned, d.predicted) && <small> (geplant {time(d.planned)})</small>}
                {d.predicted === null && <small> keine Echtzeit</small>}
              </>}
          </span>
        </li>;
      })}
    </ul>}
    {fetchedAt && <p className="source">
      Quelle: ÖBB (HAFAS), Stand {stamp(fetchedAt)}.{' '}
      <button type="button" className="link" disabled={busy}
              onClick={() => setReload((n) => n + 1)}>Aktualisieren</button>
    </p>}
  </div>;
}
