import type { ErrorRequestHandler, RequestHandler } from "express";
import { ZodError } from "zod";
import { AppError } from "../utils/errors";
import { sendFailure } from "../utils/response";

export const notFoundHandler: RequestHandler = (req, res) => {
  sendFailure(res, 404, "NOT_FOUND", `Route not found: ${req.method} ${req.originalUrl}`);
};

export const errorHandler: ErrorRequestHandler = (err, _req, res, _next) => {
  if (err instanceof ZodError) {
    sendFailure(res, 400, "VALIDATION_ERROR", "Invalid request parameters", err.flatten());
    return;
  }
  if (err instanceof AppError) {
    sendFailure(res, err.status, err.code, err.message, err.details);
    return;
  }
  console.error(err);
  sendFailure(res, 500, "INTERNAL_ERROR", "Unexpected server error");
};
