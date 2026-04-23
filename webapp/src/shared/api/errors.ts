import type { ApiError, ApiErrorKind } from "../types/api";

export function mapHttpError(status: number): "client" | "server" {
  return status >= 500 ? "server" : "client";
}

export function classifyClientError(error: unknown): ApiErrorKind {
  if (error instanceof DOMException && error.name === "AbortError") {
    return "timeout";
  }
  if (error instanceof TypeError) {
    return "network";
  }
  return "server";
}

export function fallbackErrorMessage(status: number, bodyText: string): string {
  const trimmed = bodyText.trim();
  if (!trimmed) {
    return `Request failed (${status}).`;
  }
  
  if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
    try {
      const parsed = JSON.parse(trimmed);
      if (parsed && typeof parsed === "object") {
        if ("detail" in parsed && typeof parsed.detail === "string") {
          return parsed.detail;
        }
        if ("message" in parsed && typeof parsed.message === "string") {
          return parsed.message;
        }
        if ("error" in parsed && typeof parsed.error === "string") {
          return parsed.error;
        }
      }
    } catch {
      // Ignore parse errors and fall through
    }
    // Return generic message instead of raw JSON
    return `API Error (${status}). See console for details.`;
  }

  // Only return the raw body if it's short plain text (no HTML tags).
  if (trimmed.length < 100 && !trimmed.startsWith("<")) {
    return trimmed;
  }

  return `Request failed (${status}).`;
}

export function makeApiError(kind: ApiErrorKind, message: string, status?: number): ApiError {
  return { kind, message, status };
}
