# LocalPersonalAgent Hardening & Test Upgrade Plan

> **For agentic workers:** REQUIRED: use `@superpowers:subagent-driven-development` (or `@superpowers:executing-plans` if subagents are unavailable). Track progress with checkbox steps.

**Goal:** Harden the existing LocalPersonalAgent stack and replace placeholder coverage with real integration, E2E, and failure-path tests.

**Architecture:** Keep the current orchestrator/webapp/MCP topology. Pull repeated env, URL, path, and domain rules into explicit shared modules, then verify the stack with layered tests: unit helpers, HTTP contract tests, compose smoke checks, and Playwright critical paths.

**Tech Stack:** Python/FastAPI/httpx/redis/pytest, React/Vite/Vitest/Playwright, Docker Compose, MCP over SSE.

---

### Task 1: Centralize orchestrator config and model client boundaries

**Files:**
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/config.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/llm_client.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/main.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/agent_service.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/workspace.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/test_config.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/test_agent_service.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_settings_reject_missing_required_env(monkeypatch): ...
def test_llm_client_builds_chat_url(): ...
def test_agent_service_handles_bad_model_payload(monkeypatch): ...
```

- [ ] **Step 2: Run the targeted tests to verify they fail**

Run: `pytest orchestrator/tests/test_config.py orchestrator/tests/test_agent_service.py -v`

- [ ] **Step 3: Implement the minimal config and client adapter**

Create explicit settings loading, model URL builders, and typed error mapping. Keep `main.py` thin and move upstream request logic out of `AgentService`.

- [ ] **Step 4: Run the targeted tests to verify they pass**

Run: `pytest orchestrator/tests/test_config.py orchestrator/tests/test_agent_service.py -v`

- [ ] **Step 5: Commit**

```bash
git add orchestrator/src orchestrator/tests
git commit -m "refactor(orchestrator): centralize config and model client"
```

### Task 2: Add bounded queue backpressure and event coalescing

**Files:**
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/queue.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/run_events.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/main.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/src/agent_service.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/test_queue.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/test_run_events.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_queue_rejects_over_capacity(): ...
def test_run_events_coalesce_non_critical_updates(): ...
def test_run_events_preserve_milestones(): ...
```

- [ ] **Step 2: Run the targeted tests to verify they fail**

Run: `pytest orchestrator/tests/test_queue.py orchestrator/tests/test_run_events.py -v`

- [ ] **Step 3: Implement bounded concurrency and event batching**

Add explicit queue limits, backoff, and a small batching layer so token-level noise does not flood Redis Streams.

- [ ] **Step 4: Run the targeted tests to verify they pass**

Run: `pytest orchestrator/tests/test_queue.py orchestrator/tests/test_run_events.py -v`

- [ ] **Step 5: Commit**

```bash
git add orchestrator/src orchestrator/tests
git commit -m "feat(orchestrator): add queue backpressure and event batching"
```

### Task 3: Share MCP security policy helpers across tools

**Files:**
- Create: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/shared/__init__.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/shared/policy.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/mcp-core/main.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/mcp-web/main.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/mcp-data/main.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/mcp-git/main.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/shared/tests/test_policy.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/mcp-core/tests/test_core_tools.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/mcp-servers/mcp-web/tests/test_web_tools.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_path_policy_blocks_escape_attempts(): ...
def test_allowlist_parser_handles_wildcard_and_explicit_hosts(): ...
```

- [ ] **Step 2: Run the targeted tests to verify they fail**

Run: `pytest mcp-servers/shared/tests/test_policy.py mcp-servers/mcp-core/tests/test_core_tools.py mcp-servers/mcp-web/tests/test_web_tools.py -v`

- [ ] **Step 3: Implement shared policy helpers**

Normalize real paths, enforce deny-by-default path checks, and reuse one allowlist parser across all MCP services.

- [ ] **Step 4: Run the targeted tests to verify they pass**

Run: `pytest mcp-servers/shared/tests/test_policy.py mcp-servers/mcp-core/tests/test_core_tools.py mcp-servers/mcp-web/tests/test_web_tools.py -v`

- [ ] **Step 5: Commit**

```bash
git add mcp-servers/shared mcp-servers/mcp-core mcp-servers/mcp-web mcp-servers/mcp-data mcp-servers/mcp-git
git commit -m "refactor(mcp): share security policy helpers"
```

### Task 4: Upgrade orchestrator integration coverage with real fixtures

**Files:**
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/conftest.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/test_api_integration.py`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/test_agent_service.py`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/orchestrator/tests/fixtures/mock_lm_studio.py`

- [ ] **Step 1: Write the failing integration tests**

```python
def test_chat_authorized_happy_path(): ...
def test_chat_rejects_bad_model_response(): ...
def test_tool_timeout_falls_back_cleanly(): ...
```

- [ ] **Step 2: Run the targeted tests to verify they fail**

Run: `pytest orchestrator/tests/test_api_integration.py orchestrator/tests/test_agent_service.py -v`

- [ ] **Step 3: Build shared fixtures and mocks**

Add reusable fixtures for a fake Ollama server, a fake MCP session, and common env setup so the tests exercise real wiring instead of toy asserts.

- [ ] **Step 4: Run the targeted tests to verify they pass**

Run: `pytest orchestrator/tests/test_api_integration.py orchestrator/tests/test_agent_service.py -v`

- [ ] **Step 5: Commit**

```bash
git add orchestrator/tests
git commit -m "test(orchestrator): add integration fixtures and failure coverage"
```

### Task 5: Strengthen webapp unit tests and shared API contracts

**Files:**
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/client.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/client.test.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/chatClient.test.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/statusClient.test.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/errors.test.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/guards.test.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/normalize.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/App.test.tsx`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/shared/api/testFixtures.ts`

- [ ] **Step 1: Write the failing tests**

```ts
test("rejects non-/api paths", ...)
test("maps non-JSON error bodies to fallback messages", ...)
test("normalizes tool result shapes consistently", ...)
```

- [ ] **Step 2: Run the unit test suite to verify failures**

Run: `npm run test`

- [ ] **Step 3: Implement the missing helpers and fixtures**

Keep the API client strict, reuse fixtures for common payloads, and expand edge-case assertions rather than adding more duplicate happy-path checks.

- [ ] **Step 4: Run the unit test suite to verify it passes**

Run: `npm run test`

- [ ] **Step 5: Commit**

```bash
git add webapp/src webapp/src/shared/api
git commit -m "test(webapp): expand shared api coverage"
```

### Task 6: Add critical-path Playwright E2E coverage

**Files:**
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/playwright.config.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/e2e/basic.test.ts`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/webapp/e2e/chat-flow.spec.ts`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/webapp/e2e/sse-reconnect.spec.ts`
- Create: `/Users/matthew/Projects/LocalPersonalAgent/webapp/e2e/service-degradation.spec.ts`
- Modify: `/Users/matthew/Projects/LocalPersonalAgent/webapp/src/app/App.tsx`

- [ ] **Step 1: Write the failing E2E tests**

```ts
test("submits a chat and shows the reply", ...)
test("recovers after SSE reconnect", ...)
test("degrades one status card without blanking the page", ...)
```

- [ ] **Step 2: Run Playwright to verify the new tests fail**

Run: `npm run test:e2e`

- [ ] **Step 3: Add any stable selectors or test hooks needed**

Keep the UI changes minimal and explicit so the E2E suite tests real user flows instead of brittle DOM structure.

- [ ] **Step 4: Run Playwright to verify the tests pass**

Run: `npm run test:e2e`

- [ ] **Step 5: Commit**

```bash
git add webapp/e2e webapp/playwright.config.ts webapp/src/app/App.tsx
git commit -m "test(webapp): add critical path e2e coverage"
```

### Task 7: Run the compose smoke gate and final verification

**Files:**
- None, unless a broken contract requires a small fix in a prior task.

- [ ] **Step 1: Bring the stack up under Docker Compose**

Run: `docker compose up -d --build`

- [ ] **Step 2: Run the backend and MCP test slices**

Run: `pytest orchestrator/tests/test_api_integration.py orchestrator/tests/test_agent_service.py -v && pytest mcp-servers/shared/tests/test_policy.py mcp-servers/mcp-core/tests/test_core_tools.py mcp-servers/mcp-web/tests/test_web_tools.py -v`

- [ ] **Step 3: Run the webapp checks**

Run: `npm run test && npm run build && npm run test:e2e`

- [ ] **Step 4: Fix any remaining failures and rerun the gate**

Keep the failure surface small; only change code that the smoke gate proves is broken.

---

**Done when:**
- Orchestrator config, client, and queue behavior are explicit and covered by tests.
- MCP security rules are centralized and enforced consistently.
- Webapp unit, integration, and Playwright tests cover the important success and failure paths.
- `docker compose up -d --build`, `pytest`, `npm run test`, `npm run build`, and `npm run test:e2e` all pass.
