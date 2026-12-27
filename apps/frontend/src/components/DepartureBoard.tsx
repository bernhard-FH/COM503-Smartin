import { useEffect, useState } from 'react';
import { getDepartures, searchStops } from '../api/client';
import { SHOWN_DEPARTURES } from '../format';
import type { Departure, Stop } from '../types/api';

const timeFormat = new Intl.DateTimeFormat('de-AT', {
  hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Vienna',
});
const stampFormat = new Intl.DateTimeFormat('de-AT', {
  hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'Europe/Vienna',
});
const time = (iso: string) => timeFormat.format(new Date(iso));

function message(error: unknown): string {
  return error instanceof Error ? error.message : 'Unbekannter Fehler';
}

export function DepartureBoard() {
  const [input, setInput] = useState('');
  const [stops, setStops] = useState<Stop[] | null>(null);
  const [selected, setSelected] = useState<Stop | null>(null);
  const [departures, setDepartures] = useState<Departure[] | null>(null);
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSearch(event: React.FormEvent) {
    event.preventDefault();
    const query = input.trim();
    setSelected(null); setDepartures(null); setStops(null); setError(null);
    if (query.length < 2) { setError('Bitte mindestens 2 Zeichen eingeben.'); return; }
    setBusy(true);
    try {
      const found = await searchStops(query, new AbortController().signal);
      setStops(found);
      if (found.length === 1) setSelected(found[0]);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    setBusy(true); setError(null);
    getDepartures(selected.provider_id, controller.signal)
      .then(setDepartures)
      .catch((e) => { if (!controller.signal.aborted) { setDepartures(null); setError(message(e)); } })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [selected, reload]);

  const fetchedAt = departures?.[0]?.fetched_at;

  return <div className="board">
    <form onSubmit={onSearch} role="search">
      <label htmlFor="stop-query">Haltestelle</label>
      <div className="row">
        <input id="stop-query" value={input} onChange={(e) => setInput(e.target.value)}
               placeholder="z. B. Karlsplatz" maxLength={120} autoComplete="off" />
        <button type="submit" disabled={busy}>Suchen</button>
      </div>
    </form>

    {error && <p className="error" role="alert">{error}</p>}
    {stops && stops.length === 0 && <p>Keine Haltestelle gefunden.</p>}

    {stops && stops.length > 1 && !selected && <>
      <p>Mehrere Treffer – welche Haltestelle meinst du?</p>
      <ul className="choices">
        {stops.map((s) => <li key={s.provider_id}>
          <button type="button" onClick={() => setSelected(s)}>{s.name}</button>
        </li>)}
      </ul>
    </>}

    {selected && <>
      <h3>{selected.name}</h3>
      {busy && !departures && <p role="status">Abfahrten werden geladen …</p>}
      {departures && departures.length === 0 &&
        <p>Keine Abfahrten gemeldet (die Quelle liefert aktuell keine Daten für diese Haltestelle).</p>}
      {departures && departures.length > 0 && <ul className="departures">
        {departures.slice(0, SHOWN_DEPARTURES).map((d, i) => {
          const shown = d.predicted ?? d.planned;
          const delayed = d.predicted !== null && time(d.predicted) !== time(d.planned);
          return <li key={`${d.planned}-${d.line}-${d.towards}-${i}`}>
            <span className="line">{d.line}</span>
            <span className="towards">{d.towards}{d.platform ? ` · Steig ${d.platform}` : ''}</span>
            <span className="when">
              <strong>{time(shown)}</strong>
              {delayed && <small> (geplant {time(d.planned)})</small>}
              {d.predicted === null && <small> keine Echtzeit</small>}
            </span>
          </li>;
        })}
      </ul>}
      {fetchedAt && <p className="source">
        Quelle: Wiener Linien Echtzeitdaten, Stand {stampFormat.format(new Date(fetchedAt))}.{' '}
        <button type="button" className="link" disabled={busy}
                onClick={() => setReload((n) => n + 1)}>Aktualisieren</button>
      </p>}
    </>}
  </div>;
}
