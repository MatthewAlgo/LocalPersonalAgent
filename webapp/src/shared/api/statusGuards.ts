import type { HealthResponse, ToolsResponse } from "../types/api";

export function isHealthResponse(value: unknown): value is HealthResponse {
  if (!value || typeof value !== "object") {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.ok === "boolean" &&
    typeof candidate.service === "string" &&
    typeof candidate.model_endpoint === "string" &&
    typeof candidate.model_name === "string" &&
    typeof candidate.timestamp === "string"
  );
}

export function isToolsResponse(value: unknown): value is ToolsResponse {
  if (!value || typeof value !== "object") {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  if (typeof candidate.ok !== "boolean" || !Array.isArray(candidate.tools)) {
    return false;
  }

  return candidate.tools.every((tool) => {
    if (!tool || typeof tool !== "object") {
      return false;
    }
    const t = tool as Record<string, unknown>;
    return (
      typeof t.server === "string" &&
      typeof t.name === "string" &&
      (t.description === undefined || typeof t.description === "string")
    );
  });
}
