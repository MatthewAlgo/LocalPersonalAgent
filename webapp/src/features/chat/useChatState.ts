import { useCallback, useEffect, useMemo, useRef } from "react";
import {
  createThread,
  fetchThreadMessages,
  fetchThreads,
  normalizeToolResult,
  sendChat,
} from "../../shared/api";
import { makeApiError } from "../../shared/api/errors";
import { useChatStore } from "./model/chatStore";
import type { ChatController, ChatTimelineItem } from "./types";

const DEFAULT_WORKSPACE = "/Users/matthew/Projects/LocalPersonalAgent";

function newItem(
  role: ChatTimelineItem["role"],
  text: string,
  toolDetails?: string,
  toolTrace?: ChatTimelineItem["toolTrace"]
): ChatTimelineItem {
  return {
    id: `${role}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    role,
    createdAt: new Date().toISOString(),
    text,
    toolDetails,
    toolTrace,
  };
}

export function useChatState(): ChatController {
  const threadId = useChatStore((store) => store.threadId);
  const workspacePath = useChatStore((store) => store.workspacePath);
  const message = useChatStore((store) => store.message);
  const isSending = useChatStore((store) => store.isSending);
  const error = useChatStore((store) => store.error);
  const timeline = useChatStore((store) => store.timeline);

  const setMessage = useChatStore((store) => store.setMessage);
  const setWorkspacePath = useChatStore((store) => store.setWorkspacePath);
  const setThreadId = useChatStore((store) => store.setThreadId);
  const setIsSending = useChatStore((store) => store.setIsSending);
  const setError = useChatStore((store) => store.setError);
  const appendTimeline = useChatStore((store) => store.appendTimeline);
  const setTimeline = useChatStore((store) => store.setTimeline);
  const clear = useChatStore((store) => store.clear);

  const state = useMemo(
    () => ({
      threadId,
      workspacePath,
      message,
      isSending,
      error,
      timeline,
    }),
    [threadId, workspacePath, message, isSending, error, timeline]
  );

  const activeRequestToken = useRef(0);
  const abortControllerRef = useRef<AbortController | null>(null);

  const canSubmit = useMemo(() => {
    return (
      !state.isSending &&
      state.message.trim().length > 0 &&
      state.workspacePath.trim().length > 0
    );
  }, [state.isSending, state.message, state.workspacePath]);

  useEffect(() => {
    let active = true;

    const hydrate = async () => {
      try {
        const threads = await fetchThreads();
        let activeThreadId = threads.threads[0]?.thread_id;

        if (!activeThreadId) {
          const created = await createThread(DEFAULT_WORKSPACE);
          activeThreadId = created.thread_id;
        }

        const history = await fetchThreadMessages(activeThreadId);
        if (!active) {
          return;
        }

        setThreadId(activeThreadId ?? "");
        setTimeline(
          history.messages.map((message) =>
            newItem(
              message.role,
              message.content,
              message.tool_payload ? normalizeToolResult(message.tool_payload) : undefined,
              (message.tool_payload as ChatTimelineItem["toolTrace"]) ?? undefined
            )
          )
        );
      } catch {
        if (!active) {
          return;
        }

        setThreadId("");
      }
    };

    void hydrate();

    return () => {
      active = false;
    };
  }, [setThreadId, setTimeline]);

  const resetChat = useCallback(() => {
    abortControllerRef.current?.abort();
    clear();
  }, [clear]);

  async function submitMessage() {
    const trimmedMessage = state.message.trim();
    const trimmedWorkspace = state.workspacePath.trim();

    if (!trimmedMessage) {
      setError(makeApiError("client", "Message cannot be empty."));
      return;
    }
    if (!trimmedWorkspace) {
      setError(makeApiError("client", "Workspace path cannot be empty."));
      return;
    }
    if (state.isSending) {
      return;
    }

    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;
    const requestToken = ++activeRequestToken.current;

    setError(null);
    setIsSending(true);
    setMessage("");
    appendTimeline(newItem("user", trimmedMessage));

    try {
      const result = await sendChat(
        {
          message: trimmedMessage,
          thread_id: state.threadId,
          allow_tools: true,
          workspace_path: trimmedWorkspace,
        },
        controller.signal
      );

      if (requestToken !== activeRequestToken.current) {
        return;
      }

      const toolDetails = result.tool_used ? normalizeToolResult(result.tool_used.result) : undefined;
      setThreadId(result.thread_id);
      appendTimeline(newItem("assistant", result.reply, toolDetails, result.tool_used));
      setIsSending(false);
    } catch (error) {
      if (requestToken !== activeRequestToken.current) {
        return;
      }

      if (error instanceof DOMException && error.name === "AbortError") {
        return;
      }

      setIsSending(false);
      setError(
        typeof error === "object" && error !== null && "kind" in error
          ? (error as typeof state.error)
          : makeApiError("server", "Unexpected chat error.")
      );
    }
  }

  const cleanup = useCallback(() => {
    abortControllerRef.current?.abort();
  }, []);

  return {
    state,
    canSubmit,
    setMessage,
    setWorkspacePath,
    submitMessage,
    resetChat,
    cleanup,
  };
}
