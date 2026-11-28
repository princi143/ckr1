import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";
import OverviewPage from "./pages/OverviewPage";
import GesturePage from "./pages/GesturePage";
import IntrusionPage from "./pages/IntrusionPage";
import CoveragePage from "./pages/CoveragePage";
import VideoPage from "./pages/VideoPage";
import PersonnelPage from "./pages/PersonnelPage";
import SettingsPage from "./pages/SettingsPage";
import { api } from "./api/client";

const PAGES = {
  overview: OverviewPage,
  gesture: GesturePage,
  intrusion: IntrusionPage,
  coverage: CoveragePage,
  video: VideoPage,
  personnel: PersonnelPage,
  settings: SettingsPage,
};

export default function App() {
  const [active, setActive] = useState("overview");
  const [backendOnline, setBackendOnline] = useState(null);

  useEffect(() => {
    const check = () => api.health().then(() => setBackendOnline(true)).catch(() => setBackendOnline(false));
    check();
    const id = setInterval(check, 8000);
    return () => clearInterval(id);
  }, []);

  const Page = PAGES[active] || OverviewPage;

  return (
    <div className="app-shell">
      <Sidebar active={active} onNavigate={setActive} />
      <TopBar active={active} backendOnline={backendOnline} />
      <main className="main-content">
        {backendOnline === false ? (
          <div className="card">
            <h2>Backend unreachable</h2>
            <p>
              Could not reach the CHAKRAVYUH API at <code>{api.baseUrl}</code>. Make sure the backend is
              running (see <code>backend/README</code> or run <code>uvicorn app.main:app --reload</code>
              {" "}from the <code>backend/</code> directory), then this page will reconnect automatically.
            </p>
          </div>
        ) : (
          <Page />
        )}
      </main>
    </div>
  );
}
