import type { ReactNode } from 'react';

/** `**fett**` als <strong>, `*kursiv*` als <em>; alles andere bleibt Text (kein HTML aus der Modellantwort). */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/g).map((part, i) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4
      ? <strong key={i}>{part.slice(2, -2)}</strong>
      : /^\*[^*]+\*$/.test(part) ? <em key={i}>{part.slice(1, -1)}</em> : part);
}

/**
 * Minimale, sichere Darstellung der Modellantwort: Absätze, Aufzählungen (`- `/`* `),
 * Überschriften (`#`) und Fettdruck. Es wird nie HTML eingesetzt.
 */
export function ChatText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let items: string[] = [];
  const flush = () => {
    if (items.length === 0) return;
    const list = items;
    items = [];
    blocks.push(<ul key={`ul-${blocks.length}`}>{list.map((item, i) => <li key={i}>{inline(item)}</li>)}</ul>);
  };
  for (const raw of text.split('\n')) {
    const line = raw.trim();
    const bullet = /^(?:[-*•]\s+)+(.*)$/.exec(line);
    if (bullet) { items.push(bullet[1]); continue; }
    flush();
    if (!line || /^[-–—_*]{3,}$/.test(line)) continue;
    const heading = /^#{1,6}\s+(.*)$/.exec(line);
    blocks.push(heading
      ? <p key={blocks.length}><strong>{inline(heading[1])}</strong></p>
      : <p key={blocks.length}>{inline(line)}</p>);
  }
  flush();
  return <>{blocks}</>;
}
