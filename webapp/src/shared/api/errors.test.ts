import { describe, expect, test } from "vitest";
import { classifyClientError, fallbackErrorMessage, mapHttpError } from "./index";

describe("error mapping", () => {
  test("maps HTTP status families", () => {
    expect(mapHttpError(404)).toBe("client");
    expect(mapHttpError(503)).toBe("server");
  });

  test("maps network and timeout failures", () => {
    expect(classifyClientError(new TypeError("Failed to fetch"))).toBe("network");
    expect(classifyClientError(new DOMException("aborted", "AbortError"))).toBe("timeout");
  });

  test("returns fallback message for empty/non-json body", () => {
    expect(fallbackErrorMessage(502, "")).toContain("Request failed");
    expect(fallbackErrorMessage(500, "<html>error</html>")).toContain("Request failed");
  });
});
