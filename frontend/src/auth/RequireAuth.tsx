// =====================================================================================
// RequireAuth.tsx - A "GUARD" FOR PRIVATE PAGES (My farms, History).
//
// Used in App.tsx around the private pages:
//   - still checking the saved login?  -> show "Loading..."
//   - not logged in?                   -> go to /login, and come back here after login
//   - logged in?                       -> show the page
// =====================================================================================
import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Loading } from "../components/Status";
import { useAuth } from "./AuthContext";

export default function RequireAuth({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  const location = useLocation();

  if (!ready) return <Loading />;

  if (!user) {
    // remember this page in "?next=..." so the login page can send the user back here
    const here = location.pathname + location.search;
    return <Navigate to={`/login?next=${encodeURIComponent(here)}`} replace />;
  }

  return <>{children}</>;
}
