# LocalPersonalAgent Webapp Rebuild Design

## Summary
Rebuild the existing web application component from scratch while keeping the same functional scope: workflow canvas, chat panel, status panels, and workspace path input. The implementation uses clean TypeScript boundaries, focused feature modules, and a restrained, intentional UI system that avoids the current over-animated/generic dark dashboard style.

## Scope

### In Scope
- Replace the current `webapp/src` UI implementation with a clean modular architecture.
- Preserve feature parity:
  - chat request flow (`/api/chat`)
  - workspace path input sent with chat payload
  - workflow canvas view
  - status panels for service/tool visibility
- Keep Docker/dev/build/test workflow functioning.

### Out of Scope
- Backend/orchestrator behavior changes beyond what UI integration requires.
- New product features (auth redesign, multi-workspace persistence, plugin architecture).
- Mobile-native app behavior beyond responsive web layout.

## Goals
- Strong type safety with explicit shared contracts for API payloads/responses.
- Clear module boundaries so features can be tested independently.
- Intentional visual identity: technical editorial, high legibility, restrained accents.
- Predictable runtime behavior with robust error handling for unavailable services.

## Architecture

### Module Structure
- `src/app/`
  - `AppShell.tsx`: structural layout only (header/nav/panels)
  - `providers.tsx`: app-level providers (strict wrappers only; no mandatory query client)
- `src/features/chat/`
  - chat timeline, compose form, workspace path input, request lifecycle
- `src/features/workflow/`
  - React Flow canvas and workflow node/edge state management
- `src/features/status/`
  - health/tools cards and polling logic
- `src/shared/api/`
  - typed HTTP client, endpoint functions, response guards
- `src/shared/types/`
  - app-wide type contracts (`ApiChatRequest`, `ApiChatResponse`, `ToolExecution`, `HealthResponse`, etc.)
- `src/shared/ui/`
  - minimal reusable presentational primitives (panel, badge, section title)

### State Ownership and Interfaces
- `AppShell`
  - owns only panel layout state (active view/tab if needed)
  - passes no API data directly
- `chat` feature
  - owns `threadId`, draft message text, `workspacePath`, timeline entries
  - uses `shared/api/chatClient` for submit
- `status` feature
  - owns health/tools query state and polling lifecycle
  - exposes presentational card props internally only
- `workflow` feature
  - owns node/edge graph state and interaction handlers
  - receives no runtime mutations from `chat` in this phase

### Feature Entry Interfaces
- `AppShell`
  - renders `StatusPanel`, `WorkflowPanel`, `ChatPanel`
  - passes no business payload props
- `ChatPanel`
  - internal state only; no required parent props
- `WorkflowPanel`
  - internal state only; no required parent props
- `StatusPanel`
  - internal polling state only; no required parent props

### Separation Rules
- Feature components do not call `fetch`/`axios` directly.
- API parsing/validation lives only in `shared/api`.
- `AppShell` does not contain business logic.
- Shared types are imported from one source of truth in `shared/types`.

### Cross-Feature Contract Boundaries
- No direct `chat -> workflow` mutation path in this rebuild.
- Chat and workflow communicate only through shared app-shell composition.
- Any future coupling (for example, workflow run markers from chat events) requires a dedicated typed contract and is out of this scope.

## Data Flow

### Chat Flow
1. User submits message and workspace path.
2. Chat feature constructs typed payload:
   - `message`
   - `workspace_path`
   - `allow_tools`
   - `thread_id`
3. `shared/api/chatClient` sends request to `/api/chat`.
4. Response is normalized into typed UI model.
5. UI updates timeline with success or typed error state.

### API Contract Snapshots
- `POST /api/chat` request:
  - `message: string` (required)
  - `thread_id: string` (required)
  - `allow_tools: boolean` (required)
  - `workspace_path: string` (required)
- `POST /api/chat` success response (2xx):
  - `ok: true`
  - `thread_id: string` (required)
  - `reply: string` (required)
  - `tool_used?: { server: string; tool: string; workspace_path: string; arguments: Record<string, unknown>; result: unknown }`
- `POST /api/chat` error response (non-2xx):
  - `detail?: string`
  - frontend maps HTTP and body to `ApiError`
- `GET /api/health` response:
  - `ok: boolean`
  - `service: string`
  - `timestamp: string`
- `GET /api/tools` response:
  - `ok: boolean`
  - `tools: Array<{ server: string; name: string; description?: string }>`

### `thread_id` Lifecycle
- App initializes with `thread_id = "default"`.
- Rebuild preserves single active thread behavior per browser session.
- `thread_id` is stored in chat feature state and reused for each submit.
- Reset chat returns `thread_id` to `"default"` and clears local timeline.
- If backend response returns a different `thread_id`, client adopts server `thread_id` for the next request.

### Client-Side Input Validation Rules
- `message` must contain at least one non-whitespace character.
- `workspace_path` must be non-empty after trim.
- Invalid input blocks submit and renders inline field-level feedback.

### Status Flow
- Status feature polls:
  - `/api/health`
  - `/api/tools`
- Cards render partial-failure states independently so one failing endpoint does not blank the entire status area.
- Polling policy:
  - interval: 15 seconds
  - request timeout: 8 seconds
  - no burst retry loop; next interval is the retry opportunity
  - pause while tab is hidden; resume when tab is visible
  - cleanup polling timers on component unmount
  - ignore stale responses by request timestamp guard
  - do not allow overlapping polls for the same endpoint

### Workflow Flow
- Workflow feature owns local graph state and rendering.
- For strict parity, this rebuild does not add new run-marker features sourced from chat events.
- Initial graph source: deterministic local seed graph defined in `features/workflow`.
- Reset behavior in this phase: page refresh rehydrates from the same local seed graph.

## Error Handling
- Unified `ApiError` model:
  - `network`
  - `client`
  - `server`
  - `validation`
- Ollama unavailable errors are surfaced with direct user guidance.
- Malformed backend payloads fail closed with clear fallback messaging.

### Error Mapping Rules
- `network`:
  - request connection failures
  - request timeouts
- `client`:
  - HTTP 4xx responses
  - request validation failures before send
- `server`:
  - HTTP 5xx responses
- `validation`:
  - response payload mismatch against endpoint guards
- non-JSON/empty error bodies:
  - fallback to generic message by status class while preserving `client`/`server` mapping
- UI behavior:
  - chat failures render inline errors and preserve current input
  - status failures degrade only affected cards
  - chat send is user-triggered only (no automatic resend)

### Ollama Unavailable UX Contract
- Trigger condition:
  - chat response maps to `network` error AND error detail contains Ollama unreachability text
- Required user-facing guidance pattern:
  - "Ollama is unreachable. Start Ollama server and verify localhost:11434 is active."

### Chat Request Runtime Policy
- chat timeout: 20 seconds
- no automatic retry for chat submit
- if a new submit happens while one is in-flight, submit button is disabled until current request resolves
- unmount/navigation cancels in-flight chat request via `AbortController`
- out-of-order responses are ignored by request token guard

## API Configuration
- Browser code uses same-origin `/api/*` paths.
- Vite dev server proxy forwards `/api` to target from `VITE_PROXY_TARGET`.
- Feature modules never hardcode host URLs.

## Polling Mechanism Decision
- Status polling uses a custom hook (`useStatusPolling`) with `setInterval` + visibility handling.
- Query libraries are optional in the app and not used for status polling logic in this rebuild.

## API Normalization Rules
- `tool_used.result` is normalized in `shared/api` for rendering:
  - string stays string
  - object/array serialized with stable `JSON.stringify`
  - null/undefined rendered as empty string

## UI Direction

### Aesthetic Direction
- **Technical editorial**: clean structure, strong hierarchy, restrained motion, readable density.

### Typography
- Headings: `Space Grotesk`
- Body/UI: `IBM Plex Sans`

### Color System
- Neutral graphite base
- Cyan primary accent
- Amber status/signal accent
- Implemented via CSS variables, no hardcoded color scatter.

### Motion
- Minimal and purposeful:
  - panel entrance
  - message insertion
  - expandable tool result details
- No decorative animation loops.

### Responsiveness
- Desktop-first panel layout, then compact stacked layout for narrow widths.
- Chat input and workspace path remain fully usable on smaller screens.

## Testing Strategy

### Parity Checklist (Baseline)
- Chat panel:
  - sends prompt to `/api/chat`
  - includes `workspace_path` in payload
  - renders reply content
  - renders tool execution details when present
- Workflow canvas:
  - renders nodes/edges
  - supports node select
  - supports node drag
  - supports edge connect action
- Status panels:
  - render `/api/health` information
  - render `/api/tools` summary
  - show partial-degrade behavior when one endpoint fails

### Unit Tests
- Chat form behavior, payload mapping, error rendering.
- API guards/normalizers for health/tools/chat endpoints.
- Workflow rendering and typed state updates.
- Status polling behavior tests:
  - no overlapping requests
  - pause/resume on document visibility changes
  - stale response ignored by timestamp guard
- Chat/runtime failure tests:
  - chat timeout mapping to `network`
  - abort-on-unmount does not update state
  - malformed payload maps to `validation`
  - non-JSON error body maps to fallback message

### Integration Checks
- `/api/health` status rendering.
- `/api/tools` data rendering.
- `/api/chat` roundtrip updates timeline and tool details.

### Deterministic Test Setup
- Unit/integration tests use mocked HTTP layer for fixed endpoint payloads.
- One optional smoke path uses running orchestrator for manual verification only.
- Response fixtures are stored under `src/test/fixtures` for repeatability.

### Build & Runtime Checks
- `npm run test`
- `npm run build`
- `docker compose up -d --build webapp orchestrator`
- Manual smoke at `http://localhost:3010`.

## Acceptance Criteria
- Feature parity preserved (chat + workspace path + workflow canvas + status panels).
- Clean TypeScript boundaries with no explicit `any` usage in feature modules and shared API/types.
- UI loads without runtime errors and remains responsive.
- Dockerized app restarts successfully and integrates with orchestrator endpoints.
- Quality gates pass:
  - `npm run test`
  - `npm run build`

## Risks and Mitigations
- **Risk:** Rebuild drops subtle existing behavior.
  - **Mitigation:** Keep feature-level tests and explicit parity checklist.
- **Risk:** Backend response shape drift.
  - **Mitigation:** Central response guards and fallback rendering.
- **Risk:** Visual regressions during rewrite.
  - **Mitigation:** Single theme file + reusable panel primitives.

## Implementation Phasing (Single Plan)
1. Foundation: shared types, API client, guards, shell layout.
2. Chat feature rebuild with workspace path + typed timeline.
3. Status feature rebuild with polling + partial degrade states.
4. Workflow feature rebuild with parity interactions.
5. UI polish + responsive pass + tests + Docker restart verification.
