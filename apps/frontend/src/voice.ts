/** Womit Sprache in Text umgewandelt wird. */
export type VoiceEngine = 'browser' | 'voxtral';

const KEY = 'smartin.voiceEngine';

/** Standard ist der Browser: Voxtral kostet und wird nur auf ausdrückliche Auswahl verwendet. */
export function loadVoiceEngine(): VoiceEngine {
  try {
    return localStorage.getItem(KEY) === 'voxtral' ? 'voxtral' : 'browser';
  } catch {
    return 'browser';
  }
}

export function saveVoiceEngine(engine: VoiceEngine) {
  try { localStorage.setItem(KEY, engine); } catch { /* Speicher gesperrt: gilt nur bis zum Neuladen */ }
}
