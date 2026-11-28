import { useCallback, useEffect, useRef, useState } from "react";
import CameraView from "../components/CameraView";
import { useWebcam } from "../hooks/useWebcam";
import { useLiveWebSocket } from "../hooks/useLiveWebSocket";
import { api } from "../api/client";

// Standard MediaPipe Hands 21-point connections, for drawing the skeleton.
const HAND_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [17, 18], [18, 19], [19, 20],
  [0, 17],
];

const GESTURE_VOCAB = [
  ["Open palm", "STOP"],
  ["Closed fist", "HALT / FREEZE"],
  ["Index finger", "ENEMY SIGHTED / POI"],
  ["Index + middle (V)", "ADVANCE"],
  ["Index + middle + ring", "TAKE COVER"],
  ["Thumb up", "ALL CLEAR"],
  ["Thumb down", "NEGATIVE"],
  ["Pinky + thumb", "RALLY POINT / ASSEMBLE"],
];

export default function GesturePage() {
  const { videoRef, status, error, start, stop, captureFrameBase64 } = useWebcam();
  const [results, setResults] = useState([]);
  const [fps, setFps] = useState(0);
  const resultsRef = useRef([]);
  const frameTimestamps = useRef([]);

  const ws = useLiveWebSocket(api.wsUrl("/api/gesture/ws"), {
    onMessage: (data) => {
      resultsRef.current = data.results || [];
      setResults(data.results || []);
      const now = performance.now();
      frameTimestamps.current.push(now);
      frameTimestamps.current = frameTimestamps.current.filter((t) => now - t < 1000);
      setFps(frameTimestamps.current.length);
    },
  });

  const loopRef = useRef(null);

  const startStreaming = useCallback(() => {
    ws.connect();
    const tick = () => {
      const frame = captureFrameBase64(0.7);
      if (frame) ws.send({ image_base64: frame, source: "webcam-0" });
      loopRef.current = setTimeout(tick, 120); // ~8 fps round trip
    };
    loopRef.current = setTimeout(tick, 300);
  }, [captureFrameBase64, ws]);

  useEffect(() => {
    return () => clearTimeout(loopRef.current);
  }, []);

  const handleStart = async () => {
    await start();
    startStreaming();
  };

  const handleStop = () => {
    clearTimeout(loopRef.current);
    ws.disconnect();
    stop();
    setResults([]);
  };

  const drawOverlay = useCallback((ctx, w, h) => {
    for (const hand of resultsRef.current) {
      ctx.strokeStyle = "#e2935f";
      ctx.lineWidth = 2;
      for (const [a, b] of HAND_CONNECTIONS) {
        const pa = hand.landmarks[a];
        const pb = hand.landmarks[b];
        if (!pa || !pb) continue;
        ctx.beginPath();
        ctx.moveTo(pa[0] * w, pa[1] * h);
        ctx.lineTo(pb[0] * w, pb[1] * h);
        ctx.stroke();
      }
      ctx.fillStyle = "#f3f1ea";
      for (const [x, y] of hand.landmarks) {
        ctx.beginPath();
        ctx.arc(x * w, y * h, 3, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }, []);

  const primaryLabel = results[0]?.gesture_label || "NO SIGNAL";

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
          <span style={{ color: "var(--ivory-dim)", fontSize: "0.8rem" }}>
            {ws.connected ? `Live · ${fps} fps` : "Disconnected"}
          </span>
          {error && <span style={{ color: "var(--danger)" }}>{error}</span>}
        </div>

        <CameraView videoRef={videoRef} drawOverlay={drawOverlay}>
          {status === "running" && <div className="gesture-label-overlay">{primaryLabel}</div>}
        </CameraView>
      </div>

      <div className="card">
        <h2>Signal Vocabulary</h2>
        <p style={{ color: "var(--ivory-dim)", fontSize: "0.82rem" }}>
          Classified from hand shape only (21-point MediaPipe landmarks) — a practical proxy set,
          not a full doctrinal arm-and-hand signals manual.
        </p>
        <table>
          <thead>
            <tr>
              <th>Hand shape</th>
              <th>Signal</th>
            </tr>
          </thead>
          <tbody>
            {GESTURE_VOCAB.map(([shape, label]) => (
              <tr key={label}>
                <td>{shape}</td>
                <td>{label}</td>
              </tr>
            ))}
          </tbody>
        </table>

        {results.length > 0 && (
          <>
            <h3 style={{ marginTop: 20 }}>Detected hands</h3>
            {results.map((r) => (
              <div key={r.hand_index} style={{ fontSize: "0.85rem", marginBottom: 6 }}>
                {r.handedness} hand — <strong>{r.gesture_label}</strong> ({Math.round(r.confidence * 100)}%)
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}
