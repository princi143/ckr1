import { useCallback, useEffect, useRef, useState } from "react";
import CameraView from "../components/CameraView";
import { useWebcam } from "../hooks/useWebcam";
import { useLiveWebSocket } from "../hooks/useLiveWebSocket";
import { api } from "../api/client";

export default function PersonnelPage() {
  const [personnel, setPersonnel] = useState([]);
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [badgeId, setBadgeId] = useState("");
  const [enrolling, setEnrolling] = useState(false);
  const fileInputRef = useRef(null);

  const { videoRef, status, error, start, stop, captureFrameBase64 } = useWebcam();
  const [faces, setFaces] = useState([]);
  const facesRef = useRef([]);
  const loopRef = useRef(null);

  const refresh = () => api.listPersonnel().then(setPersonnel).catch(() => {});
  useEffect(() => {
    refresh();
  }, []);

  const ws = useLiveWebSocket(api.wsUrl("/api/personnel/ws"), {
    onMessage: (data) => {
      facesRef.current = data.faces || [];
      setFaces(data.faces || []);
    },
  });

  const startStreaming = useCallback(() => {
    ws.connect();
    const tick = () => {
      const frame = captureFrameBase64(0.75);
      if (frame) ws.send({ image_base64: frame, source: "webcam-0" });
      loopRef.current = setTimeout(tick, 250);
    };
    loopRef.current = setTimeout(tick, 300);
  }, [captureFrameBase64, ws]);

  useEffect(() => () => clearTimeout(loopRef.current), []);

  const handleStart = async () => {
    await start();
    startStreaming();
  };
  const handleStop = () => {
    clearTimeout(loopRef.current);
    ws.disconnect();
    stop();
    setFaces([]);
  };

  const drawOverlay = useCallback((ctx, w, h) => {
    for (const f of facesRef.current) {
      const [x, y, fw, fh] = f.box_xywh;
      ctx.strokeStyle = f.is_authorized ? "#6c9a52" : "#c8963f";
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, fw, fh);
      ctx.fillStyle = ctx.strokeStyle;
      ctx.font = "13px sans-serif";
      const label = f.is_authorized ? f.name || "AUTHORIZED" : "UNVERIFIED";
      ctx.fillText(label, x, Math.max(12, y - 6));
    }
  }, []);

  const handleEnroll = async (e) => {
    e.preventDefault();
    const files = fileInputRef.current?.files;
    if (!name.trim() || !files?.length) return;
    setEnrolling(true);
    try {
      const formData = new FormData();
      formData.append("name", name.trim());
      formData.append("role", role.trim());
      formData.append("badge_id", badgeId.trim());
      Array.from(files).forEach((f) => formData.append("photos", f));
      await api.enrollPersonnel(formData);
      setName("");
      setRole("");
      setBadgeId("");
      fileInputRef.current.value = "";
      refresh();
    } catch (err) {
      alert(`Enrollment failed: ${err.message}`);
    } finally {
      setEnrolling(false);
    }
  };

  return (
    <div className="panel-grid">
      <div className="card">
        <div className="toolbar">
          {status !== "running" ? (
            <button className="btn" onClick={handleStart}>
              Start Verification Camera
            </button>
          ) : (
            <button className="btn btn-danger" onClick={handleStop}>
              Stop Camera
            </button>
          )}
          {error && <span style={{ color: "var(--danger)" }}>{error}</span>}
        </div>
        <CameraView videoRef={videoRef} drawOverlay={drawOverlay} />

        <h3 style={{ marginTop: 20 }}>Enroll New Personnel</h3>
        <form onSubmit={handleEnroll}>
          <div className="field">
            <label>Full name</label>
            <input type="text" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div className="grid grid-2">
            <div className="field">
              <label>Role</label>
              <input type="text" value={role} onChange={(e) => setRole(e.target.value)} placeholder="e.g. Guard" />
            </div>
            <div className="field">
              <label>Badge ID</label>
              <input type="text" value={badgeId} onChange={(e) => setBadgeId(e.target.value)} placeholder="e.g. B-004" />
            </div>
          </div>
          <div className="field">
            <label>Enrollment photo(s) — face clearly visible</label>
            <input type="file" ref={fileInputRef} accept="image/*" multiple required />
          </div>
          <button className="btn btn-olive" type="submit" disabled={enrolling}>
            {enrolling ? "Enrolling..." : "Enroll"}
          </button>
        </form>
      </div>

      <div className="card">
        <h2>Registry ({personnel.length})</h2>
        {personnel.length === 0 && <div className="empty-state">No personnel enrolled yet.</div>}
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Role</th>
              <th>Badge</th>
              <th>Photos</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {personnel.map((p) => (
              <tr key={p.id}>
                <td>{p.name}</td>
                <td>{p.role || "—"}</td>
                <td>{p.badge_id || "—"}</td>
                <td>{p.photo_count}</td>
                <td>
                  <button className="btn btn-danger" onClick={() => api.deletePersonnel(p.id).then(refresh)}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <h3 style={{ marginTop: 20 }}>Live Faces Detected</h3>
        {faces.length === 0 && <div className="empty-state">No faces currently in frame.</div>}
        {faces.map((f, i) => (
          <div key={i} style={{ fontSize: "0.85rem", marginBottom: 6 }}>
            {f.is_authorized ? (
              <>
                {f.name} <span className="badge authorized">authorized</span>
              </>
            ) : (
              <span className="badge unauthorized">unverified</span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
