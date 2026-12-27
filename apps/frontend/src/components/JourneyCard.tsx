import { date, isDelayed, lineName, time } from '../format';
import type { Journey, Leg, Transfer } from '../types/api';

const minutesBetween = (from: string, to: string) =>
  Math.round((new Date(to).getTime() - new Date(from).getTime()) / 60000);

const RATINGS: Record<Transfer['rating'], string> = {
  ok: 'geht sich voraussichtlich aus',
  tight: 'knapp',
  missed: 'geht sich voraussichtlich nicht aus',
  cancelled: 'nicht möglich, Fahrt fällt aus',
};

function StopRow({ planned, predicted, name, platform, markPlan }: {
  planned: string; predicted: string | null; name: string; platform: string | null; markPlan: boolean;
}) {
  return <div className="stop-row">
    <strong>{time(predicted ?? planned)}</strong>
    <span>
      {name}{platform && <small> · Steig {platform}</small>}
      {isDelayed(planned, predicted) && <small className="delay"> · geplant {time(planned)}</small>}
      {markPlan && predicted === null && <small> · laut Fahrplan</small>}
    </span>
  </div>;
}

function RideRow({ leg }: { leg: Leg }) {
  // Fehlt die Prognose ganz, genügt ein Hinweis je Fahrt; sonst steht er bei der einzelnen Zeit.
  const noRealtime = leg.predicted_departure === null && leg.predicted_arrival === null;
  return <li className={leg.cancelled ? 'cancelled' : undefined}>
    <span className="line">{leg.line ? lineName(leg.line) : '?'}</span>
    <div className="towards">
      <p className="direction">
        {leg.towards && <>Richtung {leg.towards}</>}
        {noRealtime && <small>{leg.towards && ' · '}keine Echtzeit</small>}
        {leg.cancelled && <strong> Fahrt entfällt</strong>}
      </p>
      <StopRow planned={leg.planned_departure} predicted={leg.predicted_departure}
               name={leg.origin.name} platform={leg.departure_platform} markPlan={!noRealtime} />
      <StopRow planned={leg.planned_arrival} predicted={leg.predicted_arrival}
               name={leg.destination.name} platform={leg.arrival_platform} markPlan={!noRealtime} />
    </div>
  </li>;
}

function TransferRow({ transfer }: { transfer: Transfer }) {
  const { available_minutes: available, walking_minutes: walking, rating, realtime } = transfer;
  const details = [
    available < 0 ? 'Anschluss fährt vor der Ankunft ab' : `${available} min Zeit`,
    ...(walking > 0 ? [`${walking} min Fußweg`] : []),
    ...(realtime ? [] : ['ohne vollständige Echtzeitdaten']),
  ];
  return <li className={`transfer ${rating}`}>
    <span>Umstieg</span>
    <span className="towards">
      <strong>{RATINGS[rating]}</strong>
      {rating !== 'cancelled' && <small> · {details.join(' · ')}</small>}
    </span>
  </li>;
}

function Legs({ journey: { legs, transfers } }: { journey: Journey }) {
  return <ul className="legs">{legs.flatMap((leg, i) => {
    if (!leg.walking) {
      const transfer = transfers.find((t) => t.to_leg === i);
      return [
        ...(transfer ? [<TransferRow key={`transfer-${i}`} transfer={transfer} />] : []),
        <RideRow key={i} leg={leg} />,
      ];
    }
    // Fußwege zwischen zwei Fahrten stehen schon beim Umstieg.
    const between = legs.slice(0, i).some((l) => !l.walking) && legs.slice(i).some((l) => !l.walking);
    const minutes = minutesBetween(leg.planned_departure, leg.planned_arrival);
    if (between || minutes === 0) return [];
    return [<li key={i} className="transfer">
      <span>Fußweg</span>
      <span className="towards">{minutes} min <small>· {leg.origin.name} → {leg.destination.name}</small></span>
    </li>];
  })}</ul>;
}

function Summary({ journey }: { journey: Journey }) {
  const first = journey.legs[0];
  const last = journey.legs[journey.legs.length - 1];
  const start = first.predicted_departure ?? first.planned_departure;
  const end = last.predicted_arrival ?? last.planned_arrival;
  const transfers = Math.max(journey.legs.filter((l) => !l.walking).length - 1, 0);
  const problem = journey.legs.some((l) => l.cancelled) ? 'enthält ausfallende Fahrt'
    : journey.transfers.some((t) => t.rating === 'missed') ? 'Umstieg geht sich nicht aus'
      : journey.transfers.some((t) => t.rating === 'tight') ? 'knapper Umstieg' : null;
  return <>
    <strong className="times">{time(start)} → {time(end)}</strong>
    <small> · {minutesBetween(start, end)} min
      {' · '}{transfers === 0 ? 'ohne Umstieg' : `${transfers} Umstieg${transfers > 1 ? 'e' : ''}`}
      {' · '}{date(start)}</small>
    {problem && <small className="cancel-note"> · {problem}</small>}
    <small className="route">{first.origin.name} → {last.destination.name}</small>
  </>;
}

/** Eine Verbindung mit allen Abschnitten; `collapsed` zeigt zuerst nur die Zusammenfassung. */
export function JourneyCard({ journey, collapsed = false }: { journey: Journey; collapsed?: boolean }) {
  return <li className="journey">
    {collapsed
      ? <details>
        <summary><Summary journey={journey} /></summary>
        <Legs journey={journey} />
      </details>
      : <>
        <p className="summary"><Summary journey={journey} /></p>
        <Legs journey={journey} />
      </>}
  </li>;
}
