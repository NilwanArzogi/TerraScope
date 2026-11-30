import { Router } from "express";
import { datasetsRouter } from "./datasets";
import { healthRouter } from "./health";
import { regionsRouter } from "./regions";

export const apiRouter = Router();

apiRouter.use("/health", healthRouter);
apiRouter.use("/datasets", datasetsRouter);
apiRouter.use("/regions", regionsRouter);