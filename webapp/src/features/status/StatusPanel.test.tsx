import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { StatusPanel } from "./StatusPanel";
import * as api from "../../shared/api";

describe("StatusPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  test("renders health and tool summary", async () => {
    vi.spyOn(api, "fetchHealth").mockResolvedValue({
      ok: true,
      service: "orchestrator",
      model_endpoint: "http://host.docker.internal:11434/v1",
      model_name: "gpt-oss-20b",
      timestamp: new Date().toISOString(),
    });
    vi.spyOn(api, "fetchTools").mockResolvedValue({
      ok: true,
      tools: [{ server: "core", name: "list_dir" }],
    });

    render(<StatusPanel />);
    expect(await screen.findByText(/Service: orchestrator/i)).toBeInTheDocument();
    expect(await screen.findByText(/Model: gpt-oss-20b/i)).toBeInTheDocument();
    expect(await screen.findByText(/Count: 1/i)).toBeInTheDocument();
  });
});
