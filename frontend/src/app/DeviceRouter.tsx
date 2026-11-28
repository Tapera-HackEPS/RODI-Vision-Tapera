import { type ReactNode, useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { VIEW_KEY, deviceEnv, resolveView } from "./resolveView";

/** `/` goes to /m or /d; `?view=` on any URL is remembered. */
export function DeviceRouter({ mobile, dashboard }: { mobile: ReactNode; dashboard: ReactNode }) {
  const { search } = useLocation();
  const q = new URLSearchParams(search).get("view");
  const view = resolveView(search, localStorage.getItem(VIEW_KEY), deviceEnv());
  if (q === "mobile" || q === "dashboard") localStorage.setItem(VIEW_KEY, q);
  return (
    <Routes>
      <Route path="/m/*" element={mobile} />
      <Route path="/d/*" element={dashboard} />
      <Route path="*" element={<Navigate to={view === "mobile" ? "/m" : "/d"} replace />} />
    </Routes>
  );
}

export function useRememberView(view: "mobile" | "dashboard") {
  useEffect(() => localStorage.setItem(VIEW_KEY, view), [view]);
}
