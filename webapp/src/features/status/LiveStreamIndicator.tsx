import { useEffect, useRef, useState } from "react";
import { readE2ETestConfig } from "../../shared/test/e2eConfig";

type LiveStreamStatus = "connecting" | "connected" | "reconnecting" | "disconnected";

const LIVE_STREAM_URL = "/api/live";

export function LiveStreamIndicator() {
  const [status, setStatus] = useState<LiveStreamStatus>("connecting");
  const [lastEvent, setLastEvent] = useState<string | null>(null);
  const hasConnected = useRef(false);
  const sourceRef = useRef<EventSource | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const attemptsRef = useRef(0);

  useEffect(() => {
    const testStream = readE2ETestConfig()?.stream;
    if (testStream) {
      testStream.forEach((step, index) => {
        setTimeout(() => {
          if (step.type === "open") {
            hasConnected.current = true;
            setStatus("connected");
          } else if (step.type === "message") {
            setLastEvent(step.data ?? null);
          } else if (step.type === "error") {
            setStatus(hasConnected.current ? "reconnecting" : "disconnected");
          }
        }, index * 150);
      });
      return;
    }

    if (typeof EventSource === "undefined") {
      return;
    }

    const connect = () => {
      sourceRef.current?.close();
      const source = new EventSource(LIVE_STREAM_URL);
      sourceRef.current = source;

      source.onopen = () => {
        attemptsRef.current = 0;
        hasConnected.current = true;
        setStatus("connected");
      };

      source.onmessage = (event) => {
        setLastEvent(event.data);
      };

      source.onerror = () => {
        source.close();
        attemptsRef.current += 1;
        setStatus(hasConnected.current ? "reconnecting" : "disconnected");

        const delay = Math.min(5000, attemptsRef.current * 500);
        reconnectTimerRef.current = window.setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      if (reconnectTimerRef.current !== null) {
        clearTimeout(reconnectTimerRef.current);
      }
      sourceRef.current?.close();
    };
  }, []);

  return (
    <div className="live-stream-indicator" data-testid="live-stream-indicator">
      <span data-testid="live-stream-status">{status}</span>
      {lastEvent ? <span data-testid="live-stream-last-event">{lastEvent}</span> : null}
    </div>
  );
}
