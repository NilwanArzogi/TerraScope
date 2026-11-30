import { Router } from "express";
import { changeDetectionRouter } from "./changeDetection";
import { datasetsRouter } from "./datasets";
import { healthRouter } from "./health";
import { landCoverRouter } from "./landCover";
import { regionsRouter } from "./regions";
import { urbanGrowthRouter } from "./urbanGrowth";

export const apiRouter = Router();

apiRouter.use("/health", healthRouter);
apiRouter.use("/datasets", datasetsRouter);
apiRouter.use("/regions", regionsRouter);
apiRouter.use("/land-cover", landCoverRouter);
apiRouter.use("/urban-growth", urbanGrowthRouter);
apiRouter.use("/change-detection", changeDetectionRouter);
