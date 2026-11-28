import { useEffect, useRef } from "react";

/** Renders a live <video> feed with a canvas overlay kept in sync via
 * requestAnimationFrame. `drawOverlay(ctx, width, height)` is called every
 * frame so callers can draw boxes/landmarks/zones using their own latest
 * state (closures), without this component needing to know what they are. */
export default function CameraView({ videoRef, drawOverlay, children, onCanvasClick }) {
  const canvasRef = useRef(null);
  const rafRef = useRef(null);
  const drawOverlayRef = useRef(drawOverlay);
  drawOverlayRef.current = drawOverlay;

  useEffect(() => {
    const canvas = canvasRef.current;
    const video = videoRef.current;
    if (!canvas) return;

    const loop = () => {
      const ctx = canvas.getContext("2d");
      const w = video?.videoWidth || canvas.clientWidth;
      const h = video?.videoHeight || canvas.clientHeight;
      if (canvas.width !== w) canvas.width = w;
      if (canvas.height !== h) canvas.height = h;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      drawOverlayRef.current?.(ctx, canvas.width, canvas.height);
      rafRef.current = requestAnimationFrame(loop);
    };
    rafRef.current = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafRef.current);
  }, [videoRef]);

  const handleClick = (e) => {
    if (!onCanvasClick) return;
    const canvas = canvasRef.current;
    const rect = canvas.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width;
    const y = (e.clientY - rect.top) / rect.height;
    onCanvasClick(x, y);
  };

  return (
    <div className="camera-pane">
      <video ref={videoRef} muted playsInline />
      <canvas ref={canvasRef} onClick={handleClick} style={{ cursor: onCanvasClick ? "crosshair" : "default" }} />
      {children}
    </div>
  );
}
