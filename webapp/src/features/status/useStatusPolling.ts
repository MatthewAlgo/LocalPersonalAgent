import { useEffect, useRef, useState } from "react";
import { fetchHealth, fetchTools } from "../../shared/api";
import { makeApiError } from "../../shared/api/errors";
import type { StatusState } from "./types";

const POLL_INTERVAL_MS = 15000;

export function useStatusPolling() {
  const [state, setState] = useState<StatusState>({
    health: null,
    tools: null,
    healthError: null,
    toolsError: null,
    loading: true,
  });

  const running = useRef(false);
  const requestToken = useRef(0);
  const healthController = useRef<AbortController | null>(null);
  const toolsController = useRef<AbortController | null>(null);

  async function pollOnce() {
    if (running.current || document.hidden) {
      return;
    }
    running.current = true;
    const token = ++requestToken.current;

    healthController.current?.abort();
    toolsController.current?.abort();
    healthController.current = new AbortController();
    toolsController.current = new AbortController();

    const [healthResult, toolsResult] = await Promise.allSettled([
      fetchHealth(healthController.current.signal),
      fetchTools(toolsController.current.signal),
    ]);

    if (token !== requestToken.current) {
      running.current = false;
      return;
    }

    setState((prev) => {
      const next = { ...prev, loading: false };

      if (healthResult.status === "fulfilled") {
        next.health = healthResult.value;
        next.healthError = null;
      } else if (!(healthResult.reason instanceof DOMException && healthResult.reason.name === "AbortError")) {
        next.healthError = (
          typeof healthResult.reason === "object" &&
          healthResult.reason !== null &&
          "kind" in healthResult.reason
            ? healthResult.reason
            : makeApiError("server", "Failed to fetch /api/health.")
        ) as StatusState["healthError"];
      }

      if (toolsResult.status === "fulfilled") {
        next.tools = toolsResult.value;
        next.toolsError = null;
      } else if (!(toolsResult.reason instanceof DOMException && toolsResult.reason.name === "AbortError")) {
        next.toolsError = (
          typeof toolsResult.reason === "object" &&
          toolsResult.reason !== null &&
          "kind" in toolsResult.reason
            ? toolsResult.reason
            : makeApiError("server", "Failed to fetch /api/tools.")
        ) as StatusState["toolsError"];
      }

      return next;
    });

    running.current = false;
  }

  useEffect(() => {
    void pollOnce();

    const interval = setInterval(() => {
      void pollOnce();
    }, POLL_INTERVAL_MS);

    const visibilityHandler = () => {
      if (!document.hidden) {
        void pollOnce();
      }
    };

    document.addEventListener("visibilitychange", visibilityHandler);

    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", visibilityHandler);
      requestToken.current += 1;
      running.current = false;
      healthController.current?.abort();
      toolsController.current?.abort();
    };
  }, []);

  return state;
}
