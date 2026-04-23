const STORAGE_KEY = "orchestrator_api_key";

function safeLocalStorage(): Storage | null {
  try {
    if (typeof window === "undefined") {
      return null;
    }
    const storage = window.localStorage;
    return storage && typeof storage.getItem === "function" ? storage : null;
  } catch {
    return null;
  }
}

export function readApiKeyFromStorage(): string | null {
  return safeLocalStorage()?.getItem(STORAGE_KEY) ?? null;
}

export function writeApiKeyToStorage(value: string): void {
  safeLocalStorage()?.setItem(STORAGE_KEY, value);
}
