import { BackendStatus } from './components/BackendStatus';

export default function App() {
  return <main>
    <span className="label">COM503 · Prototyp</span>
    <h1>Smartin</h1>
    <p className="intro">Deine Assistenz für öffentliche Verkehrsmittel in Wien.</p>
    <section aria-labelledby="status-title">
      <h2 id="status-title">Das Grundgerüst steht.</h2>
      <BackendStatus />
      <p>Chat, Verbindungssuche und Spracheingabe werden im nächsten Schritt ergänzt.</p>
      <a href="/api-docs/">API-Dokumentation öffnen</a>
    </section>
  </main>;
}
