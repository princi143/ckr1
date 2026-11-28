import { useCallback, useEffect, useRef, useState } from "react";
import CameraView from "../components/CameraView";
import { useWebcam } from "../hooks/useWebcam";
import { useLiveWebSocket } from "../hooks/useLiveWebSocket";
import { api } from "../api/client";

const ZONE_COLORS = ["#c87a4a", "#6c7a4a", "#5c7080", "#c0453c", "#c8963f"];

export default function IntrusionPage() {
  const { videoRef, status, error, start, stop, captureFrameBase64 } = useWebcam();
  const [people, setPeople] = useState([]);
  const [zones, setZones] = useState([]);
  const [drawing, setDrawing] = useState(false);
  const [draftPoints, setDraftPoints] = useState([]);
  const [newZoneName, setNewZoneName] = useState("");
  const peopleRef = useRef([]);
  const loopRef = useRef(null);

  const refreshZones = useCallback(() => {
    api.listZones().then(setZones).catch(() => {});
  }, []);

  useEffect(() => {
    refreshZones();
  }, [refreshZones]);

  const ws = useLiveWebSocket(api.wsUrl("/api/detection/ws"), {
    onMessage: (data) => {
      peopleRef.current = data.people || [];
      setPeople(data.people || []);
    },
  });

  const startStreaming = useCallback(() => {
    ws.connect();
    const tick = () => {
      const frame = captureFrameBase64(0.7);
      if (frame) ws.send({ image_base64: frame, source: "webcam-0" });
      loopRef.current = setTimeout(tick, 200);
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
    setPeople([]);
  };

  const handleCanvasClick = (x, y) => {
    if (!drawing) return;
    setDraftPoints((pts) => [...pts, [x, y]]);
  };

  const saveZone = async () => {
    if (draftPoints.length < 3 || !newZoneName.trim()) return;
    await api.createZone({ name: newZoneName.trim(), points: draftPoints, camera_source: "default" });
    setDraftPoints([]);
    setNewZoneName("");
    setDrawing(false);
    refreshZones();
  };

  const cancelDrawing = () => {
    setDrawing(false);
    setDraftPoints([]);
  };

  const drawOverlay = useCallback(
    (ctx, w, h) => {
      zones.forEach((zone, i) => {
        if (!zone.is_active) return;
        ctx.strokeStyle = ZONE_COLORS[i % ZONE_COLORS.length];
        ctx.lineWidth = 2;
        ctx.beginPath();
        zone.points.forEach(([x, y], idx) => {
          const px = x * w, py = y * h;
          idx === 0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
        });
        ctx.closePath();
        ctx.stroke();
        ctx.fillStyle = ZONE_COLORS[i % ZONE_COLORS.length];
        const [lx, ly] = zone.points[0];
        ctx.font = "13px sans-serif";
        ctx.fillText(zone.name, lx * w + 4, ly * h - 6);
      });

      if (drawing && draftPoints.length) {
        ctx.strokeStyle = "#f3f1ea";
        ctx.setLineDash([5, 4]);
        ctx.beginPath();
        draftPoints.forEach(([x, y], idx) => {
          const px = x * w, py = y * h;
          idx === 0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
        });
        ctx.stroke();
        ctx.setLineDash([]);
        draftPoints.forEach(([x, y]) => {
          ctx.fillStyle = "#f3f1ea";
          ctx.beginPath();
          ctx.arc(x * w, y * h, 4, 0, Math.PI * 2);
          ctx.fill();
        });
      }

      for (const p of peopleRef.current) {
        const [x1, y1, x2, y2] = p.box_xyxy;
        ctx.strokeStyle = p.zone_ids_violated.length ? "#c0453c" : "#6c9a52";
        ctx.lineWidth = 2;
        ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
        ctx.fillStyle = ctx.strokeStyle;
        ctx.font = "12px sans-serif";
        ctx.fillText(`PERSON ${(p.confidence * 100).toFixed(0)}%`, x1, Math.max(12, y1 - 6));
      }
    },
    [zones, drawing, draftPoints]
  );

  return (
    <div className="panel-grid">
      <div className="card">
        <div className="toolbar">
          {status !== "running" ? (
            <button className="btn" onClick={handleStart}>
              Start Camera
            </button>
          ) : (
            <button className="btn btn-danger" onClick={handleStop}>
              Stop Camera
            </button>
          )}
          {!drawing ? (
            <button className="btn btn-secondary" onClick={() => setDrawing(true)}>
              + Draw Restricted Zone
            </button>
          ) : (
            <>
              <span style={{ fontSize: "0.82rem", color: "var(--ivory-dim)" }}>
                Click on the feed to add points ({draftPoints.length} so far)
              </span>
              <button className="btn btn-secondary" onClick={cancelDrawing}>
                Cancel
              </button>
            </>
          )}
          {error && <span style={{ color: "var(--danger)" }}>{error}</span>}
        </div>

        <CameraView videoRef={videoRef} drawOverlay={drawOverlay} onCanvasClick={drawing ? handleCanvasClick : null} />

        {drawing && (
          <div className="field" style={{ marginTop: 14 }}>
            <label>Zone name</label>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                type="text"
                value={newZoneName}
                onChange={(e) => setNewZoneName(e.target.value)}
                placeholder="e.g. North Perimeter Fence"
              />
              <button className="btn btn-olive" onClick={saveZone} disabled={draftPoints.length < 3 || !newZoneName.trim()}>
                Save Zone
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <h2>Restricted Zones</h2>
        {zones.length === 0 && <div className="empty-state">No zones defined yet. Draw one on the camera feed.</div>}
        {zones.map((zone) => (
          <div className="zone-list-item" key={zone.id}>
            <span>{zone.name}</span>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                className="btn btn-secondary"
                onClick={() => api.toggleZone(zone.id).then(refreshZones)}
              >
                {zone.is_active ? "Disable" : "Enable"}
              </button>
              <button className="btn btn-danger" onClick={() => api.deleteZone(zone.id).then(refreshZones)}>
                Delete
              </button>
            </div>
          </div>
        ))}

        <h3 style={{ marginTop: 24 }}>Live Detections</h3>
        {people.length === 0 && <div className="empty-state">No people currently detected.</div>}
        {people.map((p, i) => (
          <div key={i} style={{ fontSize: "0.85rem", marginBottom: 6 }}>
            Person #{i + 1} — {(p.confidence * 100).toFixed(0)}% confidence
            {p.zone_ids_violated.length > 0 && (
              <span className="badge unauthorized" style={{ marginLeft: 8 }}>
                INTRUSION
              </span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
