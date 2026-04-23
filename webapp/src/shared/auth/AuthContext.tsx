import React, { createContext, useContext, useState, ReactNode } from "react";
import { readApiKeyFromStorage, writeApiKeyToStorage } from "./storage";

interface AuthContextType {
  apiKey: string;
  setApiKey: (key: string) => void;
  isAuthorized: boolean;
  setIsAuthorized: (val: boolean) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  // Initialize from environment variable or localStorage
  const [apiKey, setApiKeyState] = useState(() => {
    return import.meta.env.VITE_ORCHESTRATOR_API_KEY || readApiKeyFromStorage() || "dev-key-123";
  });
  
  const [isAuthorized, setIsAuthorized] = useState(true);

  const setApiKey = (key: string) => {
    setApiKeyState(key);
    writeApiKeyToStorage(key);
    // Reset authorization state when key changes
    setIsAuthorized(true);
  };

  return (
    <AuthContext.Provider value={{ apiKey, setApiKey, isAuthorized, setIsAuthorized }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
