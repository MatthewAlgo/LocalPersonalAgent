import { create } from "zustand";
import type { ApiError } from "../../../shared/types/api";
import type { ChatState, ChatTimelineItem } from "../types";

const DEFAULT_WORKSPACE = "/Users/matthew/Projects/LocalPersonalAgent";

export interface ChatStore extends ChatState {
  setMessage: (message: string) => void;
  setWorkspacePath: (workspacePath: string) => void;
  setThreadId: (threadId: string) => void;
  setIsSending: (isSending: boolean) => void;
  setError: (error: ApiError | null) => void;
  appendTimeline: (item: ChatTimelineItem) => void;
  setTimeline: (timeline: ChatTimelineItem[]) => void;
  clear: () => void;
}

const initialState: ChatState = {
  threadId: "default",
  workspacePath: DEFAULT_WORKSPACE,
  message: "",
  isSending: false,
  error: null,
  timeline: [],
};

export const useChatStore = create<ChatStore>((set) => ({
  ...initialState,
  setMessage: (message) => set({ message }),
  setWorkspacePath: (workspacePath) => set({ workspacePath }),
  setThreadId: (threadId) => set({ threadId }),
  setIsSending: (isSending) => set({ isSending }),
  setError: (error) => set({ error }),
  appendTimeline: (item) => set((state) => ({ timeline: [...state.timeline, item] })),
  setTimeline: (timeline) => set({ timeline }),
  clear: () => set({
    threadId: "",
    message: "",
    isSending: false,
    error: null,
    timeline: [],
  }),
}));
