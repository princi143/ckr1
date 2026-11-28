const TITLES = {
  overview: "System Overview",
  gesture: "Hand Gesture Recognition",
  intrusion: "Human Detection & Restricted Zones",
  video: "CCTV Video Upload & Analysis",
  personnel: "Authorized Personnel Registry",
  settings: "Settings",
};

export default function TopBar({ active, backendOnline }) {
  return (
    <header className="topbar">
      <h1>{TITLES[active] || "CHAKRAVYUH"}</h1>
      <div className="status-pill">
        <span className={`status-dot ${backendOnline ? "" : "offline"}`} />
        {backendOnline ? "Backend connected" : "Backend unreachable"}
      </div>
    </header>
  );
}
