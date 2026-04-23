import type {
  ChatSuccessResponse,
  ThreadCreateResponse,
  ThreadMessagesResponse,
  ThreadsResponse,
} from "../types/api";

export function isChatSuccessResponse(value: unknown): value is ChatSuccessResponse {
  if (!value || typeof value !== "object") {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return (
    candidate.ok === true &&
    typeof candidate.thread_id === "string" &&
    typeof candidate.reply === "string"
  );
}

export function isThreadsResponse(value: unknown): value is ThreadsResponse {
  if (!value || typeof value !== "object") {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  if (typeof candidate.ok !== "boolean" || !Array.isArray(candidate.threads)) {
    return false;
  }

  return candidate.threads.every((thread) => {
    if (!thread || typeof thread !== "object") {
      return false;
    }

    const t = thread as Record<string, unknown>;
    return (
      typeof t.thread_id === "string" &&
      typeof t.workspace_path === "string" &&
      typeof t.created_at === "string" &&
      typeof t.updated_at === "string" &&
      typeof t.last_message_at === "string"
    );
  });
}

export function isThreadCreateResponse(value: unknown): value is ThreadCreateResponse {
  if (!value || typeof value !== "object") {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return typeof candidate.ok === "boolean" && typeof candidate.thread_id === "string";
}

export function isThreadMessagesResponse(value: unknown): value is ThreadMessagesResponse {
  if (!value || typeof value !== "object") {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  if (typeof candidate.ok !== "boolean" || typeof candidate.thread_id !== "string") {
    return false;
  }

  if (!Array.isArray(candidate.messages)) {
    return false;
  }

  return candidate.messages.every((message) => {
    if (!message || typeof message !== "object") {
      return false;
    }

    const m = message as Record<string, unknown>;
    return (
      (m.role === "user" || m.role === "assistant") &&
      typeof m.content === "string" &&
      typeof m.created_at === "string"
    );
  });
}
