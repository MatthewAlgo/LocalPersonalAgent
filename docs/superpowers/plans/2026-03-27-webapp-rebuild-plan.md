# Webapp Rebuild Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the existing web UI implementation with a clean TypeScript modular rebuild while preserving feature parity (chat + workspace path + workflow canvas + status panels).

**Architecture:** Rebuild the `webapp/src` surface into feature-first modules with strict shared API contracts. Keep shell/layout concerns separate from feature logic and centralize endpoint parsing/normalization in `shared/api`. Preserve current backend integration (`/api/chat`, `/api/health`, `/api/tools`) and Docker startup flow.

**Tech Stack:** React 19, TypeScript, Vite, React Flow, Vitest, Testing Library, Docker Compose.

---

## Chunk 1: Foundation (types, api, shell)

### Task 1: Replace global styling and app entry with clean shell scaffolding

**Files:**
- Modify: `webapp/src/main.tsx`
- Modify: `webapp/src/index.css`
- Create: `webapp/src/app/AppShell.tsx`
- Create: `webapp/src/app/providers.tsx`
- Create: `webapp/src/app/App.tsx`
- Test: `webapp/src/App.test.tsx`

- [ ] **Step 1: Write/adjust failing shell render test**

```tsx
import { render, screen } from "@testing-library/react";
import App from "./app/App";

test("renders shell landmarks", () => {
  render(<App />);
  expect(screen.getByRole("banner")).toBeInTheDocument();
  expect(screen.getByRole("main")).toBeInTheDocument();
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm run test -- --run webapp/src/App.test.tsx`
Expected: FAIL (new shell components not wired yet)

- [ ] **Step 3: Implement minimal shell + providers**

```tsx
// app/providers.tsx
import type { PropsWithChildren } from "react";

export function AppProviders({ children }: PropsWithChildren) {
  return <>{children}</>;
}
```

```tsx
// app/AppShell.tsx
import type { PropsWithChildren } from "react";

export function AppShell({ children }: PropsWithChildren) {
  return (
    <div className="app-root">
      <header className="app-header">LocalPersonalAgent</header>
      <main className="app-main">{children}</main>
    </div>
  );
}
```

```tsx
// app/App.tsx
import { AppProviders } from "./providers";
import { AppShell } from "./AppShell";

export default function App() {
  return (
    <AppProviders>
      <AppShell />
    </AppProviders>
  );
}
```

- [ ] **Step 4: Wire entrypoint to new app and theme variables**

```tsx
// main.tsx
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./app/App";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 5: Define global design tokens in `index.css`**

Requirements:
- add CSS variables for:
  - typography families (`--font-heading`, `--font-body`)
  - core tones (`--bg`, `--panel`, `--text`, `--muted`)
  - accents (`--accent-cyan`, `--accent-amber`)
- remove legacy purple-forward token set and glass helpers that are no longer used
- ensure `body` uses `var(--font-body)` and headings use `var(--font-heading)`
- explicitly wire font families:
  - heading: `Space Grotesk`
  - body: `IBM Plex Sans`

Loading requirement:
- add `@import` (or equivalent local font loading) so both font families are actually available at runtime

- [ ] **Step 6: Run shell test to verify passes**

Run: `npm run test -- --run webapp/src/App.test.tsx`
Expected: PASS

Additional acceptance checks:
- `index.css` contains `--font-heading` mapped to `Space Grotesk`
- `index.css` contains `--font-body` mapped to `IBM Plex Sans`
- shell header class uses heading font token

- [ ] **Step 7: Commit**

```bash
git add webapp/src/main.tsx webapp/src/index.css webapp/src/app/App.tsx webapp/src/app/AppShell.tsx webapp/src/app/providers.tsx webapp/src/App.test.tsx
git commit -m "refactor(webapp): establish clean app shell and base design tokens"
```

### Task 2: Add shared types and API contracts

**Files:**
- Create: `webapp/src/shared/types/api.ts`
- Create: `webapp/src/shared/api/errors.ts`
- Create: `webapp/src/shared/api/chatGuards.ts`
- Create: `webapp/src/shared/api/statusGuards.ts`
- Create: `webapp/src/shared/api/normalize.ts`
- Create: `webapp/src/shared/api/client.ts`
- Create: `webapp/src/shared/api/chatClient.ts`
- Create: `webapp/src/shared/api/statusClient.ts`
- Create: `webapp/src/shared/api/index.ts`
- Test: `webapp/src/shared/api/errors.test.ts`
- Test: `webapp/src/shared/api/guards.test.ts`
- Test: `webapp/src/shared/api/client.test.ts`
- Test: `webapp/src/shared/api/chatClient.test.ts`
- Test: `webapp/src/shared/api/statusClient.test.ts`

- [ ] **Step 1: Write failing guard + normalization tests in `guards.test.ts`**

```ts
import {
  isChatSuccessResponse,
  isHealthResponse,
  isToolsResponse,
  normalizeToolResult,
} from "./index";

test("accepts valid chat success payload", () => {
  expect(
    isChatSuccessResponse({ ok: true, thread_id: "default", reply: "hello" })
  ).toBe(true);
});

test("accepts valid health payload", () => {
  expect(isHealthResponse({ ok: true, service: "orchestrator", timestamp: new Date().toISOString() })).toBe(true);
});

test("accepts valid tools payload", () => {
  expect(isToolsResponse({ ok: true, tools: [{ server: "core", name: "list_dir" }] })).toBe(true);
});

test("maps http statuses to error kind", () => {
  // moved to errors.test.ts
});

test("normalizes nested tool result deterministically", () => {
  const value = { b: 2, a: { y: 2, x: 1 } };
  expect(normalizeToolResult(value)).toBe('{"a":{"x":1,"y":2},"b":2}');
});

test("rejects malformed chat success payload", () => {
  expect(isChatSuccessResponse({ ok: true, reply: 123 })).toBe(false);
});

test("rejects malformed health payload", () => {
  expect(isHealthResponse({ ok: "yes" })).toBe(false);
});

test("rejects malformed tools payload", () => {
  expect(isToolsResponse({ ok: true, tools: "oops" })).toBe(false);
});
```

- [ ] **Step 2: Write failing error classification tests in `errors.test.ts`**

```ts
import { classifyClientError, fallbackErrorMessage, mapHttpError } from "./index";

test("maps http statuses to error kind", () => {
  expect(mapHttpError(404)).toBe("client");
  expect(mapHttpError(503)).toBe("server");
});

test("maps timeout/network failures to network kind", () => {
  expect(classifyClientError(new TypeError("Failed to fetch"))).toBe("network");
  expect(classifyClientError(new DOMException("aborted", "AbortError"))).toBe("network");
});

test("maps empty or non-json error body to fallback message", () => {
  expect(fallbackErrorMessage(502, "")).toContain("Request failed");
  expect(fallbackErrorMessage(500, "<html>error</html>")).toContain("Request failed");
});
```

- [ ] **Step 3: Write failing base client tests in `client.test.ts`**

Required tests:
- rejects non-`/api/*` path inputs
- preserves HTTP status in thrown `ApiError`
- maps empty/non-json error body to fallback message

- [ ] **Step 4: Write failing chat/status validation mapping tests**

Files:
- `chatClient.test.ts`
- `statusClient.test.ts`

Required tests:
- malformed chat 2xx payload -> `validation`
- malformed health payload -> `validation`
- malformed tools payload -> `validation`

- [ ] **Step 5: Run tests to verify they fail**

Run:
- `npm run test -- --run webapp/src/shared/api/guards.test.ts`
- `npm run test -- --run webapp/src/shared/api/errors.test.ts`
- `npm run test -- --run webapp/src/shared/api/client.test.ts`
- `npm run test -- --run webapp/src/shared/api/chatClient.test.ts`
- `npm run test -- --run webapp/src/shared/api/statusClient.test.ts`

Expected: FAIL (missing implementations)

- [ ] **Step 6: Implement strict API contract types in `shared/types/api.ts`**

```ts
export type ApiErrorKind = "network" | "client" | "server" | "validation";

export interface ToolUsed {
  server: string;
  tool: string;
  workspace_path: string;
  arguments: Record<string, unknown>;
  result: unknown;
}

export interface ChatSuccessResponse {
  ok: true;
  thread_id: string;
  reply: string;
  tool_used?: ToolUsed;
}

export interface ChatRequestPayload {
  message: string;
  thread_id: string;
  allow_tools: boolean;
  workspace_path: string;
}

export interface HealthResponse {
  ok: boolean;
  service: string;
  timestamp: string;
}

export interface ToolsResponse {
  ok: boolean;
  tools: Array<{ server: string; name: string; description?: string }>;
}

export interface ApiError {
  kind: ApiErrorKind;
  message: string;
  status?: number;
}
```

- [ ] **Step 7: Implement stable deep-stringify normalization helper in `shared/api/normalize.ts`**

```ts
function sortDeep(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortDeep);
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([k, v]) => [k, sortDeep(v)])
    );
  }
  return value;
}
```

```ts
export function normalizeToolResult(value: unknown): string {
  if (typeof value === "string") return value;
  if (value == null) return "";
  return JSON.stringify(sortDeep(value));
}
```

- [ ] **Step 8: Implement endpoint guards and error helper contracts**

Requirements:
- `chatGuards.ts`: chat request/response guards only
- `statusGuards.ts`: health/tools guards only
- `errors.ts`: error-kind mapping including timeout/network classifier

Required signatures:

```ts
export function mapHttpError(status: number): "client" | "server"
export function classifyClientError(error: unknown): "network" | "client" | "server" | "validation"
export function fallbackErrorMessage(status: number, bodyText: string): string
```

```ts
export function mapHttpError(status: number): "client" | "server" {
  return status >= 500 ? "server" : "client";
}
```

- [ ] **Step 9: Implement base HTTP client in `shared/api/client.ts`**

Requirements:
- maps non-JSON/empty error bodies to fallback messages
- preserves HTTP status and mapped `ApiError.kind`
- enforce same-origin API paths only (`/api/*`)

Required signature:

```ts
export async function requestJson<T>(path: `/api/${string}`, init?: RequestInit): Promise<T>
```

- [ ] **Step 10: Implement chat endpoint client in `shared/api/chatClient.ts`**

Requirements:
- uses base client only
- enforces success-branch guard for 2xx responses
- maps malformed success payload to `validation`
- uses `AbortSignal` and 20-second timeout policy

Required signature:

```ts
export async function sendChat(payload: ChatRequestPayload, signal?: AbortSignal): Promise<ChatSuccessResponse>
```

- [ ] **Step 11: Implement status endpoint client in `shared/api/statusClient.ts`**

Requirements:
- uses base client only
- enforces health/tools guards
- maps malformed success payloads to `validation`

Required signatures:

```ts
export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse>
export async function fetchTools(signal?: AbortSignal): Promise<ToolsResponse>
```

- [ ] **Step 12: Add API barrel exports in `shared/api/index.ts`**

Re-export:
- endpoint guards
- normalization helper
- error helpers/classifier
- `requestJson`, `sendChat`, `fetchHealth`, `fetchTools`

- [ ] **Step 13: Run tests to verify pass**

Run:
- `npm run test -- --run webapp/src/shared/api/guards.test.ts`
- `npm run test -- --run webapp/src/shared/api/errors.test.ts`
- `npm run test -- --run webapp/src/shared/api/client.test.ts`
- `npm run test -- --run webapp/src/shared/api/chatClient.test.ts`
- `npm run test -- --run webapp/src/shared/api/statusClient.test.ts`

Expected: PASS

- [ ] **Step 14: Commit**

```bash
git add webapp/src/shared/types/api.ts webapp/src/shared/api/errors.ts webapp/src/shared/api/chatGuards.ts webapp/src/shared/api/statusGuards.ts webapp/src/shared/api/normalize.ts webapp/src/shared/api/client.ts webapp/src/shared/api/chatClient.ts webapp/src/shared/api/statusClient.ts webapp/src/shared/api/index.ts webapp/src/shared/api/guards.test.ts webapp/src/shared/api/errors.test.ts webapp/src/shared/api/client.test.ts webapp/src/shared/api/chatClient.test.ts webapp/src/shared/api/statusClient.test.ts
git commit -m "feat(webapp): add strict shared api contracts and guards"
```

---

## Chunk 2: Feature Rebuilds

### Task 3: Rebuild chat feature with workspace path and thread lifecycle

**Files:**
- Create: `webapp/src/features/chat/ChatPanel.tsx`
- Create: `webapp/src/features/chat/useChatState.ts`
- Create: `webapp/src/features/chat/types.ts`
- Modify: `webapp/src/app/AppShell.tsx`
- Delete: `webapp/src/components/Chat.tsx`
- Test: `webapp/src/features/chat/ChatPanel.test.tsx`

- [ ] **Step 1: Write failing tests for submit, validation, and payload mapping**

```tsx
test("sends message with workspace_path", async () => {
  // mock chat client and assert workspace_path exists in payload
});

test("blocks whitespace-only message", async () => {
  // assert inline validation hint
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm run test -- --run webapp/src/features/chat/ChatPanel.test.tsx`
Expected: FAIL

- [ ] **Step 3: Implement typed chat state and panel**

Implementation requirements:
- default `thread_id = "default"`
- workspace path input required (non-empty trimmed)
- message required (non-whitespace)
- disable submit while request in-flight
- adopt server `thread_id` if response differs
- render reply + tool result details (normalized string)

- [ ] **Step 4: Implement abort + stale guard behavior**

Requirements:
- use `AbortController` for unmount cleanup
- ignore out-of-order responses by request token

- [ ] **Step 5: Run chat tests**

Run: `npm run test -- --run webapp/src/features/chat/ChatPanel.test.tsx`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add webapp/src/features/chat webapp/src/app/AppShell.tsx
git rm webapp/src/components/Chat.tsx
git commit -m "feat(webapp): rebuild chat panel with strict request lifecycle"
```

### Task 4: Rebuild status feature with deterministic polling

**Files:**
- Create: `webapp/src/features/status/StatusPanel.tsx`
- Create: `webapp/src/features/status/useStatusPolling.ts`
- Create: `webapp/src/features/status/types.ts`
- Modify: `webapp/src/app/AppShell.tsx`
- Delete: `webapp/src/components/StatusCard.tsx`
- Test: `webapp/src/features/status/StatusPanel.test.tsx`

- [ ] **Step 1: Write failing polling behavior tests**

Required tests:
- no overlapping requests
- pause/resume on visibility change
- stale response is ignored
- partial failure degrades only affected card

- [ ] **Step 2: Run tests to verify fail**

Run: `npm run test -- --run webapp/src/features/status/StatusPanel.test.tsx`
Expected: FAIL

- [ ] **Step 3: Implement custom polling hook**

Policy:
- 15s interval
- 8s request timeout
- no burst retry
- pause when document hidden
- cleanup timers on unmount

- [ ] **Step 4: Implement status panel UI**

Render:
- health summary card
- tools count/preview card
- error message per card when endpoint fails

- [ ] **Step 5: Run status tests**

Run: `npm run test -- --run webapp/src/features/status/StatusPanel.test.tsx`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add webapp/src/features/status webapp/src/app/AppShell.tsx
git rm webapp/src/components/StatusCard.tsx
git commit -m "feat(webapp): rebuild status panel with deterministic polling"
```

### Task 5: Rebuild workflow feature with parity interactions

**Files:**
- Create: `webapp/src/features/workflow/WorkflowPanel.tsx`
- Create: `webapp/src/features/workflow/graphSeed.ts`
- Create: `webapp/src/features/workflow/types.ts`
- Modify: `webapp/src/app/AppShell.tsx`
- Delete: `webapp/src/components/WorkflowCanvas.tsx`
- Test: `webapp/src/features/workflow/WorkflowPanel.test.tsx`

- [ ] **Step 1: Write failing workflow parity tests**

Required tests:
- renders nodes and edges from local deterministic seed
- supports node select
- supports node drag
- supports edge connect action

- [ ] **Step 2: Run tests to verify fail**

Run: `npm run test -- --run webapp/src/features/workflow/WorkflowPanel.test.tsx`
Expected: FAIL

- [ ] **Step 3: Implement workflow panel and seed graph**

Requirements:
- local seed graph source only
- no chat-driven run marker coupling
- strong typed nodes/edges definitions

- [ ] **Step 4: Run workflow tests**

Run: `npm run test -- --run webapp/src/features/workflow/WorkflowPanel.test.tsx`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add webapp/src/features/workflow webapp/src/app/AppShell.tsx
git rm webapp/src/components/WorkflowCanvas.tsx
git commit -m "feat(webapp): rebuild workflow canvas with typed local graph"
```

---

## Chunk 3: Integration, cleanup, restart, verification

### Task 6: Remove legacy app components and finalize app composition

**Files:**
- Delete: `webapp/src/App.tsx`
- Delete: `webapp/src/components/` (remaining legacy files)
- Modify: `webapp/src/App.test.tsx`
- Modify: `webapp/src/app/AppShell.tsx`

- [ ] **Step 1: Update shell composition**

Place `StatusPanel`, `WorkflowPanel`, `ChatPanel` in final layout.

- [ ] **Step 2: Remove legacy component imports and dead styles**

Ensure no references to deleted files remain.

- [ ] **Step 3: Run focused tests**

Run: `npm run test -- --run webapp/src/App.test.tsx`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add webapp/src/app/AppShell.tsx webapp/src/App.test.tsx webapp/src/index.css
git rm webapp/src/App.tsx
git rm -r webapp/src/components
git commit -m "refactor(webapp): remove legacy ui and finalize feature-shell composition"
```

### Task 7: End-to-end verification and Docker restart

**Files:**
- Modify (if needed): `webapp/README.md`
- Test: `webapp/e2e/basic.test.ts`

- [ ] **Step 1: Run all UI tests**

Run: `npm run test`
Expected: PASS

- [ ] **Step 2: Run build**

Run: `npm run build`
Expected: PASS

- [ ] **Step 3: Restart app services**

Run: `docker compose up -d --build webapp orchestrator`
Expected: services rebuilt and healthy

- [ ] **Step 4: Verify runtime endpoints**

Run:
- `curl -sS http://localhost:8010/health`
- `curl -sS http://localhost:8010/tools`

Expected: valid JSON responses

- [ ] **Step 5: Manual smoke checklist at `http://localhost:3010`**

Checklist:
- page loads without console errors
- status cards populate
- workflow canvas renders and interactions work
- chat submit sends `workspace_path`
- chat error path clearly handles Ollama unavailable message

- [ ] **Step 6: Final commit**

```bash
git add webapp/README.md webapp/e2e/basic.test.ts
git commit -m "test(webapp): verify rebuilt ui integration and runtime behavior"
```
