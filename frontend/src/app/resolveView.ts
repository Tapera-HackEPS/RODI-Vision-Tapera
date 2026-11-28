export type View = "mobile" | "dashboard";
export type DeviceEnv = { uaMobile?: boolean; coarse: boolean; minScreen: number };

export const VIEW_KEY = "rodi.view";
const isView = (v: string | null): v is View => v === "mobile" || v === "dashboard";

/** ?view= wins, then the stored choice, then device auto-detection. */
export function resolveView(search: string, stored: string | null, env: DeviceEnv): View {
  const q = new URLSearchParams(search).get("view");
  if (isView(q)) return q;
  if (isView(stored)) return stored;
  if (env.uaMobile) return "mobile";
  return env.coarse && env.minScreen < 820 ? "mobile" : "dashboard";
}

export function deviceEnv(): DeviceEnv {
  const nav = navigator as Navigator & { userAgentData?: { mobile?: boolean } };
  return {
    uaMobile: nav.userAgentData?.mobile,
    coarse: window.matchMedia?.("(pointer: coarse)").matches ?? false,
    minScreen: Math.min(window.screen.width, window.screen.height),
  };
}
