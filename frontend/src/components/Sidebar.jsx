const NAV_ITEMS = [
  { key: "overview", label: "Overview", icon: "◈" },
  { key: "gesture", label: "Hand Signals", icon: "✋" },
  { key: "intrusion", label: "Intrusion & Zones", icon: "⛶" },
  { key: "coverage", label: "Coverage Map", icon: "◪" },
  { key: "video", label: "CCTV Analysis", icon: "▶" },
  { key: "personnel", label: "Personnel", icon: "🛡" },
  { key: "settings", label: "Settings", icon: "⚙" },
];

export default function Sidebar({ active, onNavigate }) {
  return (
    <nav className="sidebar">
      <div className="sidebar-brand">
        CHAKRAVYUH
        <span>AI Perimeter Security</span>
      </div>
      {NAV_ITEMS.map((item) => (
        <button
          key={item.key}
          className={`nav-item ${active === item.key ? "active" : ""}`}
          onClick={() => onNavigate(item.key)}
        >
          <span>{item.icon}</span>
          <span>{item.label}</span>
        </button>
      ))}
    </nav>
  );
}
