import { requestJson } from "./client";
import { makeApiError } from "./errors";
import { isHealthResponse, isToolsResponse } from "./statusGuards";
import type { HealthResponse, ToolsResponse } from "../types/api";

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const result = await requestJson<unknown>("/api/health", { signal });
  if (!isHealthResponse(result)) {
    throw makeApiError("validation", "Malformed /api/health response.");
  }
  return result;
}

export async function fetchTools(signal?: AbortSignal): Promise<ToolsResponse> {
  const result = await requestJson<unknown>("/api/tools", { signal });
  if (!isToolsResponse(result)) {
    throw makeApiError("validation", "Malformed /api/tools response.");
  }
  return result;
}
