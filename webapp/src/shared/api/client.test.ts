import { describe, expect, test, vi } from "vitest";
import { requestJson } from "./client";

describe("requestJson", () => {
  test("rejects non-/api path", async () => {
    await expect(requestJson("/bad/path" as `/api/${string}`)).rejects.toMatchObject({ kind: "client" });
  });

  test("maps empty/non-json error response body", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response("<html>oops</html>", { status: 500 })
    );

    await expect(requestJson("/api/test")).rejects.toMatchObject({ kind: "server", status: 500 });
  });

  test("returns parsed json for ok response", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true }), { status: 200, headers: { "content-type": "application/json" } })
    );

    await expect(requestJson<{ ok: boolean }>("/api/test")).resolves.toEqual({ ok: true });
  });

  test("maps fetch failure to network kind", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new TypeError("Failed to fetch"));

    await expect(requestJson("/api/test")).rejects.toMatchObject({ kind: "network" });
  });
});
