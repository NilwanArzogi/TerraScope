import MapPlaceholder from "./components/map/MapPlaceholder";
import Sidebar from "./components/layout/Sidebar";
import StatusBar from "./components/layout/StatusBar";
import TopBar from "./components/layout/TopBar";
import { useApiHealth } from "./hooks/useApiHealth";

export default function App() {
  const health = useApiHealth();

  return (
    <div className="flex h-full flex-col">
      <TopBar />
      <div className="flex min-h-0 flex-1">
        <Sidebar health={health} />
        <MapPlaceholder />
      </div>
      <StatusBar health={health} />
    </div>
  );
}
