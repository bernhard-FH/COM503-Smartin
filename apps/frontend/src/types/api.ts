export interface HealthResponse {
  status: 'ok';
  service: 'smartin-backend';
}

export interface Stop {
  provider: string;
  provider_id: string;
  name: string;
}

/** Haltestelle mit Luftlinie zum Standort in Metern. */
export interface NearbyStop extends Stop {
  distance_m: number;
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
  /** Fahrtrichtung laut Datenquelle; null, wenn nicht geliefert */
  towards: string | null;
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

/** Abschätzung eines Umstiegs; `to_leg` ist der Index der Anschlussfahrt in `legs`. */
export interface Transfer {
  to_leg: number;
  available_minutes: number;
  walking_minutes: number;
  rating: 'ok' | 'tight' | 'missed' | 'cancelled';
  realtime: boolean;
}

export interface Journey {
  source: string;
  fetched_at: string;
  legs: Leg[];
  transfers: Transfer[];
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
