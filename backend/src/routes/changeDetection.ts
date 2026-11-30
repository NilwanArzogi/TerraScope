import { Router } from "express";
import { z } from "zod";
import { getDefaultRegionId, resolveYears, yearsQuery } from "../db/layers";
import { pool } from "../db/pool";
import { asyncHandler } from "../utils/asyncHandler";
import { AppError } from "../utils/errors";
import { round2 } from "../utils/numbers";
import { sendSuccess } from "../utils/response";

export const changeDetectionRouter = Router();

const BUILT_UP_CLASS_ID = 5;

const baseQuery = yearsQuery.extend({
  region_id: z.coerce.number().int().positive().optional(),
});

changeDetectionRouter.get(
  "/",
  asyncHandler(async (req, res) => {
    const q = baseQuery.parse(req.query);
    const { from, to } = await resolveYears(q.from_year, q.to_year);
    const regionId = q.region_id ?? (await getDefaultRegionId());

    const region = await pool.query("SELECT id, code, name, level FROM admin_regions WHERE id = $1", [regionId]);
    if (region.rowCount === 0) throw new AppError(404, "REGION_NOT_FOUND", `Region ${regionId} does not exist`);

    const result = await pool.query(
      `SELECT cf.id AS from_id, cf.code AS from_code, cf.name AS from_name,
              ct.id AS to_id, ct.code AS to_code, ct.name AS to_name, c.area_ha
       FROM change_detection_results c
       JOIN land_cover_layers lf ON lf.id = c.from_layer_id
       JOIN land_cover_layers lt ON lt.id = c.to_layer_id
       JOIN land_cover_classes cf ON cf.id = c.from_class_id
       JOIN land_cover_classes ct ON ct.id = c.to_class_id
       WHERE c.region_id = $1 AND lf.year = $2 AND lt.year = $3
       ORDER BY c.area_ha DESC`,
      [regionId, from, to],
    );

    const summary = { new_built_up_ha: 0, remained_built_up_ha: 0, built_up_loss_ha: 0, other_transition_ha: 0, unchanged_non_built_ha: 0 };
    for (const r of result.rows) {
      const fromBuilt = r.from_id === BUILT_UP_CLASS_ID;
      const toBuilt = r.to_id === BUILT_UP_CLASS_ID;
      if (!fromBuilt && toBuilt) summary.new_built_up_ha += r.area_ha;
      else if (fromBuilt && toBuilt) summary.remained_built_up_ha += r.area_ha;
      else if (fromBuilt && !toBuilt) summary.built_up_loss_ha += r.area_ha;
      else if (r.from_id !== r.to_id) summary.other_transition_ha += r.area_ha;
      else summary.unchanged_non_built_ha += r.area_ha;
    }

    sendSuccess(res, {
      region: region.rows[0],
      from_year: from,
      to_year: to,
      summary: Object.fromEntries(Object.entries(summary).map(([k, v]) => [k, round2(v)])),
      transitions: result.rows.map((r) => ({
        from_class: { id: r.from_id, code: r.from_code, name: r.from_name },
        to_class: { id: r.to_id, code: r.to_code, name: r.to_name },
        area_ha: round2(r.area_ha),
      })),
    });
  }),
);

const polygonsQuery = baseQuery.extend({
  change_type: z.enum(["new_built_up", "built_up_loss"]).optional(),
  simplify: z.coerce.number().min(0).max(0.001).default(0.00001), 
});

changeDetectionRouter.get(
  "/polygons",
  asyncHandler(async (req, res) => {
    const q = polygonsQuery.parse(req.query);
    const { from, to } = await resolveYears(q.from_year, q.to_year);

    const result = await pool.query(
      `SELECT p.id, p.change_type, p.region_id, r.name AS region_name,
              cf.code AS from_class, ct.code AS to_class, p.area_ha,
              ST_AsGeoJSON(ST_SimplifyPreserveTopology(p.geom, $5), 6)::json AS geometry
       FROM change_polygons p
       JOIN land_cover_layers lf ON lf.id = p.from_layer_id
       JOIN land_cover_layers lt ON lt.id = p.to_layer_id
       JOIN admin_regions r ON r.id = p.region_id
       JOIN land_cover_classes cf ON cf.id = p.from_class_id
       JOIN land_cover_classes ct ON ct.id = p.to_class_id
       WHERE lf.year = $1 AND lt.year = $2
         AND ($3::text IS NULL OR p.change_type = $3)
         AND ($4::int IS NULL OR p.region_id = $4 OR r.parent_id = $4)`,
      [from, to, q.change_type ?? null, q.region_id ?? null, q.simplify],
    );

    res.json({
      type: "FeatureCollection",
      from_year: from,
      to_year: to,
      attribution: "Land cover: Impact Observatory/Esri/Microsoft (CC BY 4.0). Boundaries: (c) OpenStreetMap contributors (ODbL).",
      features: result.rows.map(({ geometry, ...properties }) => ({ type: "Feature", properties, geometry })),
    });
  }),
);