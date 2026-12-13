// Wraps the pages that need an account (My farms and History).
// If you're not logged in you're sent to the login page, and come back here after.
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
