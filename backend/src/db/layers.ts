import { z } from "zod";
import { pool } from "./pool";
import { AppError } from "../utils/errors";

export const yearsQuery = z.object({
  from_year: z.coerce.number().int().optional(),
  to_year: z.coerce.number().int().optional(),
});

export async function getAvailableYears(): Promise<number[]> {
  const result = await pool.query("SELECT DISTINCT year FROM land_cover_layers ORDER BY year");
  return result.rows.map((r) => r.year as number);
}

export async function resolveYears(fromYear?: number, toYear?: number) {
  const years = await getAvailableYears();
  if (years.length < 2) {
    throw new AppError(404, "NO_DATA", "At least two land-cover years are needed for this analysis");
  }
  const from = fromYear ?? years[0];
  const to = toYear ?? years[years.length - 1];
  for (const year of [from, to]) {
    if (!years.includes(year)) {
      throw new AppError(404, "YEAR_NOT_AVAILABLE", `No land-cover data for ${year}`, { available_years: years });
    }
  }
  if (from >= to) {
    throw new AppError(400, "INVALID_YEAR_RANGE", "from_year must be earlier than to_year");
  }
  return { from, to };
}

export async function getDefaultRegionId(): Promise<number> {
  const result = await pool.query("SELECT id FROM admin_regions WHERE level = 'city' ORDER BY id LIMIT 1");
  if (result.rowCount === 0) throw new AppError(404, "NO_DATA", "No regions have been loaded yet");
  return result.rows[0].id;
}