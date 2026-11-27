import { Pool } from "pg";
import { env } from "../config/env";

export const pool = new Pool({
  connectionString: env.DATABASE_URL,
  max: 10,
  connectionTimeoutMillis: 3000,
});

pool.on("error", (err) => {
  console.error("Unexpected PostgreSQL pool error:", err.message);
});

export async function getPostgisVersion(): Promise<string> {
  const result = await pool.query<{ postgis_version: string }>(
    "SELECT PostGIS_Version() AS postgis_version",
  );
  return result.rows[0].postgis_version;
}
