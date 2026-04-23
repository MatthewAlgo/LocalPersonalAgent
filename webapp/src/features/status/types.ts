import type { ApiError, HealthResponse, ToolsResponse } from "../../shared/types/api";

export interface StatusState {
  health: HealthResponse | null;
  tools: ToolsResponse | null;
  healthError: ApiError | null;
  toolsError: ApiError | null;
  loading: boolean;
}
