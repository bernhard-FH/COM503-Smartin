import { BackendStatus } from './components/BackendStatus';
import { Chat } from './components/Chat';
import { DepartureBoard } from './components/DepartureBoard';
import { JourneySearch } from './components/JourneySearch';
import { OebbDepartures } from './components/OebbDepartures';

export default function App() {
  return <main>
    <span className="label">COM503 · Prototyp</span>
    <h1>Smartin</h1>
    <p className="intro">Deine Assistenz für öffentliche Verkehrsmittel in Wien.</p>
    <section aria-labelledby="status-title">
      <h2 id="status-title">Das Grundgerüst steht.</h2>
      <BackendStatus />
      <p>Im Chat kannst du deine Frage eintippen oder einsprechen.</p>
    </section>
    <section aria-labelledby="chat-title">
      <h2 id="chat-title">Chat</h2>
      <Chat />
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
    <section>
      <a href="/api-docs/">API-Dokumentation öffnen</a>
    </section>
    <footer className="source">
      Datenquellen: Wiener Linien (Open Government Data, CC BY) – Datenquelle: Stadt Wien –
      data.wien.gv.at; ÖBB (HAFAS). Angaben ohne Gewähr, Abfahrtszeiten stammen aus den Quelldaten.
    </footer>
  </main>;
}
