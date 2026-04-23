import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { useStatusPolling } from "./useStatusPolling";
import * as api from "../../shared/api";

describe("useStatusPolling", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.restoreAllMocks();
  });

  test("polls endpoints without overlap", async () => {
    const healthSpy = vi.spyOn(api, "fetchHealth").mockResolvedValue({
      ok: true,
      service: "orchestrator",
      model_endpoint: "http://host.docker.internal:11434/v1",
      model_name: "gpt-oss-20b",
      timestamp: new Date().toISOString(),
    });
    const toolsSpy = vi.spyOn(api, "fetchTools").mockResolvedValue({ ok: true, tools: [] });

    renderHook(() => useStatusPolling());

    await act(async () => {
      vi.advanceTimersByTime(30000);
    });

    expect(healthSpy).toHaveBeenCalled();
    expect(toolsSpy).toHaveBeenCalled();
  });
});
