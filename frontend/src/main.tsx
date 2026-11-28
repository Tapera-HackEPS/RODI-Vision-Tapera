import { StrictMode, Suspense, lazy } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { AuthGate } from "./app/auth";
import { DeviceRouter } from "./app/DeviceRouter";
import "./styles.css";

const MobileApp = lazy(() => import("./routes/mobile/MobileApp"));
const DashboardApp = lazy(() => import("./routes/dashboard/DashboardApp"));

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthGate>
      <BrowserRouter>
        <Suspense fallback={<div className="screen muted">Cargando…</div>}>
          <DeviceRouter mobile={<MobileApp />} dashboard={<DashboardApp />} />
        </Suspense>
      </BrowserRouter>
    </AuthGate>
  </StrictMode>,
);
