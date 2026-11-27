import { Router } from "express";
import { getPostgisVersion } from "../db/pool";
import { sendSuccess } from "../utils/response";

export const healthRouter = Router();

healthRouter.get("/", async (_req, res, next) => {
  try {
    let database: { status: "up" | "down"; postgis: string | null; error?: string };
    try {
      database = { status: "up", postgis: await getPostgisVersion() };
    } catch (err) {
      database = {
        status: "down",
        postgis: null,
        error: err instanceof Error ? err.message : "Unknown database error",
      };
    }

    sendSuccess(
      res,
      {
        status: database.status === "up" ? "ok" : "degraded",
        service: "terrascope-api",
        time: new Date().toISOString(),
        database,
      },
      { status: database.status === "up" ? 200 : 503 },
    );
  } catch (err) {
    next(err);
  }
});
