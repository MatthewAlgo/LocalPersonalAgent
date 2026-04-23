import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { ChatPanel } from "./ChatPanel";
import * as api from "../../shared/api";

describe("ChatPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  test("disables send button for empty message", async () => {
    render(<ChatPanel />);
    fireEvent.change(screen.getByLabelText(/Message/i), { target: { value: "   " } });
    expect(screen.getByRole("button", { name: /Send/i })).toBeDisabled();
  });

  test("sends chat with workspace path", async () => {
    const spy = vi.spyOn(api, "sendChat").mockResolvedValue({
      ok: true,
      thread_id: "default",
      reply: "ok",
    });

    render(<ChatPanel />);
    fireEvent.change(screen.getByLabelText(/Message/i), { target: { value: "hello" } });
    fireEvent.change(screen.getByLabelText(/Workspace Path/i), { target: { value: "/workspace" } });
    fireEvent.click(screen.getByRole("button", { name: /Send/i }));

    await screen.findByText("ok");
    expect(spy).toHaveBeenCalledWith(
      expect.objectContaining({ workspace_path: "/workspace" }),
      expect.any(AbortSignal)
    );
  });
});
