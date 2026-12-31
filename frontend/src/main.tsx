import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { ChatPage } from "./chat/ChatPage";
import "./index.css";

const DashboardPage = lazy(() => import("./dashboard/DashboardPage"));
const isDashboard = window.location.pathname.startsWith("/dashboard");

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Suspense fallback={null}>{isDashboard ? <DashboardPage /> : <ChatPage />}</Suspense>
  </StrictMode>,
);
