import { Database, Server } from "lucide-react";
import type { HealthState } from "../../hooks/useApiHealth";

const LAND_COVER_CLASSES = [
  "Tree cover",
  "Cropland",
  "Grassland",
  "Water",
  "Built-up area",
  "Bare land",
];

function statusLabel(health: HealthState, part: "api" | "db"): string {
  if (health.phase === "loading") return "Checking";
  if (health.phase === "unreachable") return part === "api" ? "Unreachable" : "Unknown";
  if (part === "api") return "Connected";
  return health.data.database.status === "up"
    ? `PostGIS ${health.data.database.postgis?.split(" ")[0] ?? ""}`.trim()
    : "Down";
}

export default function Sidebar({ health }: { health: HealthState }) {
  return (
    <aside className="flex w-72 shrink-0 flex-col border-r border-mute/40 bg-paper">
      <section className="border-b border-mute/40 p-3">
        <h2 className="mb-2 text-xs font-semibold text-navy">Land-cover layers</h2>
        <ul className="space-y-1.5">
          {LAND_COVER_CLASSES.map((name) => (
            <li key={name} className="flex items-center gap-2 text-[13px] text-mute">
              <input type="checkbox" disabled aria-label={name} className="h-3.5 w-3.5" />
              {name}
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-mute">
          Layers become available after a land-cover dataset is imported.
        </p>
      </section>

      <section className="p-3">
        <h2 className="mb-2 text-xs font-semibold text-navy">Analysis</h2>
        <p className="text-xs text-mute">
          Urban growth and change detection tools are added in a later phase.
        </p>
      </section>

      <section className="mt-auto border-t border-mute/40 p-3">
        <h2 className="mb-2 text-xs font-semibold text-navy">System status</h2>
        <dl className="space-y-1.5 text-[13px]">
          <div className="flex items-center justify-between">
            <dt className="flex items-center gap-1.5 text-mute">
              <Server className="h-3.5 w-3.5" aria-hidden /> API
            </dt>
            <dd>{statusLabel(health, "api")}</dd>
          </div>
          <div className="flex items-center justify-between">
            <dt className="flex items-center gap-1.5 text-mute">
              <Database className="h-3.5 w-3.5" aria-hidden /> Database
            </dt>
            <dd>{statusLabel(health, "db")}</dd>
          </div>
        </dl>
        {health.phase === "unreachable" && (
          <p className="mt-2 text-xs text-mute">
            Start the backend with <code>npm run dev</code> in the backend folder.
          </p>
        )}
        {health.phase === "ready" && health.data.database.status === "down" && (
          <p className="mt-2 text-xs text-mute">
            Start the database with <code>docker compose up -d</code>.
          </p>
        )}
      </section>
    </aside>
  );
}
