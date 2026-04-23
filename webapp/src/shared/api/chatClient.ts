import { requestJson } from "./client";
import {
  isChatSuccessResponse,
  isThreadCreateResponse,
  isThreadMessagesResponse,
  isThreadsResponse,
} from "./chatGuards";
import { makeApiError } from "./errors";
import type {
  ChatRequestPayload,
  ChatSuccessResponse,
  ThreadCreateResponse,
  ThreadMessagesResponse,
  ThreadsResponse,
} from "../types/api";

export async function sendChat(payload: ChatRequestPayload, signal?: AbortSignal): Promise<ChatSuccessResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 120000);

  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", () => controller.abort(), { once: true });
    }
  }

  try {
    const result = await requestJson<unknown>("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    if (!isChatSuccessResponse(result)) {
      throw makeApiError("validation", "Malformed /api/chat response.");
    }

    return result;
  } finally {
    clearTimeout(timeout);
  }
}

export async function fetchThreads(signal?: AbortSignal): Promise<ThreadsResponse> {
  const result = await requestJson<unknown>("/api/threads", { method: "GET", signal });

  if (!isThreadsResponse(result)) {
    throw makeApiError("validation", "Malformed /api/threads response.");
  }

  return result;
}

export async function createThread(workspacePath: string, signal?: AbortSignal): Promise<ThreadCreateResponse> {
  const result = await requestJson<unknown>("/api/threads", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ workspace_path: workspacePath }),
    signal,
  });

  if (!isThreadCreateResponse(result)) {
    throw makeApiError("validation", "Malformed /api/threads create response.");
  }

  return result;
}

export async function fetchThreadMessages(threadId: string, signal?: AbortSignal): Promise<ThreadMessagesResponse> {
  const result = await requestJson<unknown>(`/api/threads/${encodeURIComponent(threadId)}/messages`, {
    method: "GET",
    signal,
  });

  if (!isThreadMessagesResponse(result)) {
    throw makeApiError("validation", "Malformed /api/threads/{thread_id}/messages response.");
  }

  return result;
}
