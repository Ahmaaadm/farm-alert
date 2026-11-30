// Who is logged in. The token lives in localStorage; the user is checked with /auth/me on load.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import * as api from "../api/client";
import type { User } from "../types";

interface AuthState {
  user: User | null;
  ready: boolean;                     // false while we check a saved token
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const queryClient = useQueryClient();

  const logout = useCallback(() => {
    api.setToken(null);
    setUser(null);
    queryClient.removeQueries({ queryKey: ["farms"] });
  }, [queryClient]);

  useEffect(() => {
    api.setUnauthorizedHandler(logout);
    if (!api.getToken()) { setReady(true); return; }
    api.getMe().then((r) => setUser(r.user)).catch(() => api.setToken(null)).finally(() => setReady(true));
    return () => api.setUnauthorizedHandler(null);
  }, [logout]);

  const value = useMemo<AuthState>(() => ({
    user, ready, logout,
    login: async (email, password) => { const r = await api.login(email, password); api.setToken(r.token); setUser(r.user); },
    register: async (name, email, password) => {
      const r = await api.register(name, email, password); api.setToken(r.token); setUser(r.user);
    },
  }), [user, ready, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
