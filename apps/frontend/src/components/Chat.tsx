import { useEffect, useRef, useState } from 'react';
import { getNearbyStops, postChat, transcribe } from '../api/client';
import { isDelayed, lineName, message, SHOWN_DEPARTURES, stamp, time } from '../format';
import { getLocation, locationAvailable } from '../location';
import { recordingAvailable, startRecording, type Recording } from '../recorder';
import type { Departure, Journey, UserLocation } from '../types/api';
import type { VoiceEngine } from '../voice';
import { ChatText } from './ChatText';
import { JourneyCard } from './JourneyCard';

const MAX_LENGTH = 2000; // wie im Backend
const MAX_HISTORY = 20; // wie im Backend
const MAX_RECORDING_MS = 60_000;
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

/** Eine Aufnahme für Voxtral, vom Start bis zum erkannten Text. */
interface VoxtralSession {
  controller: AbortController;
  recording: Recording | null;
  timer?: number;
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

function recordingErrorMessage(error: unknown): string {
  const name = error instanceof DOMException ? error.name : '';
  if (name === 'NotAllowedError') return voiceErrorMessage('not-allowed');
  if (name === 'NotFoundError') return voiceErrorMessage('audio-capture');
  return 'Die Aufnahme konnte nicht gestartet werden. Du kannst deine Frage eintippen.';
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
        <span className="line">{lineName(d.line)}</span>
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
      <ul className="journeys">{entry.journeys.map((j, i) =>
        <JourneyCard key={i} journey={j} collapsed={i > 0} />)}</ul>}
    {entry.departures.length > 0 && <DepartureRows departures={entry.departures} />}
    {source && <p className="source">{source}</p>}
  </li>;
}

export function Chat({ voiceEngine }: { voiceEngine: VoiceEngine }) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [voiceError, setVoiceError] = useState('');
  const [locationOn, setLocationOn] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locationInfo, setLocationInfo] = useState('');
  const [place, setPlace] = useState('');
  const [locationError, setLocationError] = useState('');
  const controller = useRef<AbortController | null>(null);
  const placeRequest = useRef<AbortController | null>(null);
  const voiceRecognition = useRef<SpeechRecognitionLike | null>(null);
  const voxtral = useRef<VoxtralSession | null>(null);
  const nextId = useRef(0);
  const log = useRef<HTMLOListElement>(null);

  useEffect(() => () => {
    controller.current?.abort();
    placeRequest.current?.abort();
  }, []);
  // Beim Wechsel der Spracherkennung und beim Verlassen eine laufende Aufnahme verwerfen.
  useEffect(() => cancelVoiceInput, [voiceEngine]);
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
    const session = voxtral.current;
    voxtral.current = null;
    if (session) {
      session.controller.abort();
      window.clearTimeout(session.timer);
      session.recording?.cancel();
    }
    setListening(false);
    setTranscribing(false);
  }

  function appendTranscript(transcript: string) {
    const normalized = normalizeGermanNumberWords(transcript);
    setText((current) => `${current.trim()} ${normalized}`.trim().slice(0, MAX_LENGTH));
    setVoiceError('');
  }

  async function startVoxtral() {
    if (voxtral.current) return; // Mikrofonfreigabe läuft noch
    const session: VoxtralSession = { controller: new AbortController(), recording: null };
    voxtral.current = session;
    setVoiceError('');
    try {
      const recording = await startRecording();
      if (session.controller.signal.aborted) { recording.cancel(); return; }
      session.recording = recording;
      session.timer = window.setTimeout(() => void finishVoxtral(session), MAX_RECORDING_MS);
      setListening(true);
    } catch (e) {
      if (session.controller.signal.aborted) return;
      voxtral.current = null;
      setVoiceError(recordingErrorMessage(e));
    }
  }

  async function finishVoxtral(session: VoxtralSession) {
    const { recording, controller: { signal } } = session;
    if (!recording) return;
    session.recording = null;
    window.clearTimeout(session.timer);
    setListening(false);
    setTranscribing(true);
    try {
      const transcript = await transcribe(await recording.stop(), signal);
      if (signal.aborted) return;
      if (transcript) appendTranscript(transcript);
      else setVoiceError(voiceErrorMessage('no-speech'));
    } catch (e) {
      if (!signal.aborted) setVoiceError(`${message(e)}. Du kannst deine Frage eintippen.`);
    } finally {
      if (voxtral.current === session) { voxtral.current = null; setTranscribing(false); }
    }
  }

  function toggleVoice() {
    if (voiceEngine === 'voxtral') {
      if (listening && voxtral.current) void finishVoxtral(voxtral.current);
      else void startVoxtral();
    } else if (listening) {
      voiceRecognition.current?.stop();
    } else {
      startVoiceInput();
    }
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
      if (transcript) appendTranscript(transcript);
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

  /** Ortsangabe für die Anzeige; läuft im Hintergrund und hält keine Frage auf. */
  async function describePlace(location: UserLocation) {
    placeRequest.current?.abort();
    const current = new AbortController();
    placeRequest.current = current;
    let text: string;
    try {
      const nearest = (await getNearbyStops(location, current.signal)).at(0);
      text = nearest
        ? `nahe ${nearest.name} (rund ${nearest.distance_m} m Luftlinie)`
        : 'keine Haltestelle der Wiener Linien in deiner Nähe';
    } catch {
      text = 'Ortsangabe momentan nicht verfügbar';
    }
    if (!current.signal.aborted) setPlace(text);
  }

  /** Fragt den Standort ab; bei Fehlern wird die Freigabe im Chat ausgeschaltet. */
  async function locate(): Promise<UserLocation | null> {
    try {
      const location = await getLocation();
      setLocationInfo(`auf etwa ${Math.max(1, Math.round(location.accuracy))} m genau`);
      setLocationError('');
      void describePlace(location);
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
    setPlace('');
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

  const voiceAvailable = voiceEngine === 'voxtral'
    ? recordingAvailable() : Boolean(getSpeechRecognitionConstructor());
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
              disabled={busy || transcribing || !voiceAvailable} aria-pressed={listening}
              aria-label={listening ? 'Spracherkennung beenden' : 'Frage einsprechen'}
              title={listening ? 'Aufnahme beenden' : 'Frage einsprechen'}
              onClick={toggleVoice}>
        <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24">
          {listening
            ? <rect className="stop-icon" x="5" y="5" width="14" height="14" rx="2" />
            : <>
              <rect x="9" y="2" width="6" height="12" rx="3" />
              <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8" />
            </>}
        </svg>
      </button>
      <button type="button" className={`voice-button${locationOn ? ' is-active' : ''}`}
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
    {locationOn && <>
      <p className="location-place" role="status">
        <strong>Dein Standort:</strong> {place || 'wird ermittelt …'}
      </p>
      <p className="source">
        Standort aktiv ({locationInfo}). Er wird beim Einschalten und mit jeder Frage an Smartin und bei
        ÖBB-Fragen gerundet an die ÖBB gesendet, aber nicht gespeichert. Die KI erhält nur Haltestellen
        in deiner Nähe.
      </p>
    </>}
    {locationError && <p className="error" role="alert">{locationError}</p>}
    {!canLocate && <p className="source">
      Standort ist hier nicht verfügbar (nötig sind ein unterstützter Browser und HTTPS oder localhost).
    </p>}
    {listening && <p className="voice-status" role="status">Ich höre zu … Sprich jetzt deine Frage.
      {voiceEngine === 'voxtral' && ' Tippe danach auf Stopp.'}</p>}
    {transcribing && <p className="voice-status" role="status">Aufnahme wird in Text umgewandelt …</p>}
    {voiceError && <p className="error" role="alert">{voiceError}</p>}
    {!voiceAvailable && <p className="source">
      {voiceEngine === 'voxtral'
        ? 'Die Aufnahme ist hier nicht verfügbar (nötig sind ein unterstützter Browser und HTTPS oder localhost).'
        : 'Dieser Browser hat keine eigene Spracherkennung. Unter „Weitere Einstellungen“ kannst du Voxtral wählen.'}
    </p>}
    <p className="source">
      Antworten der KI können Fehler enthalten; Zeiten stammen aus den Quelldaten.
      {entries.length > 0 && <>{' '}
        <button type="button" className="link" onClick={reset}>Neuer Chat</button></>}
    </p>
  </div>;
}
