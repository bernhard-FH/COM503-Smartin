import type { HealthResponse } from '../types/api';

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(/\/$/, '');

export async function getHealth(signal: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${baseUrl}/health`, { signal });
  if (!response.ok) throw new Error(`Backend meldet HTTP ${response.status}`);
  const payload: unknown = await response.json();
  if (!payload || typeof payload !== 'object' ||
      !('status' in payload) || payload.status !== 'ok' ||
      !('service' in payload) || payload.service !== 'smartin-backend') {
    throw new Error('Unerwartete Backend-Antwort');
  }
  return payload as HealthResponse;
}
