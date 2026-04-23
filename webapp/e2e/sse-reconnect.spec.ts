import { expect, test } from "@playwright/test";

test("recovers after SSE reconnect", async ({ page }) => {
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
        "/api/tools": { body: { ok: true, tools: [] } },
      },
      stream: [
        { type: "open" },
        { type: "message", data: "connected" },
        { type: "error" },
        { type: "open" },
        { type: "message", data: "reconnected" },
      ],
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

  await expect(page.getByTestId("live-stream-status")).toHaveText("connected");
  await expect(page.getByTestId("live-stream-last-event")).toHaveText("reconnected");
});
