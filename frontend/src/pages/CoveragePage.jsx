import { useCallback, useEffect, useRef, useState } from "react";
import CameraView from "../components/CameraView";
import { useWebcam } from "../hooks/useWebcam";
import { useLiveWebSocket } from "../hooks/useLiveWebSocket";
import { api } from "../api/client";

const STATE_COLOR = {
  ok: "rgba(108, 154, 82, 0.28)",
  degraded: "rgba(200, 150, 63, 0.32)",
  unavailable: "rgba(192, 69, 60, 0.38)",
};

const MOTION_COLOR = {
  human: "#6c9a52",
  background: "#c8963f",
  uncertain: "#5c7080",
};

const MOTION_LABEL = {
  human: "HUMAN",
  background: "BACKGROUND",
  uncertain: "UNCERTAIN",
};

export default function CoveragePage() {
  const { videoRef, status, error, start, stop, captureFrameBase64 } = useWebcam();
  const [coverage, setCoverage] = useState(null);
  const coverageRef = useRef(null);
  const loopRef = useRef(null);

  const ws = useLiveWebSocket(api.wsUrl("/api/coverage/ws"), {
    onMessage: (data) => {
      coverageRef.current = data;
      setCoverage(data);
    },
  });

  const startStreaming = useCallback(() => {
    ws.connect();
    const tick = () => {
      const frame = captureFrameBase64(0.7);
      if (frame) ws.send({ image_base64: frame, source: "webcam-0" });
      loopRef.current = setTimeout(tick, 250);
    };
    loopRef.current = setTimeout(tick, 400);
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
    setCoverage(null);
    coverageRef.current = null;
  };

  const drawOverlay = useCallback((ctx, w, h) => {
    const data = coverageRef.current;
    if (!data) return;

    const { cols, rows } = data.grid;
    const cw = w / cols;
    const ch = h / rows;
    for (const cell of data.cells) {
      ctx.fillStyle = STATE_COLOR[cell.state] || "rgba(255,255,255,0.05)";
      ctx.fillRect(cell.col * cw, cell.row * ch, cw, ch);
      if (cell.persistent) {
        ctx.strokeStyle = "rgba(243, 241, 234, 0.6)";
        ctx.lineWidth = 1;
        ctx.strokeRect(cell.col * cw + 1, cell.row * ch + 1, cw - 2, ch - 2);
      }
    }

    for (const region of data.motion_regions || []) {
      const [x1, y1, x2, y2] = region.box_xyxy;
      const color = MOTION_COLOR[region.classification] || "#f3f1ea";
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.fillStyle = color;
      ctx.font = "11px sans-serif";
      ctx.fillText(MOTION_LABEL[region.classification] || region.classification, x1, Math.max(12, y1 - 5));
    }
  }, []);

  const score = coverage?.score ?? null;
  const overallState = coverage?.state ?? null;
  const metrics = coverage?.metrics;
  const zoneReliability = coverage?.zone_reliability ?? [];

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
          {error && <span style={{ color: "var(--danger)" }}>{error}</span>}
        </div>

        <CameraView videoRef={videoRef} drawOverlay={drawOverlay} />

        <div className="legend-row">
          <span><span className="legend-dot" style={{ background: "var(--success)" }} />Reliable coverage</span>
          <span><span className="legend-dot" style={{ background: "var(--warning)" }} />Degraded</span>
          <span><span className="legend-dot" style={{ background: "var(--danger)" }} />Blind spot</span>
          <span style={{ marginLeft: 8 }}><span className="legend-dot" style={{ background: MOTION_COLOR.human }} />Human</span>
          <span><span className="legend-dot" style={{ background: MOTION_COLOR.background }} />Background motion</span>
          <span><span className="legend-dot" style={{ background: MOTION_COLOR.uncertain }} />Uncertain</span>
        </div>

        {coverage?.note && (
          <p style={{ color: "var(--ivory-dim)", fontSize: "0.78rem", marginTop: 12, lineHeight: 1.5 }}>
            {coverage.note}
          </p>
        )}
      </div>

      <div className="card">
        <h2>Coverage Reliability</h2>
        {score === null ? (
          <div className="empty-state">Start the camera to begin estimating coverage.</div>
        ) : (
          <>
            <div className="grid grid-2" style={{ marginBottom: 16 }}>
              <div className="stat-card" style={{ borderLeftColor: "var(--copper)" }}>
                <div className="stat-label">Overall Score</div>
                <div className="stat-value">{score.toFixed(0)}/100</div>
              </div>
              <div className="stat-card" style={{ borderLeftColor: "var(--steel)" }}>
                <div className="stat-label">State</div>
                <div className="stat-value" style={{ fontSize: "1.1rem", marginTop: 8 }}>
                  <span className={`badge ${overallState}`}>{overallState}</span>
                </div>
              </div>
            </div>

            {metrics && (
              <table style={{ marginBottom: 20 }}>
                <tbody>
                  <tr><td>Focus (blur variance)</td><td>{metrics.blur_variance}</td></tr>
                  <tr><td>Brightness</td><td>{metrics.brightness}</td></tr>
                  <tr><td>Contrast</td><td>{metrics.contrast}</td></tr>
                  <tr><td>Edge detail</td><td>{metrics.edge_density}</td></tr>
                  <tr>
                    <td>Frame frozen</td>
                    <td>{metrics.frozen ? <span className="badge unauthorized">YES</span> : "No"}</td>
                  </tr>
                </tbody>
              </table>
            )}

            <h3>Restricted-Zone Reliability</h3>
            {zoneReliability.length === 0 && (
              <div className="empty-state">
                No restricted zones defined yet — draw one on the Intrusion &amp; Zones page to see how well
                this camera can currently cover it.
              </div>
            )}
            {zoneReliability.map((zr) => (
              <div className="reliability-row" key={zr.zone_id}>
                <div className="reliability-row-top">
                  <span>{zr.name}</span>
                  <span className={`badge ${zr.state}`}>{(zr.reliability * 100).toFixed(0)}%</span>
                </div>
                <div className="progress-bar">
                  <div
                    className="progress-bar-fill"
                    style={{
                      width: `${zr.reliability * 100}%`,
                      background:
                        zr.state === "ok" ? "var(--success)" : zr.state === "degraded" ? "var(--warning)" : "var(--danger)",
                    }}
                  />
                </div>
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}
