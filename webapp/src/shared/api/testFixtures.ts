import type { ApiErrorKind } from "../types/api";

export function buildJsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: init.status ?? 200,
    headers: {
      "content-type": "application/json",
      ...(init.headers ?? {}),
    },
    ...init,
  });
}

export function buildTextResponse(body: string, status = 500, headers: HeadersInit = {}): Response {
  return new Response(body, {
    status,
    headers,
  });
}

export function createApiError(kind: ApiErrorKind, message: string, status?: number) {
  return { kind, message, status };
}

export const fixtures = {
  chatSuccess: {
    ok: true,
    thread_id: "default",
    reply: "hello",
  },
  health: {
    ok: true,
    service: "orchestrator",
    timestamp: "2026-03-27T00:00:00.000Z",
  },
  tools: {
    ok: true,
    tools: [{ server: "core", name: "list_dir" }],
  },
  nestedToolResult: {
    b: 2,
    a: { y: 2, x: 1 },
  },
} as const;
