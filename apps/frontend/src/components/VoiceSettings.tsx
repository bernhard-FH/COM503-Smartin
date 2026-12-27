import type { VoiceEngine } from '../voice';

const OPTIONS: { value: VoiceEngine; title: string; hint: string }[] = [
  {
    value: 'browser',
    title: 'Browser',
    hint: 'Kostenlos. Qualität je nach Browser; er kann Audio an seinen eigenen Dienst senden.',
  },
  {
    value: 'voxtral',
    title: 'Voxtral (Mistral)',
    hint: 'Die Aufnahme geht über Smartin an Mistral und kann Kosten verursachen. '
      + 'Smartin speichert sie nicht. Höchstens 60 Sekunden je Aufnahme.',
  },
];

export function VoiceSettings({ engine, onChange }: {
  engine: VoiceEngine; onChange: (engine: VoiceEngine) => void;
}) {
  return <div role="radiogroup" aria-labelledby="voice-title">
    {OPTIONS.map(({ value, title, hint }) =>
      <label key={value} className="option">
        <input type="radio" name="voice-engine" value={value} checked={engine === value}
               onChange={() => onChange(value)} />
        <span>{title}<small>{hint}</small></span>
      </label>)}
  </div>;
}
