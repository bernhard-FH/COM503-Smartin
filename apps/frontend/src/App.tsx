import { useState } from 'react';
import { Chat } from './components/Chat';
import { MoreSettings } from './components/MoreSettings';
import { loadVoiceEngine, saveVoiceEngine, type VoiceEngine } from './voice';

export default function App() {
  const [voiceEngine, setVoiceEngine] = useState(loadVoiceEngine);
  function changeVoiceEngine(engine: VoiceEngine) {
    setVoiceEngine(engine);
    saveVoiceEngine(engine);
  }
  return <main>
    <span className="label">COM503 · Prototyp</span>
    <h1>Smartin</h1>
    <p className="intro">Dein KI-Routenplaner für öffentliche Verkehrsmittel in Wien</p>
    <section aria-labelledby="chat-title">
      <h2 id="chat-title">Chat</h2>
      <p>Im Chat kannst du deine Frage eintippen oder einsprechen.</p>
      <Chat voiceEngine={voiceEngine} />
    </section>
    <MoreSettings voiceEngine={voiceEngine} onVoiceEngineChange={changeVoiceEngine} />
    <footer className="source">
      Datenquellen: Wiener Linien (Open Government Data, CC BY) – Datenquelle: Stadt Wien –
      data.wien.gv.at; ÖBB (HAFAS). Angaben ohne Gewähr, Abfahrtszeiten stammen aus den Quelldaten.
    </footer>
  </main>;
}
