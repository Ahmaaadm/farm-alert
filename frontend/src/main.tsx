// Where the app starts. index.html loads this file, and it puts <App /> on the page.
// The wrappers around <App /> give every page a few extras:
// - QueryClientProvider: loads data from the server and keeps it for a while
// - BrowserRouter: lets each page have its own address (/, /check, /farms...)
// - AuthProvider: knows who is logged in (auth/AuthContext.tsx)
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
