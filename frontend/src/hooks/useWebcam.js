import { useCallback, useEffect, useRef, useState } from "react";

/** Manages a <video> element bound to the user's webcam, plus a helper to
 * grab the current frame as a base64 JPEG for sending to the backend. */
export function useWebcam() {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const canvasRef = useRef(document.createElement("canvas"));
  const [status, setStatus] = useState("idle"); // idle | starting | running | error | stopped
  const [error, setError] = useState(null);

  const start = useCallback(async () => {
    setStatus("starting");
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setStatus("running");
    } catch (err) {
      setError(err.message || String(err));
      setStatus("error");
    }
  }, []);

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setStatus("stopped");
  }, []);

  useEffect(() => stop, [stop]);

  const captureFrameBase64 = useCallback((quality = 0.75) => {
    const video = videoRef.current;
    if (!video || video.readyState < 2) return null;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", quality);
  }, []);

  return { videoRef, status, error, start, stop, captureFrameBase64 };
}
