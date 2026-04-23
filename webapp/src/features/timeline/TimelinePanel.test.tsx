import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { TimelinePanel } from "./TimelinePanel";

describe("TimelinePanel", () => {
  test("renders empty state", () => {
    render(<TimelinePanel timeline={[]} />);
    expect(screen.getByLabelText(/Run timeline panel/i)).toBeInTheDocument();
    expect(screen.getByText(/No execution events yet/i)).toBeInTheDocument();
  });

  test("renders tool trace details", () => {
    render(
      <TimelinePanel
        timeline={[
          {
            id: "assistant-1",
            role: "assistant",
            createdAt: new Date().toISOString(),
            text: "Checked repository status",
            toolDetails: "{\"files\": 2}",
            toolTrace: {
              server: "git",
              tool: "git_status",
              workspace_path: "/workspace",
              arguments: { repo_path: "/workspace" },
              result: "ok",
            },
          },
        ]}
      />
    );

    expect(screen.getByText(/Tool Trace/i)).toBeInTheDocument();
    expect(screen.getByText(/git_status/i)).toBeInTheDocument();
  });
});
