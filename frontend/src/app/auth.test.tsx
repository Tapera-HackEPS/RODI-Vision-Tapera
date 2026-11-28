import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { api, setTokenGetter } from "../api/client";
import { AuthGate, IntakeLink, UserMenu } from "./auth";

const auth0 = vi.hoisted(() => ({ state: {} as Record<string, unknown> }));
vi.mock("@auth0/auth0-react", () => ({
  Auth0Provider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useAuth0: () => auth0.state,
}));

const CFG = { domain: "rodi.eu.auth0.com", clientId: "abc", audience: "https://api.rodi.vision" };
afterEach(() => { vi.restoreAllMocks(); setTokenGetter(null); });

test("without Auth0 config the app renders as before", () => {
  render(<AuthGate config={null}><p>app</p></AuthGate>);
  expect(screen.getByText("app")).toBeVisible();
});

test("signed out: login screen, Entrar starts Universal Login", async () => {
  const loginWithRedirect = vi.fn();
  auth0.state = { isLoading: false, isAuthenticated: false, loginWithRedirect };
  render(<AuthGate config={CFG}><p>app</p></AuthGate>);
  expect(screen.queryByText("app")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
  expect(loginWithRedirect).toHaveBeenCalled();
});

test("signed in: API calls carry the Auth0 access token", async () => {
  auth0.state = { isLoading: false, isAuthenticated: true, getAccessTokenSilently: async () => "tok123", user: { name: "Laia" } };
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("[]"));
  render(<AuthGate config={CFG}><p>app</p></AuthGate>);
  expect(screen.getByText("app")).toBeVisible();
  await api.listInspections();
  expect(new Headers(fetch.mock.calls[0][1]!.headers).get("Authorization")).toBe("Bearer tok123");
});

test("user menu shows the name and signs out", async () => {
  const logout = vi.fn();
  auth0.state = { isAuthenticated: true, user: { name: "Laia" }, logout };
  render(<UserMenu enabled />);
  expect(screen.getByText("Laia")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Salir" }));
  expect(logout).toHaveBeenCalled();
});

test("with a token the workshop sheet is fetched with it and opened in a new window", async () => {
  setTokenGetter(async () => "tok123");
  const doc = { open: vi.fn(), write: vi.fn(), close: vi.fn() };
  vi.spyOn(window, "open").mockReturnValue({ document: doc } as unknown as Window);
  const fetch = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<h1>Ficha</h1>"));
  render(<IntakeLink id="i1" className="btn">Hoja de taller</IntakeLink>);
  await userEvent.click(screen.getByRole("link", { name: "Hoja de taller" }));
  await vi.waitFor(() => expect(doc.write).toHaveBeenCalledWith("<h1>Ficha</h1>"));
  expect(String(fetch.mock.calls[0][0])).toBe("/api/inspections/i1/intake");
  expect(new Headers(fetch.mock.calls[0][1]!.headers).get("Authorization")).toBe("Bearer tok123");
});

test("without a token the workshop sheet is a plain link", () => {
  render(<IntakeLink id="i1">Hoja de taller</IntakeLink>);
  expect(screen.getByRole("link", { name: "Hoja de taller" })).toHaveAttribute("href", "/api/inspections/i1/intake");
});
