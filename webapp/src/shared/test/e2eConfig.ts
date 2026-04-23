export type E2ETestStreamStep = { type: string; data?: string };

export type E2ETestConfig = {
  api?: Record<string, { status?: number; body: unknown }>;
  stream?: E2ETestStreamStep[];
};

export function readE2ETestConfig(): E2ETestConfig | undefined {
  if (typeof window === "undefined") {
    return undefined;
  }

  const injected = (window as Window & { __LPA_E2E__?: E2ETestConfig }).__LPA_E2E__;
  if (injected) {
    return injected;
  }

  try {
    const stored = window.localStorage.getItem("__LPA_E2E__");
    if (stored) {
      return JSON.parse(stored) as E2ETestConfig;
    }
  } catch {
    // Ignore missing or malformed test config.
  }

  return undefined;
}
