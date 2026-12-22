import { useRef, useState } from 'react';
import { getOebbJourneys } from '../api/client';
import { date, isDelayed, message, stamp, time } from '../format';
import type { Journey, Leg, Stop } from '../types/api';
import { StopPicker } from './StopPicker';

function Times({ planned, predicted }: { planned: string; predicted: string | null }) {
  return <>
    <strong>{time(predicted ?? planned)}</strong>
    {isDelayed(planned, predicted) && <small> (geplant {time(planned)})</small>}
    {predicted === null && <small> keine Echtzeit</small>}
  </>;
}

function LegRow({ leg }: { leg: Leg }) {
  return <li className={leg.cancelled ? 'cancelled' : undefined}>
    <span className={leg.walking ? 'line walk' : 'line'}>{leg.walking ? 'Fußweg' : leg.line}</span>
    <span className="towards">
      <Times planned={leg.planned_departure} predicted={leg.predicted_departure} />{' '}
      {leg.origin.name}{leg.departure_platform ? ` · Steig ${leg.departure_platform}` : ''}
      <br />
      <Times planned={leg.planned_arrival} predicted={leg.predicted_arrival} />{' '}
      {leg.destination.name}{leg.arrival_platform ? ` · Steig ${leg.arrival_platform}` : ''}
      {leg.cancelled && <><br /><strong>Fahrt entfällt</strong></>}
    </span>
  </li>;
}

export function JourneyCard({ journey }: { journey: Journey }) {
  const first = journey.legs[0];
  const last = journey.legs[journey.legs.length - 1];
  const minutes = Math.round(
    (new Date(last.planned_arrival).getTime() - new Date(first.planned_departure).getTime()) / 60000);
  const transfers = Math.max(journey.legs.filter((l) => !l.walking).length - 1, 0);
  return <li className="journey">
    <p className="summary">
      <strong>{date(first.planned_departure)}, {time(first.predicted_departure ?? first.planned_departure)}
        {' → '}{time(last.predicted_arrival ?? last.planned_arrival)}</strong>
      <small> · {minutes} min geplant · {transfers === 0 ? 'direkt' : `${transfers} Umstieg${transfers > 1 ? 'e' : ''}`}</small>
      {journey.legs.some((l) => l.cancelled) && <strong className="cancel-note"> · enthält ausfallende Fahrt</strong>}
    </p>
    <ul className="legs">{journey.legs.map((leg, i) => <LegRow key={i} leg={leg} />)}</ul>
  </li>;
}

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
