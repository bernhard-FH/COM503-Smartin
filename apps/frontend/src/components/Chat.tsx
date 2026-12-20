import { useEffect, useRef, useState } from 'react';
import { postChat } from '../api/client';
import { isDelayed, message, stamp, time } from '../format';
import type { Departure, Journey } from '../types/api';
import { ChatText } from './ChatText';
import { JourneyCard } from './JourneySearch';

const MAX_LENGTH = 2000; // wie im Backend
const MAX_HISTORY = 20; // wie im Backend
const SHOWN_DEPARTURES = 5;
const EXAMPLES = [
  'Wann fährt die nächste U6 ab Floridsdorf?',
  'Wie komme ich morgen um 8 Uhr von Wien Hbf nach Graz Hbf?',
];
const SOURCES: Record<string, string> = { 'oebb-hafas': 'ÖBB (HAFAS)', wienerlinien: 'Wiener Linien' };

type Entry =
  | { id: number; role: 'user'; content: string }
  | { id: number; role: 'assistant'; content: string; journeys: Journey[]; departures: Departure[] }
  | { id: number; role: 'error'; content: string };

function sourceLine(items: { source: string; fetched_at: string }[]): string | null {
  if (items.length === 0) return null;
  const names = [...new Set(items.map((i) => SOURCES[i.source] ?? i.source))].join(', ');
  const latest = items.map((i) => i.fetched_at).sort().at(-1)!;
  return `Quelle: ${names}, Stand ${stamp(latest)}.`;
}

function DepartureRows({ departures }: { departures: Departure[] }) {
  return <ul className="departures">
    {departures.slice(0, SHOWN_DEPARTURES).map((d, i) =>
      <li key={`${d.planned}-${d.line}-${i}`} className={d.cancelled ? 'cancelled' : undefined}>
        <span className="line">{d.line}</span>
        <span className="towards">
          {d.towards}{d.platform ? ` · Steig ${d.platform}` : ''}
          <small> ({d.stop.name})</small>
        </span>
        <span className="when">
          {d.cancelled
            ? <><strong>entfällt</strong><small> (geplant {time(d.planned)})</small></>
            : <>
              <strong>{time(d.predicted ?? d.planned)}</strong>
              {isDelayed(d.planned, d.predicted) && <small> (geplant {time(d.planned)})</small>}
              {d.predicted === null && <small> keine Echtzeit</small>}
            </>}
        </span>
      </li>)}
  </ul>;
}

function Bubble({ entry }: { entry: Entry }) {
  if (entry.role === 'user') {
    return <li className="chat-msg user"><p>{entry.content}</p></li>;
  }
  if (entry.role === 'error') {
    return <li className="chat-msg error-msg" role="alert"><p>{entry.content}</p></li>;
  }
  const source = sourceLine([...entry.journeys, ...entry.departures]);
  return <li className="chat-msg assistant">
    <ChatText text={entry.content} />
    {entry.journeys.length > 0 &&
      <ul className="journeys">{entry.journeys.map((j, i) => <JourneyCard key={i} journey={j} />)}</ul>}
    {entry.departures.length > 0 && <DepartureRows departures={entry.departures} />}
    {source && <p className="source">{source}</p>}
  </li>;
}

export function Chat() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const nextId = useRef(0);
  const log = useRef<HTMLOListElement>(null);

  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight, behavior: 'smooth' });
  }, [entries, busy]);

  async function send(content: string) {
    const trimmed = content.trim();
    if (!trimmed || busy) return;
    const history = [
      ...entries.flatMap((e) => e.role === 'error' ? [] : [{ role: e.role, content: e.content }]),
      { role: 'user' as const, content: trimmed },
    ].slice(-MAX_HISTORY);
    setEntries((all) => [...all, { id: nextId.current++, role: 'user', content: trimmed }]);
    setText('');
    setBusy(true);
    const current = new AbortController();
    controller.current = current;
    try {
      const answer = await postChat(history, current.signal);
      if (current.signal.aborted) return;
      setEntries((all) => [...all, {
        id: nextId.current++, role: 'assistant', content: answer.reply,
        journeys: answer.journeys, departures: answer.departures,
      }]);
    } catch (e) {
      if (!current.signal.aborted) {
        setEntries((all) => [...all, { id: nextId.current++, role: 'error', content: message(e) }]);
      }
    } finally {
      if (!current.signal.aborted) setBusy(false);
    }
  }

  function reset() {
    controller.current?.abort();
    setEntries([]); setText(''); setBusy(false);
  }

  return <div className="chat">
    <ol className="chat-log" ref={log} aria-live="polite" aria-label="Chatverlauf">
      {entries.length === 0 && <li className="chat-empty">
        <p>Frag nach Abfahrten oder Verbindungen, zum Beispiel:</p>
        <div className="chat-examples">
          {EXAMPLES.map((example) =>
            <button key={example} type="button" onClick={() => send(example)}>{example}</button>)}
        </div>
      </li>}
      {entries.map((entry) => <Bubble key={entry.id} entry={entry} />)}
      {busy && <li className="chat-msg assistant" role="status"><p>Smartin sucht …</p></li>}
    </ol>
    <form className="row" onSubmit={(e) => { e.preventDefault(); void send(text); }}>
      <label htmlFor="chat-input" className="visually-hidden">Nachricht an Smartin</label>
      <input id="chat-input" value={text} maxLength={MAX_LENGTH} autoComplete="off"
             placeholder="Nachricht eingeben …" onChange={(e) => setText(e.target.value)} />
      <button type="submit" disabled={busy || !text.trim()}>Senden</button>
    </form>
    <p className="source">
      Antworten der KI können Fehler enthalten; Zeiten stammen aus den Quelldaten.
      {entries.length > 0 && <>{' '}
        <button type="button" className="link" onClick={reset}>Neuer Chat</button></>}
    </p>
  </div>;
}
