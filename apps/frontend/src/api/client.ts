import type {
  ChatMessage, ChatResponse, Departure, HealthResponse, Journey, NearbyStop, Stop,
  UserLocation,
} from '../types/api';

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(/\/$/, '');

async function failure(response: Response): Promise<Error> {
  let detail = '';
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      detail = body.detail;
    }
  } catch { /* Antwort ohne JSON-Inhalt */ }
  return new Error(detail || `Backend meldet HTTP ${response.status}`);
}

async function getJson(path: string, signal: AbortSignal): Promise<unknown> {
  const response = await fetch(`${baseUrl}${path}`, { signal });
  if (!response.ok) throw await failure(response);
  return response.json();
}

export async function getHealth(signal: AbortSignal): Promise<HealthResponse> {
  const payload = await getJson('/health', signal);
  if (!payload || typeof payload !== 'object' ||
      !('status' in payload) || payload.status !== 'ok' ||
      !('service' in payload) || payload.service !== 'smartin-backend') {
    throw new Error('Unerwartete Backend-Antwort');
  }
  return payload as HealthResponse;
}

export async function searchStops(query: string, signal: AbortSignal): Promise<Stop[]> {
  const payload = await getJson(`/stops?query=${encodeURIComponent(query)}`, signal);
  if (!Array.isArray(payload)) throw new Error('Unerwartete Backend-Antwort');
  return payload as Stop[];
}

/** Nächstgelegene Haltestellen der Wiener Linien; leer, wenn keine im Umkreis liegt. */
export async function getNearbyStops(
  location: UserLocation, signal: AbortSignal,
): Promise<NearbyStop[]> {
  const response = await fetch(`${baseUrl}/stops/nearby`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(location),
    signal,
  });
  if (!response.ok) throw await failure(response);
  const payload: unknown = await response.json();
  if (!Array.isArray(payload)) throw new Error('Unerwartete Backend-Antwort');
  return payload as NearbyStop[];
}

export async function getDepartures(diva: string, signal: AbortSignal): Promise<Departure[]> {
  const payload = await getJson(`/departures?diva=${encodeURIComponent(diva)}`, signal);
  if (!Array.isArray(payload)) throw new Error('Unerwartete Backend-Antwort');
  return payload as Departure[];
}

export async function searchOebbStops(query: string, signal: AbortSignal): Promise<Stop[]> {
  const payload = await getJson(`/oebb/stops?query=${encodeURIComponent(query)}`, signal);
  if (!Array.isArray(payload)) throw new Error('Unerwartete Backend-Antwort');
  return payload as Stop[];
}

/** `departure`: ISO-8601; ohne Zeitzone gilt im Backend Europe/Vienna. Ohne Angabe: jetzt. */
export async function getOebbJourneys(
  origin: string, destination: string, departure: string | null, signal: AbortSignal,
): Promise<Journey[]> {
  const params = new URLSearchParams({ origin, destination });
  if (departure) params.set('departure', departure);
  const payload = await getJson(`/oebb/journeys?${params}`, signal);
  if (!Array.isArray(payload)) throw new Error('Unerwartete Backend-Antwort');
  return payload as Journey[];
}

export async function getOebbDepartures(stop: string, signal: AbortSignal): Promise<Departure[]> {
  const payload = await getJson(`/oebb/departures?stop=${encodeURIComponent(stop)}`, signal);
  if (!Array.isArray(payload)) throw new Error('Unerwartete Backend-Antwort');
  return payload as Departure[];
}

/** Der Verlauf wird bei jeder Anfrage mitgeschickt; die letzte Nachricht ist vom Nutzer. */
export async function postChat(
  messages: ChatMessage[], location: UserLocation | null, signal: AbortSignal,
): Promise<ChatResponse> {
  const response = await fetch(`${baseUrl}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(location ? { messages, location } : { messages }),
    signal,
  });
  if (!response.ok) throw await failure(response);
  const payload: unknown = await response.json();
  if (!payload || typeof payload !== 'object' || !('reply' in payload) ||
      typeof payload.reply !== 'string') {
    throw new Error('Unerwartete Backend-Antwort');
  }
  const { journeys, departures } = payload as Partial<ChatResponse>;
  return {
    reply: payload.reply,
    journeys: Array.isArray(journeys) ? journeys : [],
    departures: Array.isArray(departures) ? departures : [],
  };
}

/** Transkription mit Voxtral über das Backend; leerer Text heißt: keine Sprache erkannt. */
export async function transcribe(wav: Blob, signal: AbortSignal): Promise<string> {
  const response = await fetch(`${baseUrl}/transcriptions`, {
    method: 'POST', headers: { 'Content-Type': 'audio/wav' }, body: wav, signal,
  });
  if (!response.ok) throw await failure(response);
  const payload: unknown = await response.json();
  if (!payload || typeof payload !== 'object' || !('text' in payload) ||
      typeof payload.text !== 'string') {
    throw new Error('Unerwartete Backend-Antwort');
  }
  return payload.text;
}
