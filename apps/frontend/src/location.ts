import type { UserLocation } from './types/api';

/** Ein höchstens eine Minute alter Standort genügt, um die nächste Haltestelle zu finden. */
const OPTIONS: PositionOptions = { enableHighAccuracy: true, timeout: 10_000, maximumAge: 60_000 };

/** Browser geben den Standort nur über HTTPS oder auf localhost frei. */
export const locationAvailable = () => window.isSecureContext && 'geolocation' in navigator;

export function getLocation(): Promise<UserLocation> {
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve({
        latitude: coords.latitude, longitude: coords.longitude, accuracy: coords.accuracy,
      }),
      (error) => reject(new Error(locationErrorMessage(error.code))),
      OPTIONS,
    );
  });
}

function locationErrorMessage(code: number): string {
  switch (code) {
    case 1: // PERMISSION_DENIED
      return 'Standortzugriff wurde verweigert. Prüfe die Browserberechtigungen oder nenne eine Haltestelle.';
    case 3: // TIMEOUT
      return 'Die Standortbestimmung hat zu lange gedauert. Versuche es erneut oder nenne eine Haltestelle.';
    default:
      return 'Dein Standort konnte nicht ermittelt werden. Nenne stattdessen eine Haltestelle.';
  }
}
