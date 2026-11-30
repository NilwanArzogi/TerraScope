import { Router } from "express";
import { z } from "zod";
import { pool } from "../db/pool";
import { asyncHandler } from "../utils/asyncHandler";
import { sendSuccess } from "../utils/response";

export const landCoverRouter = Router();

landCoverRouter.get(
  "/",
  asyncHandler(async (_req, res) => {
    const classes = await pool.query("SELECT id, code, name FROM land_cover_classes ORDER BY id");
    const layers = await pool.query(
      `SELECT l.id, l.year, d.id AS dataset_id, d.name AS dataset_name, d.source, d.license,
              d.spatial_resolution_m, d.crs
       FROM land_cover_layers l
       JOIN dataset_metadata d ON d.id = l.dataset_id
       ORDER BY l.year`,
    );
    sendSuccess(res, { classes: classes.rows, layers: layers.rows });
  }),
);

const statisticsQuery = z.object({
  year: z.coerce.number().int().optional(),
  level: z.enum(["city", "district"]).optional(),
  region_id: z.coerce.number().int().positive().optional(),
});

landCoverRouter.get(
  "/statistics",
  asyncHandler(async (req, res) => {
    const q = statisticsQuery.parse(req.query);
    const result = await pool.query(
      `SELECT r.id AS region_id, r.name AS region_name, r.level, l.year,
              c.id AS class_id, c.code AS class_code, c.name AS class_name, s.area_ha
       FROM land_cover_statistics s
       JOIN admin_regions r ON r.id = s.region_id
       JOIN land_cover_layers l ON l.id = s.layer_id
       JOIN land_cover_classes c ON c.id = s.class_id
       WHERE ($1::int IS NULL OR l.year = $1)
         AND ($2::text IS NULL OR r.level = $2)
         AND ($3::int IS NULL OR r.id = $3)
       ORDER BY r.name, l.year, c.id`,
      [q.year ?? null, q.level ?? null, q.region_id ?? null],
    );
    sendSuccess(res, result.rows, { meta: { count: result.rowCount } });
  }),
);