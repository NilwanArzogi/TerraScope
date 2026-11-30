import { Router } from "express";
import { z } from "zod";
import { pool } from "../db/pool";
import { asyncHandler } from "../utils/asyncHandler";
import { AppError } from "../utils/errors";
import { round2 } from "../utils/numbers";
import { sendSuccess } from "../utils/response";

export const regionsRouter = Router();

const BUILT_UP_CLASS_ID = 5; 
const idParams = z.object({ id: z.coerce.number().int().positive() });

const listQuery = z.object({
  level: z.enum(["city", "district"]).optional(),
  parent_id: z.coerce.number().int().positive().optional(),
  format: z.enum(["json", "geojson"]).default("json"),
  simplify: z.coerce.number().min(0).max(0.01).default(0.0001), 
  page: z.coerce.number().int().min(1).default(1),
  page_size: z.coerce.number().int().min(1).max(100).default(50),
});

const landCoverQuery = z.object({
  year: z.coerce.number().int().min(2000).max(2100).optional(),
});

async function getRegion(id: number) {
  const result = await pool.query(
    "SELECT id, code, name, level, parent_id, area_ha FROM admin_regions WHERE id = $1",
    [id],
  );
  if (result.rowCount === 0) {
    throw new AppError(404, "REGION_NOT_FOUND", `Region ${id} does not exist`);
  }
  return result.rows[0];
}

regionsRouter.get(
  "/",
  asyncHandler(async (req, res) => {
    const q = listQuery.parse(req.query);
    const filters = [q.level ?? null, q.parent_id ?? null];

    if (q.format === "geojson") {
      const result = await pool.query(
        `SELECT id, code, name, level, parent_id, area_ha,
                ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, $3), 5)::json AS geometry
         FROM admin_regions
         WHERE ($1::text IS NULL OR level = $1) AND ($2::int IS NULL OR parent_id = $2)
         ORDER BY name`,
        [...filters, q.simplify],
      );
      const features = result.rows.map(({ geometry, ...properties }) => ({
        type: "Feature" as const,
        properties,
        geometry,
      }));
      res.json({ type: "FeatureCollection", features });
      return;
    }

    const total = await pool.query(
      `SELECT count(*)::int AS total FROM admin_regions
       WHERE ($1::text IS NULL OR level = $1) AND ($2::int IS NULL OR parent_id = $2)`,
      filters,
    );
    const result = await pool.query(
      `SELECT id, code, name, level, parent_id, area_ha
       FROM admin_regions
       WHERE ($1::text IS NULL OR level = $1) AND ($2::int IS NULL OR parent_id = $2)
       ORDER BY name LIMIT $3 OFFSET $4`,
      [...filters, q.page_size, (q.page - 1) * q.page_size],
    );
    sendSuccess(res, result.rows, {
      meta: { page: q.page, page_size: q.page_size, total: total.rows[0].total },
    });
  }),
);

regionsRouter.get(
  "/:id/statistics",
  asyncHandler(async (req, res) => {
    const { id } = idParams.parse(req.params);
    const region = await getRegion(id);

    const builtUp = await pool.query(
      `SELECT l.year,
              SUM(s.area_ha) AS analysed_ha,
              COALESCE(SUM(s.area_ha) FILTER (WHERE s.class_id = $2), 0) AS built_up_ha
       FROM land_cover_statistics s
       JOIN land_cover_layers l ON l.id = s.layer_id
       WHERE s.region_id = $1
       GROUP BY l.year ORDER BY l.year`,
      [id, BUILT_UP_CLASS_ID],
    );
    const builtUpByYear = new Map<number, number>(builtUp.rows.map((r) => [r.year, r.built_up_ha]));

    const changes = await pool.query(
      `SELECT lf.year AS from_year, lt.year AS to_year,
              COALESCE(SUM(c.area_ha) FILTER (WHERE c.to_class_id = $2 AND c.from_class_id <> $2), 0) AS new_built_up_ha,
              COALESCE(SUM(c.area_ha) FILTER (WHERE c.from_class_id = $2 AND c.to_class_id <> $2), 0) AS built_up_loss_ha,
              COALESCE(SUM(c.area_ha) FILTER (WHERE c.from_class_id = $2 AND c.to_class_id = $2), 0) AS remained_built_up_ha
       FROM change_detection_results c
       JOIN land_cover_layers lf ON lf.id = c.from_layer_id
       JOIN land_cover_layers lt ON lt.id = c.to_layer_id
       WHERE c.region_id = $1
       GROUP BY lf.year, lt.year ORDER BY lf.year, lt.year`,
      [id, BUILT_UP_CLASS_ID],
    );

    sendSuccess(res, {
      region,
      built_up: builtUp.rows.map((r) => ({
        year: r.year,
        built_up_ha: round2(r.built_up_ha),
        analysed_ha: round2(r.analysed_ha),
        built_up_share_pct: r.analysed_ha > 0 ? round2((r.built_up_ha / r.analysed_ha) * 100) : null,
      })),
      changes: changes.rows.map((r) => {
        const from = builtUpByYear.get(r.from_year);
        const to = builtUpByYear.get(r.to_year);
        const net = from !== undefined && to !== undefined ? to - from : null;
        return {
          from_year: r.from_year,
          to_year: r.to_year,
          net_change_ha: net === null ? null : round2(net),
          growth_pct: net === null || !from ? null : round2((net / from) * 100),
          new_built_up_ha: round2(r.new_built_up_ha),
          built_up_loss_ha: round2(r.built_up_loss_ha),
          remained_built_up_ha: round2(r.remained_built_up_ha),
        };
      }),
    });
  }),
);

regionsRouter.get(
  "/:id/land-cover",
  asyncHandler(async (req, res) => {
    const { id } = idParams.parse(req.params);
    const { year } = landCoverQuery.parse(req.query);
    const region = await getRegion(id);

    const result = await pool.query(
      `SELECT l.year, c.id AS class_id, c.code, c.name, s.area_ha
       FROM land_cover_statistics s
       JOIN land_cover_layers l ON l.id = s.layer_id
       JOIN land_cover_classes c ON c.id = s.class_id
       WHERE s.region_id = $1 AND ($2::int IS NULL OR l.year = $2)
       ORDER BY l.year, c.id`,
      [id, year ?? null],
    );

    const totals = new Map<number, number>();
    for (const row of result.rows) totals.set(row.year, (totals.get(row.year) ?? 0) + row.area_ha);

    const years = [...totals.keys()].sort((a, b) => a - b).map((y) => ({
      year: y,
      analysed_ha: round2(totals.get(y) ?? 0),
      classes: result.rows
        .filter((r) => r.year === y)
        .map((r) => ({
          class_id: r.class_id,
          code: r.code,
          name: r.name,
          area_ha: round2(r.area_ha),
          share_pct: round2((r.area_ha / (totals.get(y) as number)) * 100),
        })),
    }));

    sendSuccess(res, { region, years });
  }),
);