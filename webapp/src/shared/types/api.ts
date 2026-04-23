export type ApiErrorKind = "network" | "client" | "server" | "validation" | "timeout";

export interface ApiError {
  kind: ApiErrorKind;
  message: string;
  status?: number;
}

export interface ToolUsed {
  server?: string;
  tool?: string;
  workspace_path?: string;
  arguments?: Record<string, unknown>;
  result?: unknown;
  [key: string]: unknown;
}

export interface ChatRequestPayload {
  message: string;
  thread_id: string;
  allow_tools: boolean;
  workspace_path: string;
}

export interface ChatSuccessResponse {
  ok: true;
  thread_id: string;
  reply: string;
  tool_used?: ToolUsed;
}

export interface ThreadSummary {
  thread_id: string;
  workspace_path: string;
  created_at: string;
  updated_at: string;
  last_message_at: string;
}

export interface ThreadsResponse {
  ok: boolean;
  threads: ThreadSummary[];
}

export interface ThreadCreateResponse {
  ok: boolean;
  thread_id: string;
}

export interface PersistedMessage {
  role: "user" | "assistant";
  content: string;
  created_at: string;
  tool_payload?: Record<string, unknown> | null;
}

export interface ThreadMessagesResponse {
  ok: boolean;
  thread_id: string;
  messages: PersistedMessage[];
}

export interface ModelStatus {
  ready: boolean;
  detail: string;
  checked_at?: string;
}

export interface HealthResponse {
  ok: boolean;
  service: string;
  model_endpoint: string;
  model_name: string;
  model_status?: ModelStatus;
  timestamp: string;
}

export interface ToolsResponse {
  ok: boolean;
  tools: Array<{ server: string; name: string; description?: string }>;
}
