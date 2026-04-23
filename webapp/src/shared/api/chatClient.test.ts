import { beforeEach, describe, expect, test, vi } from "vitest";
import { sendChat } from "./chatClient";
import * as clientModule from "./client";

describe("sendChat", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  test("maps malformed 2xx payload to validation", async () => {
    vi.spyOn(clientModule, "requestJson").mockResolvedValue({ ok: true, reply: 123 } as never);

    await expect(
      sendChat({
        message: "hello",
        thread_id: "default",
        allow_tools: true,
        workspace_path: "/workspace",
      })
    ).rejects.toMatchObject({ kind: "validation" });
  });
});
