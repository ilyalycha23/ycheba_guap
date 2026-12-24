import dotenv from 'dotenv';
import pg from 'pg';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { resolve, dirname } from 'node:path';

export const appDirectory = fileURLToPath(new URL('../', import.meta.url));
dotenv.config({ path: resolve(appDirectory, '.env.local'), quiet: true });
dotenv.config({ path: resolve(appDirectory, '.env'), quiet: true });

export function poolOptions(connectionString, { localTest = false } = {}) {
  if (!connectionString) throw new Error('DATABASE_URL is required');
  const url = new URL(connectionString);
  const loopback = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
  if (localTest && !loopback) throw new Error('Local test requires a loopback PostgreSQL host');
  // Strip URL SSL options: pg must not replace the strict ssl object with sslmode=require.
  for (const key of ['sslmode', 'sslcert', 'sslkey', 'sslrootcert']) url.searchParams.delete(key);
  const caFile = process.env.PG_CA_FILE;
  return {
    connectionString: url.toString(),
    ssl: localTest ? false : {
      rejectUnauthorized: true,
      ...(caFile ? { ca: readFileSync(resolve(appDirectory, caFile), 'utf8') } : {}),
    },
    max: 10, connectionTimeoutMillis: 10000, idleTimeoutMillis: 30000,
    application_name: localTest ? 'coursework_local_test' : 'coursework_api',
  };
}

export function createPool(connectionString = process.env.DATABASE_URL, options = {}) {
  const pool = new pg.Pool(poolOptions(connectionString, options));
  pool.on('error', (error) => console.error('PostgreSQL idle connection error:', error.code || 'CONNECTION_ERROR'));
  return pool;
}

export async function transaction(pool, fn, { readOnly = false } = {}) {
  const client = await pool.connect();
  try {
    await client.query(readOnly ? 'BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY' : 'BEGIN');
    await client.query("SET LOCAL TIME ZONE 'Europe/Moscow'");
    await client.query("SET LOCAL lock_timeout='8s'");
    await client.query("SET LOCAL statement_timeout='20s'");
    const data = await fn(client);
    await client.query('COMMIT');
    return data;
  } catch (error) {
    await client.query('ROLLBACK').catch(() => {});
    throw error;
  } finally { client.release(); }
}

// Side-effect-free import: construct the default pool lazily, never connect on import.
let defaultPool;
export function getPool() { return defaultPool ??= createPool(); }
