import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";

/** Loads recent event history once, then subscribes to /ws/events for
 * live updates, prepending new events as they arrive. */
export function useEventsFeed(limit = 50) {
  const [events, setEvents] = useState([]);
  const [wsConnected, setWsConnected] = useState(false);
  const wsRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    api
      .listEvents({ limit })
      .then((data) => !cancelled && setEvents(data))
      .catch(() => {});

    const ws = new WebSocket(api.wsUrl("/ws/events"));
    wsRef.current = ws;
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        setEvents((prev) => [data, ...prev].slice(0, limit));
      } catch {
        /* ignore */
      }
    };

    return () => {
      cancelled = true;
      ws.close();
    };
  }, [limit]);

  return { events, wsConnected };
}
