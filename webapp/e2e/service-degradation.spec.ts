import { expect, test } from "@playwright/test";

test("degrades one status card without blanking the page", async ({ page }) => {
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
        "/api/tools": { status: 503, body: { detail: "Tool catalog temporarily unavailable." } },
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

  await expect(page.getByRole("main")).toBeVisible();
  await expect(page.getByTestId("status-health-card")).toContainText("orchestrator");
  await expect(page.getByTestId("status-tools-card")).toContainText("Tool catalog temporarily unavailable.");
  await expect(page.getByTestId("status-live-card")).toContainText("connected");
  await expect(page.getByTestId("chat-message")).toBeVisible();
});

test("keeps chat interactive when backend chat endpoint times out", async ({ page }) => {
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
        "/api/chat": { status: 504, body: { detail: "Upstream timeout" } },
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
  await page.getByTestId("chat-message").fill("run diagnostics");
  await page.getByTestId("chat-send").click();

  await expect(page.getByText("Upstream timeout")).toBeVisible();
  await expect(page.getByTestId("chat-message")).toBeEnabled();
  await expect(page.getByTestId("chat-send")).toBeDisabled();

  await page.getByTestId("chat-message").fill("try again");
  await expect(page.getByTestId("chat-send")).toBeEnabled();
});
