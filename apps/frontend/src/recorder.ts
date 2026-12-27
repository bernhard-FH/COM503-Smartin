const SAMPLE_RATE = 16_000;

export interface Recording {
  /** Beendet die Aufnahme und liefert sie als WAV (16 kHz, mono, 16 Bit). */
  stop(): Promise<Blob>;
  /** Verwirft die Aufnahme und gibt das Mikrofon frei. */
  cancel(): void;
}

/** Mikrofonzugriff gibt es im Browser nur über HTTPS oder auf localhost. */
export const recordingAvailable = () =>
  window.isSecureContext && Boolean(navigator.mediaDevices) && 'MediaRecorder' in window;

export async function startRecording(): Promise<Recording> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  });
  const release = () => stream.getTracks().forEach((track) => track.stop());
  try {
    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    recorder.ondataavailable = (event) => { chunks.push(event.data); };
    const stopped = new Promise<void>((resolve) => { recorder.onstop = () => resolve(); });
    recorder.start();
    const end = () => { if (recorder.state !== 'inactive') recorder.stop(); release(); };
    return {
      stop: async () => { end(); await stopped; return toWav(new Blob(chunks)); },
      cancel: end,
    };
  } catch (error) {
    release();
    throw error;
  }
}

/** Browser nehmen je nach Hersteller WebM oder MP4 auf; WAV ist einheitlich und bei Mistral belegt. */
async function toWav(recorded: Blob): Promise<Blob> {
  // decodeAudioData rechnet auf die Abtastrate des Kontexts um.
  const audio = await new OfflineAudioContext(1, 1, SAMPLE_RATE)
    .decodeAudioData(await recorded.arrayBuffer());
  const samples = audio.getChannelData(0);
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const ascii = (offset: number, text: string) =>
    [...text].forEach((char, i) => view.setUint8(offset + i, char.charCodeAt(0)));
  ascii(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); ascii(8, 'WAVEfmt ');
  view.setUint32(16, 16, true); // Länge des Formatblocks
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, SAMPLE_RATE, true);
  view.setUint32(28, SAMPLE_RATE * 2, true); // Bytes pro Sekunde
  view.setUint16(32, 2, true); // Bytes pro Abtastwert
  view.setUint16(34, 16, true); // Bit
  ascii(36, 'data'); view.setUint32(40, samples.length * 2, true);
  samples.forEach((value, i) =>
    view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, value)) * 0x7fff, true));
  return new Blob([view], { type: 'audio/wav' });
}
