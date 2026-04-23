import { classifyClientError, fallbackErrorMessage, makeApiError, mapHttpError } from "./errors";
import { readApiKeyFromStorage } from "../auth/storage";

function assertApiPath(path: string): asserts path is `/api/${string}` {
  if (!path.startsWith("/api/")) {
    throw makeApiError("client", "Only same-origin /api/* paths are allowed.");
  }
}

export async function requestJson<T>(path: `/api/${string}`, init?: RequestInit): Promise<T> {
  assertApiPath(path);

  // Fallback chain: Env Var -> LocalStorage -> Dev Key
  const apiKey = import.meta.env.VITE_ORCHESTRATOR_API_KEY || readApiKeyFromStorage() || "dev-key-123";
  const mergedInit = {
    ...init,
    headers: {
      ...init?.headers,
      "X-API-Key": apiKey,
    },
  };

  try {
    const response = await fetch(path, mergedInit);
    if (!response.ok) {
      const bodyText = await response.text();
      throw makeApiError(mapHttpError(response.status), fallbackErrorMessage(response.status, bodyText), response.status);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (typeof error === "object" && error !== null && "kind" in error) {
      throw error;
    }

    const kind = classifyClientError(error);
    const message = kind === "timeout" ? "Request timed out." : "Network request failed.";
    throw makeApiError(kind, message);
  }
}
