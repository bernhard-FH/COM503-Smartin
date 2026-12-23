import { useEffect, useRef, useState } from 'react';
import { postChat } from '../api/client';
import { isDelayed, message, stamp, time } from '../format';
import { getLocation, locationAvailable } from '../location';
import type { Departure, Journey, UserLocation } from '../types/api';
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

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: SpeechRecognitionResultList;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

const germanNumberWords: Record<string, number> = {
  null: 0,
  eins: 1, zwei: 2, drei: 3, vier: 4, fünf: 5, sechs: 6, sieben: 7, acht: 8, neun: 9,
  zehn: 10, elf: 11, zwölf: 12, dreizehn: 13, vierzehn: 14, fünfzehn: 15,
  sechzehn: 16, siebzehn: 17, achtzehn: 18, neunzehn: 19,
  zwanzig: 20, dreißig: 30, vierzig: 40, fünfzig: 50, sechzig: 60,
  siebzig: 70, achtzig: 80, neunzig: 90,
};
const germanNumberUnits: Record<string, number> = {
  ein: 1, eins: 1, zwei: 2, drei: 3, vier: 4, fünf: 5, sechs: 6, sieben: 7, acht: 8, neun: 9,
};
const germanTens = ['zwanzig', 'dreißig', 'vierzig', 'fünfzig', 'sechzig', 'siebzig', 'achtzig', 'neunzig'];

function getSpeechRecognitionConstructor(): SpeechRecognitionConstructor | undefined {
  const speechWindow = window as Window & {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
}

function parseGermanNumberWord(word: string, depth = 0): number | null {
  if (depth > 2) return null;
  const normalized = word.toLocaleLowerCase('de-AT');
  const directValue = germanNumberWords[normalized];
  if (directValue !== undefined) return directValue;

  const thousandIndex = normalized.indexOf('tausend');
  if (thousandIndex >= 0) {
    const prefix = normalized.slice(0, thousandIndex);
    const multiplier = prefix ? germanNumberUnits[prefix] : 1;
    const remainderWord = normalized.slice(thousandIndex + 'tausend'.length);
    const remainder = remainderWord ? parseGermanNumberWord(remainderWord, depth + 1) : 0;
    if (multiplier !== undefined && remainder !== null && remainder < 1000) {
      return multiplier * 1000 + remainder;
    }
    return null;
  }

  const hundredIndex = normalized.indexOf('hundert');
  if (hundredIndex >= 0) {
    const prefix = normalized.slice(0, hundredIndex);
    const multiplier = prefix ? germanNumberUnits[prefix] : 1;
    const remainderWord = normalized.slice(hundredIndex + 'hundert'.length);
    const remainder = remainderWord ? parseGermanNumberWord(remainderWord, depth + 1) : 0;
    if (multiplier !== undefined && remainder !== null && remainder < 100) {
      return multiplier * 100 + remainder;
    }
    return null;
  }

  for (const ten of germanTens) {
    if (!normalized.endsWith(ten)) continue;
    const prefix = normalized.slice(0, -ten.length);
    if (!prefix.endsWith('und')) continue;
    const unit = germanNumberUnits[prefix.slice(0, -'und'.length)];
    if (unit !== undefined) return germanNumberWords[ten] + unit;
  }
  return null;
}

function compactGermanNumberScale(
  text: string, scale: 'hundert' | 'tausend', maxRemainder: number,
): string {
  const scalePattern = new RegExp(
    `(^|[^A-Za-zÄÖÜäöüß])((?:ein|eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun)?${scale})\\s+([A-Za-zÄÖÜäöüß]+)(?=$|[^A-Za-zÄÖÜäöüß])`,
    'gi',
  );
  return text.replace(scalePattern, (match, boundary: string, prefix: string, remainderWord: string) => {
    const remainder = parseGermanNumberWord(remainderWord);
    return remainder !== null && remainder < maxRemainder
      ? `${boundary}${prefix}${remainderWord}`
      : match;
  });
}

function normalizeGermanNumberWords(text: string): string {
  const compactTens = text.replace(
    /(^|[^A-Za-zÄÖÜäöüß])(ein|eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun)\s+und\s+(zwanzig|dreißig|vierzig|fünfzig|sechzig|siebzig|achtzig|neunzig)(?=$|[^A-Za-zÄÖÜäöüß])/gi,
    (_match, boundary: string, unit: string, ten: string) => `${boundary}${unit}und${ten}`,
  );
  const compactHundreds = compactGermanNumberScale(compactTens, 'hundert', 100);
  const compactThousands = compactGermanNumberScale(compactHundreds, 'tausend', 1000);
  return compactThousands.replace(/[A-Za-zÄÖÜäöüß]+/g, (word) => {
    const value = parseGermanNumberWord(word);
    return value === null ? word : String(value);
  });
}

function voiceErrorMessage(code: string): string {
  switch (code) {
    case 'not-allowed':
    case 'service-not-allowed':
      return 'Mikrofonzugriff oder Spracherkennung wurde verweigert. Prüfe die Browserberechtigungen oder tippe deine Frage ein.';
    case 'no-speech':
      return 'Keine Sprache erkannt. Bitte versuche es erneut oder tippe deine Frage ein.';
    case 'audio-capture':
      return 'Kein Mikrofon gefunden. Prüfe dein Mikrofon oder tippe deine Frage ein.';
    case 'network':
      return 'Der Spracherkennungsdienst ist nicht erreichbar. Tippe deine Frage stattdessen ein.';
    default:
      return 'Die Spracherkennung ist fehlgeschlagen. Du kannst deine Frage weiterhin eintippen.';
  }
}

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
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState('');
  const [locationOn, setLocationOn] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locationInfo, setLocationInfo] = useState('');
  const [locationError, setLocationError] = useState('');
  const controller = useRef<AbortController | null>(null);
  const voiceRecognition = useRef<SpeechRecognitionLike | null>(null);
  const nextId = useRef(0);
  const log = useRef<HTMLOListElement>(null);

  useEffect(() => () => {
    controller.current?.abort();
    const activeRecognition = voiceRecognition.current;
    voiceRecognition.current = null;
    if (activeRecognition) {
      activeRecognition.onresult = null;
      activeRecognition.onerror = null;
      activeRecognition.onend = null;
      activeRecognition.abort();
    }
  }, []);
  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight, behavior: 'smooth' });
  }, [entries, busy]);

  function cancelVoiceInput() {
    const activeRecognition = voiceRecognition.current;
    voiceRecognition.current = null;
    if (activeRecognition) {
      activeRecognition.onresult = null;
      activeRecognition.onerror = null;
      activeRecognition.onend = null;
      activeRecognition.abort();
    }
    setListening(false);
  }

  function startVoiceInput() {
    const SpeechRecognition = getSpeechRecognitionConstructor();
    if (!SpeechRecognition) {
      setVoiceError('Dieser Browser unterstützt keine Spracheingabe. Du kannst deine Frage eintippen.');
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = 'de-AT';
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.onresult = (event) => {
      const transcript = event.results[event.resultIndex]?.[0]?.transcript.trim();
      if (transcript) {
        const normalizedTranscript = normalizeGermanNumberWords(transcript);
        setText((current) => `${current.trim()} ${normalizedTranscript}`.trim().slice(0, MAX_LENGTH));
        setVoiceError('');
      }
    };
    recognition.onerror = (event) => {
      if (voiceRecognition.current === recognition) voiceRecognition.current = null;
      setListening(false);
      setVoiceError(voiceErrorMessage(event.error));
    };
    recognition.onend = () => {
      if (voiceRecognition.current === recognition) {
        voiceRecognition.current = null;
        setListening(false);
      }
    };
    voiceRecognition.current = recognition;
    setVoiceError('');
    try {
      recognition.start();
      setListening(true);
    } catch (error) {
      voiceRecognition.current = null;
      setListening(false);
      setVoiceError(error instanceof Error
        ? `Spracherkennung konnte nicht gestartet werden: ${error.message}`
        : 'Spracherkennung konnte nicht gestartet werden. Du kannst deine Frage eintippen.');
    }
  }

  /** Fragt den Standort ab; bei Fehlern wird die Freigabe im Chat ausgeschaltet. */
  async function locate(): Promise<UserLocation | null> {
    try {
      const location = await getLocation();
      setLocationInfo(`auf etwa ${Math.max(1, Math.round(location.accuracy))} m genau`);
      setLocationError('');
      return location;
    } catch (e) {
      setLocationOn(false);
      setLocationError(message(e));
      return null;
    }
  }

  async function toggleLocation() {
    setLocationError('');
    if (locationOn) { setLocationOn(false); return; }
    setLocating(true);
    if (await locate()) setLocationOn(true);
    setLocating(false);
  }

  async function send(content: string) {
    const trimmed = content.trim();
    if (!trimmed || busy) return;
    cancelVoiceInput();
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
      // Bei jeder Frage neu abfragen: Nutzer sind unterwegs. Ohne Standort geht die Frage trotzdem raus.
      const location = locationOn ? await locate() : null;
      if (current.signal.aborted) return;
      const answer = await postChat(history, location, current.signal);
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
    cancelVoiceInput();
    setEntries([]); setText(''); setBusy(false);
    setVoiceError('');
  }

  const speechRecognitionAvailable = Boolean(getSpeechRecognitionConstructor());
  const canLocate = locationAvailable();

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
    <form className="row chat-input-row" onSubmit={(e) => { e.preventDefault(); void send(text); }}>
      <label htmlFor="chat-input" className="visually-hidden">Nachricht an Smartin</label>
      <input id="chat-input" value={text} maxLength={MAX_LENGTH} autoComplete="off"
             placeholder="Nachricht eingeben …" onChange={(e) => setText(e.target.value)} />
      <button type="button" className={`voice-button${listening ? ' is-listening' : ''}`}
              disabled={busy || !speechRecognitionAvailable} aria-pressed={listening}
              aria-label={listening ? 'Spracherkennung beenden' : 'Frage einsprechen'}
              title={listening ? 'Aufnahme beenden' : 'Frage einsprechen'}
              onClick={() => {
                if (listening) {
                  voiceRecognition.current?.stop();
                } else {
                  startVoiceInput();
                }
              }}>
        <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24">
          <rect x="9" y="2" width="6" height="12" rx="3" />
          <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8" />
        </svg>
      </button>
      <button type="button" className={`voice-button location-button${locationOn ? ' is-active' : ''}`}
              disabled={busy || locating || !canLocate} aria-pressed={locationOn}
              aria-label="Standort verwenden"
              title={locationOn ? 'Standort nicht mehr verwenden' : 'Standort verwenden'}
              onClick={() => void toggleLocation()}>
        <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24">
          <path d="M12 22s7-6.5 7-12a7 7 0 0 0-14 0c0 5.5 7 12 7 12z" />
          <circle cx="12" cy="10" r="2.5" />
        </svg>
      </button>
      <button type="submit" disabled={busy || !text.trim()}>Senden</button>
    </form>
    {locating && <p className="voice-status" role="status">Standort wird ermittelt …</p>}
    {locationOn && <p className="source" role="status">
      Standort aktiv ({locationInfo}). Er wird mit jeder Frage an Smartin und bei ÖBB-Fragen gerundet an
      die ÖBB gesendet, aber nicht gespeichert. Die KI erhält nur Haltestellen in deiner Nähe.
    </p>}
    {locationError && <p className="error" role="alert">{locationError}</p>}
    {!canLocate && <p className="source">
      Standort ist hier nicht verfügbar (nötig sind ein unterstützter Browser und HTTPS oder localhost).
    </p>}
    {listening && <p className="voice-status" role="status">Ich höre zu … Sprich jetzt deine Frage.</p>}
    {voiceError && <p className="error" role="alert">{voiceError}</p>}
    {!speechRecognitionAvailable &&
      <p className="source">Spracheingabe wird von diesem Browser nicht unterstützt; du kannst deine Frage eintippen.</p>}
    <p className="source">
      Antworten der KI können Fehler enthalten; Zeiten stammen aus den Quelldaten.
      {entries.length > 0 && <>{' '}
        <button type="button" className="link" onClick={reset}>Neuer Chat</button></>}
    </p>
  </div>;
}
