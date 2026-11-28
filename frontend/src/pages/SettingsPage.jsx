import { useEffect, useState } from "react";
import { api } from "../api/client";

export default function SettingsPage() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setError(e.message));
  }, []);

  return (
    <div className="grid grid-2">
      <div className="card">
        <h2>Backend Connection</h2>
        <p style={{ color: "var(--ivory-dim)" }}>API base URL: <code>{api.baseUrl}</code></p>
        {health && (
          <p>
            <span className="badge online">{health.status}</span> {health.app} v{health.version}
          </p>
        )}
        {error && <p style={{ color: "var(--danger)" }}>Could not reach backend: {error}</p>}
        <p style={{ fontSize: "0.82rem", color: "var(--ivory-dim)" }}>
          To point the dashboard at a different backend host, set <code>VITE_API_BASE_URL</code> in
          <code> frontend/.env</code> and restart <code>npm run dev</code>.
        </p>
      </div>

      <div className="card">
        <h2>Detection Tuning</h2>
        <p style={{ fontSize: "0.82rem", color: "var(--ivory-dim)" }}>
          These are set via environment variables before starting the backend (see <code>backend/.env.example</code>):
        </p>
        <table>
          <tbody>
            <tr><td><code>CKR_PERSON_CONF</code></td><td>Minimum YOLO person-detection confidence (default 0.45)</td></tr>
            <tr><td><code>CKR_FACE_CONF</code></td><td>Max LBPH distance to count as an authorized match (default 70.0, lower = stricter)</td></tr>
            <tr><td><code>CKR_GESTURE_CONF</code></td><td>Minimum MediaPipe hand-detection confidence (default 0.6)</td></tr>
            <tr><td><code>CKR_VIDEO_SAMPLE_N</code></td><td>Analyze every Nth frame in uploaded video (default 5)</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
