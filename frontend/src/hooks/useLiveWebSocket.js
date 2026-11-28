import { useCallback, useEffect, useRef, useState } from "react";

/** Generic request/response WebSocket client: send JSON, get JSON back.
 * Used by the live camera panels (gesture / detection / personnel), each of
 * which streams one frame at a time and awaits the server's analysis. */
export function useLiveWebSocket(path, { onMessage } = {}) {
  const wsRef = useRef(null);
  const [connected, setConnected] = useState(false);
  const [lastError, setLastError] = useState(null);
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  const connect = useCallback(() => {
    const ws = new WebSocket(path);
    wsRef.current = ws;
    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setLastError("WebSocket connection error");
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data.error) {
          setLastError(data.error);
        } else {
          onMessageRef.current?.(data);
        }
      } catch {
        /* ignore malformed */
      }
    };
  }, [path]);

  const disconnect = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
  }, []);

  useEffect(() => disconnect, [disconnect]);

  const send = useCallback((payload) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }, []);

  return { connect, disconnect, send, connected, lastError };
}
