import { MapPin } from "lucide-react";

export default function MapPlaceholder() {
  return (
    <main className="relative flex-1 bg-navy/10" aria-label="Map area">
      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-center">
        <MapPin className="h-6 w-6 text-teal" aria-hidden />
        <p className="text-sm font-medium">Map viewport</p>
        <p className="max-w-xs text-xs text-mute">
          The interactive map is added in Phase 3, after the first land-cover dataset has been
          processed and imported.
        </p>
      </div>
    </main>
  );
}
