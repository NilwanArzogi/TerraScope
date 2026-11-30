import { Router } from "express";
import { z } from "zod";
import { pool } from "../db/pool";
import { asyncHandler } from "../utils/asyncHandler";
import { sendSuccess } from "../utils/response";

export const datasetsRouter = Router();

const listQuery = z.object({
  is_processed: z.enum(["true", "false"]).optional(),
});

datasetsRouter.get(
  "/",
  asyncHandler(async (req, res) => {
    const { is_processed } = listQuery.parse(req.query);
    const result = await pool.query(
      `SELECT id, name, source, source_url, license, data_year, spatial_resolution_m, crs, coverage,
              to_char(processing_date, 'YYYY-MM-DD') AS processing_date,
              is_processed, derived_from_id, notes
       FROM dataset_metadata
       WHERE ($1::boolean IS NULL OR is_processed = $1::boolean)
       ORDER BY is_processed, data_year NULLS LAST, id`,
      [is_processed ?? null],
    );
    sendSuccess(res, result.rows, { meta: { count: result.rowCount } });
  }),
);