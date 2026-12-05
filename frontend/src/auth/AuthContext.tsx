// =====================================================================================
// AuthContext.tsx - WHO IS LOGGED IN (shared by all pages).
//
// How login works:
//   1. login/register sends email + password to the server.
//   2. The server answers with a "token" (a signed ticket) and the user's name.
//   3. The token is saved in the browser (localStorage), so the user stays logged in
//      after closing the tab. Every request to the server sends this token.
//   4. When the website opens, we ask the server "/auth/me" to check the saved token.
//
// Any page can read the login state with:   const { user, login, logout } = useAuth();
// =====================================================================================
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import * as api from "../api/client";
import type { User } from "../types";

// What every page can use from useAuth().
interface AuthState {
  user: User | null;                  // null = nobody is logged in
  ready: boolean;                     // false while we check a saved token
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

/** Wraps the whole app (see main.tsx) and keeps the login state. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const queryClient = useQueryClient();

  // Log out: forget the token, the user and their saved farms list.
  // (useCallback keeps the same function between renders, so the effect below runs only once.)
  const logout = useCallback(() => {
    api.setToken(null);
    setUser(null);
    queryClient.removeQueries({ queryKey: ["farms"] });
  }, [queryClient]);

  // When the website opens: check the saved token (if there is one) with the server.
  useEffect(() => {
    api.setUnauthorizedHandler(logout);   // if the server says "token expired", log out
    if (!api.getToken()) {
      setReady(true);
      return;
    }
    api.getMe()
      .then((answer) => setUser(answer.user))
      .catch(() => api.setToken(null))    // token no longer valid: forget it
      .finally(() => setReady(true));
    return () => api.setUnauthorizedHandler(null);
  }, [logout]);

  // Everything we share with the pages (useMemo: only rebuilt when user/ready change).
  const value = useMemo<AuthState>(() => ({
    user,
    ready,
    logout,
    login: async (email, password) => {
      const answer = await api.login(email, password);
      api.setToken(answer.token);
      setUser(answer.user);
    },
    register: async (name, email, password) => {
      const answer = await api.register(name, email, password);
      api.setToken(answer.token);
      setUser(answer.user);
    },
  }), [user, ready, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Read the login state from any page or component. */
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
