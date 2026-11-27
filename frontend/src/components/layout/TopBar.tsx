import { ChartNoAxesCombined, Database, Layers, Map, Settings } from "lucide-react";

const NAV_ITEMS = [
  { label: "Map", icon: Map, active: true },
  { label: "Analysis", icon: ChartNoAxesCombined, active: false },
  { label: "Datasets", icon: Database, active: false },
] as const;

export default function TopBar() {
  return (
    <header className="flex h-11 shrink-0 items-center justify-between bg-navy px-3 text-paper">
      <div className="flex items-center gap-6">
        <div className="flex items-center gap-2">
          <Layers className="h-5 w-5 text-teal" aria-hidden />
          <span className="text-base font-semibold tracking-tight">TerraScope</span>
        </div>
        <nav aria-label="Primary" className="flex items-center gap-1">
          {NAV_ITEMS.map(({ label, icon: Icon, active }) => (
            <button
              key={label}
              type="button"
              disabled={!active}
              aria-current={active ? "page" : undefined}
              className={[
                "flex h-8 items-center gap-1.5 rounded px-2.5 text-[13px]",
                active ? "bg-teal text-paper" : "cursor-not-allowed text-mute",
              ].join(" ")}
            >
              <Icon className="h-4 w-4" aria-hidden />
              {label}
            </button>
          ))}
        </nav>
      </div>
      <button
        type="button"
        disabled
        aria-label="Settings"
        className="flex h-8 w-8 cursor-not-allowed items-center justify-center rounded text-mute"
      >
        <Settings className="h-4 w-4" aria-hidden />
      </button>
    </header>
  );
}
