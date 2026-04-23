import type { ApiError, ChatSuccessResponse, ToolUsed } from "../../shared/types/api";

export interface ChatTimelineItem {
  id: string;
  role: "user" | "assistant";
  createdAt: string;
  text: string;
  toolDetails?: string;
  toolTrace?: ToolUsed;
}

export interface ChatState {
  threadId: string;
  workspacePath: string;
  message: string;
  isSending: boolean;
  error: ApiError | null;
  timeline: ChatTimelineItem[];
}

export type ChatResult = ChatSuccessResponse;

export interface ChatController {
  state: ChatState;
  canSubmit: boolean;
  setMessage: (message: string) => void;
  setWorkspacePath: (workspacePath: string) => void;
  submitMessage: () => Promise<void>;
  resetChat: () => void;
  cleanup: () => void;
}
