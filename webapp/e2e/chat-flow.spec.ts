import { expect, test } from "@playwright/test";

test("submits a chat and shows the reply", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
    const config = {
      api: {
        "/api/health": {
          body: {
            ok: true,
            service: "orchestrator",
            model_endpoint: "http://host.docker.internal:11434/v1",
            model_name: "gemma4:e2b",
            timestamp: "2026-03-27T12:00:00.000Z",
          },
        },
        "/api/tools": { body: { ok: true, tools: [{ server: "core", name: "list_dir" }] } },
        "/api/chat": {
          body: {
            ok: true,
            thread_id: "thread-1",
            reply: "Got it. I inspected the workspace.",
            tool_used: {
              server: "core",
              tool: "list_dir",
              workspace_path: "/Users/matthew/Projects/LocalPersonalAgent",
              arguments: {},
              result: "Tool output",
            },
          },
        },
      },
      stream: [{ type: "open" }, { type: "message", data: "connected" }],
    };
    localStorage.setItem("__LPA_E2E__", JSON.stringify(config));
    window.__LPA_E2E__ = config;

    const originalFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const url = typeof input === "string" ? input : input.url;
      const endpoint = new URL(url, window.location.origin).pathname;
      const mock = config.api?.[endpoint as keyof typeof config.api];
      if (mock) {
        const status = mock.status ?? 200;
        return new Response(JSON.stringify(mock.body), {
          status,
          headers: { "Content-Type": "application/json" },
        });
      }

      return originalFetch(input, init);
    };
  });

  await page.goto("/");

  await expect(page.getByTestId("status-health-card")).toContainText("orchestrator");
  await expect(page.getByTestId("status-tools-card")).toContainText("Count: 1");
  await expect(page.getByTestId("live-stream-status")).toHaveText("connected");

  await page.getByTestId("chat-message").fill("Inspect the workspace");
  await page.getByTestId("chat-send").click();

  await expect(page.getByTestId("chat-timeline")).toContainText("You");
  await expect(page.getByTestId("chat-timeline")).toContainText("Got it. I inspected the workspace.");
  await expect(page.getByTestId("chat-timeline").locator("summary")).toContainText("Tool output");
});
