// =====================================================================================
// main.tsx - THE STARTING POINT of the website.
//
// The browser opens index.html, which loads this file. It puts the whole app (<App />)
// on the page inside 4 "wrappers"; each wrapper gives every page one extra ability:
//   1. QueryClientProvider - loads data from the server and remembers it (cache)
//   2. BrowserRouter       - lets us have several pages with their own address (/, /check, ...)
//   3. AuthProvider        - knows who is logged in (see auth/AuthContext.tsx)
//   4. React.StrictMode    - extra warnings while developing (no effect for the user)
// =====================================================================================
import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import "leaflet/dist/leaflet.css";   // styles of the maps
import "./index.css";                // our own styles (colours, cards, buttons)
import "./i18n";                     // English / Arabic texts
import App from "./App";
import { AuthProvider } from "./auth/AuthContext";

// Data from the server is kept for 5 minutes before it is asked again;
// a failed request is tried 1 more time.
const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 5 * 60_000, retry: 1 } },
});

// Put the app inside <div id="root"> of index.html.
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
