import { beforeEach, describe, expect, test, vi } from "vitest";
import { fetchHealth, fetchTools } from "./statusClient";
import * as clientModule from "./client";

describe("status clients", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  test("maps malformed health payload to validation", async () => {
    vi.spyOn(clientModule, "requestJson").mockResolvedValue({ ok: "yes" } as never);
    await expect(fetchHealth()).rejects.toMatchObject({ kind: "validation" });
  });

  test("maps malformed tools payload to validation", async () => {
    vi.spyOn(clientModule, "requestJson").mockResolvedValue({ ok: true, tools: "bad" } as never);
    await expect(fetchTools()).rejects.toMatchObject({ kind: "validation" });
  });
});
