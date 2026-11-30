import { Router } from "express";
import { z } from "zod";
import { resolveYears, yearsQuery } from "../db/layers";
import { pool } from "../db/pool";
import { asyncHandler } from "../utils/asyncHandler";
import { round2 } from "../utils/numbers";
import { sendSuccess } from "../utils/response";

export const urbanGrowthRouter = Router();

const BUILT_UP_CLASS_ID = 5;

const query = yearsQuery.extend({
  level: z.enum(["city", "district"]).default("district"),
  region_id: z.coerce.number().int().positive().optional(),
  sort: z.enum(["new_built_up_ha", "net_change_ha", "growth_pct", "name"]).default("new_built_up_ha"),
});

urbanGrowthRouter.get(
  "/",
  asyncHandler(async (req, res) => {
    const q = query.parse(req.query);
    const { from, to } = await resolveYears(q.from_year, q.to_year);

    const result = await pool.query(
      `WITH built AS (
         SELECT s.region_id,
                SUM(s.area_ha) FILTER (WHERE l.year = $1) AS built_from,
                SUM(s.area_ha) FILTER (WHERE l.year = $2) AS built_to
         FROM land_cover_statistics s
         JOIN land_cover_layers l ON l.id = s.layer_id
         WHERE s.class_id = $5
         GROUP BY s.region_id
       ), change AS (
         SELECT c.region_id,
                SUM(c.area_ha) FILTER (WHERE c.to_class_id = $5 AND c.from_class_id <> $5) AS new_ha,
                SUM(c.area_ha) FILTER (WHERE c.from_class_id = $5 AND c.to_class_id <> $5) AS loss_ha,
                SUM(c.area_ha) FILTER (WHERE c.from_class_id = $5 AND c.to_class_id = $5) AS remained_ha
         FROM change_detection_results c
         JOIN land_cover_layers lf ON lf.id = c.from_layer_id
         JOIN land_cover_layers lt ON lt.id = c.to_layer_id
         WHERE lf.year = $1 AND lt.year = $2
         GROUP BY c.region_id
       )
       SELECT r.id, r.code, r.name, r.level, r.area_ha,
              COALESCE(b.built_from, 0) AS built_from, COALESCE(b.built_to, 0) AS built_to,
              COALESCE(ch.new_ha, 0) AS new_ha, COALESCE(ch.loss_ha, 0) AS loss_ha,
              COALESCE(ch.remained_ha, 0) AS remained_ha
       FROM admin_regions r
       LEFT JOIN built b ON b.region_id = r.id
       LEFT JOIN change ch ON ch.region_id = r.id
       WHERE r.level = $3 AND ($4::int IS NULL OR r.id = $4)`,
      [from, to, q.level, q.region_id ?? null, BUILT_UP_CLASS_ID],
    );

    const rows = result.rows.map((r) => {
      const net = r.built_to - r.built_from;
      return {
        region_id: r.id,
        code: r.code,
        name: r.name,
        level: r.level,
        region_area_ha: r.area_ha,
        built_up_from_ha: round2(r.built_from),
        built_up_to_ha: round2(r.built_to),
        net_change_ha: round2(net),
        growth_pct: r.built_from > 0 ? round2((net / r.built_from) * 100) : null,
        new_built_up_ha: round2(r.new_ha),
        built_up_loss_ha: round2(r.loss_ha),
        remained_built_up_ha: round2(r.remained_ha),
      };
    });

    rows.sort((a, b) =>
      q.sort === "name" ? a.name.localeCompare(b.name) : (b[q.sort] ?? -Infinity) - (a[q.sort] ?? -Infinity),
    );

    sendSuccess(res, { from_year: from, to_year: to, regions: rows }, { meta: { count: rows.length } });
  }),
);