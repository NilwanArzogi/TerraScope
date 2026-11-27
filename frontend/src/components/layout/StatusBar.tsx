import type { HealthState } from "../../hooks/useApiHealth";

export default function StatusBar({ health }: { health: HealthState }) {
  const apiText =
    health.phase === "ready"
      ? health.data.database.status === "up"
        ? "API and database online"
        : "API online, database down"
      : health.phase === "loading"
        ? "Checking API"
        : "API offline";

  return (
    <footer className="flex h-7 shrink-0 items-center justify-between bg-navy px-3 text-xs text-mute">
      <div className="flex items-center gap-4">
        <span>Lon, Lat: --, --</span>
        <span>Zoom: --</span>
        <span>CRS: EPSG:4326</span>
      </div>
      <div className="flex items-center gap-4">
        <span>Dataset: none loaded</span>
        <span>{apiText}</span>
      </div>
    </footer>
  );
}
