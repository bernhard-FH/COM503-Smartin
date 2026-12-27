import { useState } from 'react';
import { BackendStatus } from './BackendStatus';
import { DepartureBoard } from './DepartureBoard';
import { JourneySearch } from './JourneySearch';
import { OebbDepartures } from './OebbDepartures';
import { VoiceSettings } from './VoiceSettings';
import type { VoiceEngine } from '../voice';

/** Aufklappbarer Bereich: Backend-Status, Spracherkennung, direkte Abfragen ohne KI und API-Dokumentation. */
export function MoreSettings({ voiceEngine, onVoiceEngineChange }: {
  voiceEngine: VoiceEngine; onVoiceEngineChange: (engine: VoiceEngine) => void;
}) {
  const [open, setOpen] = useState(false);
  return <details className="settings" onToggle={(e) => {
    // Nur der Bereich selbst zählt, nicht aufklappbare Elemente darin.
    if (e.target === e.currentTarget) setOpen(e.currentTarget.open);
  }}>
    <summary>Weitere Einstellungen</summary>
    <section aria-labelledby="status-title">
      <h2 id="status-title">Backend-Status</h2>
      {open && <BackendStatus />}
    </section>
    <section aria-labelledby="voice-title">
      <h2 id="voice-title">Spracherkennung</h2>
      <VoiceSettings engine={voiceEngine} onChange={onVoiceEngineChange} />
    </section>
    <section aria-labelledby="departures-title">
      <h2 id="departures-title">Abfahrten (Wiener Linien)</h2>
      <DepartureBoard />
    </section>
    <section aria-labelledby="journeys-title">
      <h2 id="journeys-title">Verbindungen (ÖBB)</h2>
      <JourneySearch />
    </section>
    <section aria-labelledby="oebb-departures-title">
      <h2 id="oebb-departures-title">Abfahrten (ÖBB)</h2>
      <OebbDepartures />
    </section>
    <section aria-labelledby="api-docs-title">
      <h2 id="api-docs-title">API-Dokumentation</h2>
      <a href="/api-docs/">API-Dokumentation öffnen</a>
    </section>
  </details>;
}
