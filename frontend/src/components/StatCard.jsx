export default function StatCard({ label, value, accent }) {
  return (
    <div className="stat-card" style={accent ? { borderLeftColor: accent } : undefined}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}
