import { describe, expect, test } from "vitest";
import { isChatSuccessResponse, isHealthResponse, isToolsResponse, normalizeToolResult } from "./index";

describe("API guards", () => {
  test("accepts valid chat success payload", () => {
    expect(isChatSuccessResponse({ ok: true, thread_id: "default", reply: "hello" })).toBe(true);
  });

  test("accepts valid health payload", () => {
    expect(
      isHealthResponse({
        ok: true,
        service: "orchestrator",
        model_endpoint: "http://host.docker.internal:11434/v1",
        model_name: "gpt-oss-20b",
        timestamp: new Date().toISOString(),
      })
    ).toBe(true);
  });

  test("accepts valid tools payload", () => {
    expect(isToolsResponse({ ok: true, tools: [{ server: "core", name: "list_dir" }] })).toBe(true);
  });

  test("rejects malformed chat payload", () => {
    expect(isChatSuccessResponse({ ok: true, reply: 123 })).toBe(false);
  });

  test("rejects malformed health payload", () => {
    expect(isHealthResponse({ ok: "yes" })).toBe(false);
  });

  test("rejects malformed tools payload", () => {
    expect(isToolsResponse({ ok: true, tools: "oops" })).toBe(false);
  });
});

describe("tool result normalization", () => {
  test("normalizes nested object deterministically", () => {
    const value = { b: 2, a: { y: 2, x: 1 } };
    expect(normalizeToolResult(value)).toBe('{"a":{"x":1,"y":2},"b":2}');
  });
});
