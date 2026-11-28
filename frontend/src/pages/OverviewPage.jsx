import { useEffect, useState } from "react";
import { api } from "../api/client";
import StatCard from "../components/StatCard";
import EventFeed from "../components/EventFeed";
import { useEventsFeed } from "../hooks/useEventsFeed";

export default function OverviewPage() {
  const [summary, setSummary] = useState(null);
  const { events } = useEventsFeed(20);

  useEffect(() => {
    let cancelled = false;
    const load = () => api.dashboardSummary().then((d) => !cancelled && setSummary(d)).catch(() => {});
    load();
    const id = setInterval(load, 10000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  const modules = summary?.modules_status || {};

  return (
    <div>
      <div className="grid grid-4" style={{ marginBottom: 20 }}>
        <StatCard label="Events Today" value={summary?.total_events_today ?? "—"} />
        <StatCard label="Active Zones" value={summary?.active_zones ?? "—"} accent="var(--steel)" />
        <StatCard label="Enrolled Personnel" value={summary?.enrolled_personnel ?? "—"} accent="var(--olive)" />
        <StatCard
          label="Critical Alerts"
          value={summary?.recent_critical_events?.length ?? "—"}
          accent="var(--danger)"
        />
      </div>

      <div className="panel-grid">
        <div className="card">
          <h2>Live Alert Feed</h2>
          <EventFeed events={events} emptyText="No activity yet — start a live module to generate events." />
        </div>

        <div className="card">
          <h2>Module Status</h2>
          <table>
            <thead>
              <tr>
                <th>Module</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(modules).map(([name, status]) => (
                <tr key={name}>
                  <td style={{ textTransform: "capitalize" }}>{name}</td>
                  <td>
                    <span className={`badge ${status === "online" ? "online" : "offline"}`}>{status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <h3 style={{ marginTop: 24 }}>About this deployment</h3>
          <p style={{ color: "var(--ivory-dim)", fontSize: "0.85rem", lineHeight: 1.5 }}>
            CHAKRAVYUH runs five CV modules against a FastAPI backend: hand-signal recognition
            (MediaPipe HandLandmarker), YOLOv8n person detection with polygon restricted zones,
            continuous coverage-reliability and human/background motion estimation, CCTV footage
            analysis, and an offline LBPH-based personnel registry. All inference runs locally —
            no cloud APIs or keys.
          </p>
        </div>
      </div>
    </div>
  );
}
