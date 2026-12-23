export interface HealthResponse {
  status: 'ok';
  service: 'smartin-backend';
}

export interface Stop {
  provider: string;
  provider_id: string;
  name: string;
}

export interface Departure {
  source: string;
  fetched_at: string;
  stop: Stop;
  line: string;
  towards: string;
  platform: string | null;
  planned: string;
  /** null: keine Echtzeitprognose (bedeutet nicht "pünktlich") */
  predicted: string | null;
  /** Fahrt fällt aus (aktuell nur bei ÖBB-HAFAS-Daten gesetzt) */
  cancelled?: boolean;
}

export interface Leg {
  origin: Stop;
  destination: Stop;
  /** null bei Fußwegen */
  line: string | null;
  planned_departure: string;
  /** null: keine Echtzeitprognose (bedeutet nicht "pünktlich") */
  predicted_departure: string | null;
  planned_arrival: string;
  predicted_arrival: string | null;
  departure_platform: string | null;
  arrival_platform: string | null;
  walking: boolean;
  cancelled: boolean;
}

export interface Journey {
  source: string;
  fetched_at: string;
  legs: Leg[];
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

/** Vom Nutzer freigegebener Standort; `accuracy` in Metern. */
export interface UserLocation {
  latitude: number;
  longitude: number;
  accuracy: number;
}

/** Antwort von `POST /chat`: `journeys`/`departures` sind unveränderte Providerdaten. */
export interface ChatResponse {
  reply: string;
  journeys: Journey[];
  departures: Departure[];
}
