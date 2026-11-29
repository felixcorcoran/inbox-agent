import "server-only";
import { Pool } from "pg";

// One pool per server instance. Neon's pooler (PgBouncer) pools on its side,
// so this one stays small; on Vercel each function instance gets its own.
const globalForPool = globalThis as unknown as { authPool?: Pool };

export const pool =
  globalForPool.authPool ??
  new Pool({
    connectionString: process.env.DATABASE_URL,
    max: 3,
    idleTimeoutMillis: 10_000,
    connectionTimeoutMillis: 5_000,
  });

if (process.env.NODE_ENV !== "production") globalForPool.authPool = pool;
