import Fastify from 'fastify';
import { createHafasClient } from './client.js';

const server = Fastify({ logger: true });
// Opt in explicitly. Merely starting the stack never queries ÖBB.
const hafas = process.env.HAFAS_ENABLED === 'true' ? createHafasClient() : null;

server.get('/health', async () => ({ status: 'ok', service: 'hafas-adapter' }));
server.get<{ Querystring: { query: string } }>('/locations', {
  schema: {
    querystring: {
      type: 'object', additionalProperties: false, required: ['query'],
      properties: { query: { type: 'string', minLength: 2, maxLength: 120 } },
    },
  },
}, async (request, reply) => {
  if (!hafas) return reply.code(503).send({ error: 'HAFAS is disabled; configure access first' });
  try {
    // Nur Haltestellen/Bahnhöfe: Adressen und Points of Interest sind keine Fahrplan-Ziele.
    const locations = await hafas.locations(request.query.query, {
      results: 5, stops: true, addresses: false, poi: false,
    });
    return { locations };
  } catch (error) {
    request.log.warn({ err: error }, 'HAFAS locations request failed');
    return reply.code(502).send({ error: 'Transport provider unavailable' });
  }
});

// POST, damit der Standort des Nutzers nicht über die URL in den Request-Logs landet.
server.post<{
  Body: { latitude: number; longitude: number; distance?: number; results?: number };
}>('/nearby', {
  schema: {
    body: {
      type: 'object', additionalProperties: false, required: ['latitude', 'longitude'],
      properties: {
        latitude: { type: 'number', minimum: -90, maximum: 90 },
        longitude: { type: 'number', minimum: -180, maximum: 180 },
        // Umkreis in Metern
        distance: { type: 'integer', minimum: 1, maximum: 5000, default: 1500 },
        results: { type: 'integer', minimum: 1, maximum: 10, default: 5 },
      },
    },
  },
}, async (request, reply) => {
  if (!hafas) return reply.code(503).send({ error: 'HAFAS is disabled; configure access first' });
  const { latitude, longitude, distance, results } = request.body;
  try {
    const locations = await hafas.nearby({ type: 'location', latitude, longitude }, {
      distance: distance ?? 1500, results: results ?? 5, stops: true, poi: false,
    });
    return { locations };
  } catch (error) {
    // Nur der Fehlercode: die Fehlerdetails können die Anfrage samt Koordinaten enthalten.
    const code = (error as { code?: unknown } | null)?.code;
    request.log.warn({ code }, 'HAFAS nearby request failed');
    return reply.code(502).send({ error: 'Transport provider unavailable' });
  }
});

server.get<{ Querystring: { from: string; to: string; departure?: string; results?: number } }>(
  '/journeys',
  {
    schema: {
      querystring: {
        type: 'object', additionalProperties: false, required: ['from', 'to'],
        properties: {
          // Provider-IDs der Haltestellen, wie sie /locations liefert.
          from: { type: 'string', pattern: '^[0-9]{1,12}$' },
          to: { type: 'string', pattern: '^[0-9]{1,12}$' },
          // ISO-8601 mit Zeitzone/Offset; ohne Angabe gilt "jetzt".
          departure: { type: 'string', format: 'date-time' },
          results: { type: 'integer', minimum: 1, maximum: 5, default: 3 },
        },
      },
    },
  },
  async (request, reply) => {
    if (!hafas) return reply.code(503).send({ error: 'HAFAS is disabled; configure access first' });
    const { from, to, departure, results } = request.query;
    try {
      const journeys = await hafas.journeys(from, to, {
        results: results ?? 3,
        ...(departure ? { departure: new Date(departure) } : {}),
        stopovers: false,
        remarks: false,
        tickets: false,
        scheduledDays: false,
      });
      return {
        journeys: journeys.journeys ?? [],
        realtimeDataUpdatedAt: journeys.realtimeDataUpdatedAt ?? null,
      };
    } catch (error) {
      request.log.warn({ err: error }, 'HAFAS journeys request failed');
      return reply.code(502).send({ error: 'Transport provider unavailable' });
    }
  },
);

server.get<{ Querystring: { stop: string; when?: string; duration?: number; results?: number } }>(
  '/departures',
  {
    schema: {
      querystring: {
        type: 'object', additionalProperties: false, required: ['stop'],
        properties: {
          // Provider-ID der Haltestelle, wie sie /locations liefert.
          stop: { type: 'string', pattern: '^[0-9]{1,12}$' },
          // ISO-8601 mit Zeitzone/Offset; ohne Angabe gilt "jetzt".
          when: { type: 'string', format: 'date-time' },
          duration: { type: 'integer', minimum: 1, maximum: 240, default: 60 },
          results: { type: 'integer', minimum: 1, maximum: 20, default: 10 },
        },
      },
    },
  },
  async (request, reply) => {
    if (!hafas) return reply.code(503).send({ error: 'HAFAS is disabled; configure access first' });
    const { stop, when, duration, results } = request.query;
    try {
      const board = await hafas.departures(stop, {
        duration: duration ?? 60,
        results: results ?? 10,
        ...(when ? { when: new Date(when) } : {}),
        remarks: false,
        subStops: false,
        entrances: false,
        linesOfStops: false,
      });
      return {
        departures: board.departures ?? [],
        realtimeDataUpdatedAt: board.realtimeDataUpdatedAt ?? null,
      };
    } catch (error) {
      request.log.warn({ err: error }, 'HAFAS departures request failed');
      return reply.code(502).send({ error: 'Transport provider unavailable' });
    }
  },
);

await server.listen({ host: '0.0.0.0', port: Number(process.env.PORT ?? 3001) });
for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.once(signal, () => { void server.close(); });
}
