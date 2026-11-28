function timeAgo(iso) {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return `${Math.max(0, Math.floor(diff))}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return new Date(iso).toLocaleDateString();
}

export default function EventFeed({ events, emptyText = "No events yet." }) {
  if (!events.length) return <div className="empty-state">{emptyText}</div>;
  return (
    <div className="event-feed">
      {events.map((e) => (
        <div key={e.id} className={`event-row ${e.severity}`}>
          <div style={{ flex: 1 }}>
            <strong style={{ textTransform: "uppercase", fontSize: "0.72rem", color: "var(--ivory-dim)" }}>
              {e.module}
            </strong>
            <div>{e.message}</div>
          </div>
          <div className="event-meta">{timeAgo(e.created_at)}</div>
        </div>
      ))}
    </div>
  );
}
