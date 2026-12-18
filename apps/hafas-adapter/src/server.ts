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
    const locations = await hafas.locations(request.query.query, { results: 5 });
    return { locations };
  } catch (error) {
    request.log.warn({ err: error }, 'HAFAS locations request failed');
    return reply.code(502).send({ error: 'Transport provider unavailable' });
  }
});

await server.listen({ host: '0.0.0.0', port: Number(process.env.PORT ?? 3001) });
for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.once(signal, () => { void server.close(); });
}
