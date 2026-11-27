import { useEffect, useState } from "react";
import { apiGet } from "../lib/api";

export interface HealthData {
  status: "ok" | "degraded";
  service: string;
  time: string;
  database: { status: "up" | "down"; postgis: string | null; error?: string };
}

export type HealthState =
  | { phase: "loading" }
  | { phase: "ready"; data: HealthData }
  | { phase: "unreachable"; message: string };

const POLL_INTERVAL_MS = 15_000;

export function useApiHealth(): HealthState {
  const [state, setState] = useState<HealthState>({ phase: "loading" });

  useEffect(() => {
    const controller = new AbortController();

    async function check() {
      try {
        const body = await apiGet<HealthData>("/api/health", controller.signal);
        if (body.success) setState({ phase: "ready", data: body.data });
        else setState({ phase: "unreachable", message: body.error.message });
      } catch (err) {
        if (controller.signal.aborted) return;
        setState({
          phase: "unreachable",
          message: err instanceof Error ? err.message : "API is not reachable",
        });
      }
    }

    void check();
    const timer = window.setInterval(check, POLL_INTERVAL_MS);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, []);

  return state;
}
