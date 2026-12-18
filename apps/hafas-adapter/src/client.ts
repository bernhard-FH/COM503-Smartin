import { createClient } from 'hafas-client';
import { profile } from 'hafas-client/p/oebb/index.js';

export function createHafasClient() {
  const userAgent = process.env.HAFAS_USER_AGENT?.trim();
  if (!userAgent) throw new Error('HAFAS_USER_AGENT must identify your project or contact');
  return createClient(profile, userAgent);
}
