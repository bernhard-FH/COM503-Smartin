/** So viele Abfahrten zeigen Chat und Abfahrtslisten höchstens an. */
export const SHOWN_DEPARTURES = 3;

const timeFormat = new Intl.DateTimeFormat('de-AT', {
  hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Vienna',
});
const dateFormat = new Intl.DateTimeFormat('de-AT', {
  weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'Europe/Vienna',
});
const stampFormat = new Intl.DateTimeFormat('de-AT', {
  hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'Europe/Vienna',
});

export const time = (iso: string) => timeFormat.format(new Date(iso));
export const date = (iso: string) => dateFormat.format(new Date(iso));
export const stamp = (iso: string) => stampFormat.format(new Date(iso));

/** Prognose weicht (auf die Minute) vom Plan ab. null-Prognose gilt NICHT als pünktlich. */
export const isDelayed = (planned: string, predicted: string | null) =>
  predicted !== null && time(predicted) !== time(planned);

/** Linie ohne Zugnummer: „S 2 (Zug-Nr. 22773)“ wird zu „S 2“. */
export const lineName = (line: string) => line.replace(/\s*\(Zug-Nr\.[^)]*\)$/, '');

export function message(error: unknown): string {
  return error instanceof Error ? error.message : 'Unbekannter Fehler';
}
