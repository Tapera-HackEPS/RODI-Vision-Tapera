import { Auth0Provider, useAuth0 } from "@auth0/auth0-react";
import type { ReactNode } from "react";
import { api, hasToken, setTokenGetter } from "../api/client";

export type AuthConfig = { domain: string; clientId: string; audience: string };

const env = import.meta.env;
/** Auth0 is on only when the three VITE_AUTH0_* values are set (frontend/.env.local or build args). */
export const AUTH_CONFIG: AuthConfig | null =
  env.VITE_AUTH0_DOMAIN && env.VITE_AUTH0_CLIENT_ID && env.VITE_AUTH0_AUDIENCE
    ? { domain: env.VITE_AUTH0_DOMAIN, clientId: env.VITE_AUTH0_CLIENT_ID, audience: env.VITE_AUTH0_AUDIENCE }
    : null;

function Gate({ children }: { children: ReactNode }) {
  const { isLoading, isAuthenticated, loginWithRedirect, getAccessTokenSilently, error } = useAuth0();
  // Set during render, before the children mount and fire their first requests.
  setTokenGetter(isAuthenticated ? async () => String(await getAccessTokenSilently()) : null);
  if (isLoading) return <main className="screen muted">Cargando…</main>;
  if (isAuthenticated) return <>{children}</>;
  return (
    <main className="screen stack login">
      <img src="/logo-rodi.png" alt="Rodi Motor Services" width={148} height={86} />
      <h1>Rodi Vision</h1>
      <p className="muted">Entra con tu cuenta del taller para hacer recepciones o ver el panel.</p>
      {error && <p className="error" role="alert">No se ha podido entrar: {error.message}</p>}
      <button type="button" className="primary wide" onClick={() => loginWithRedirect()}>Entrar</button>
    </main>
  );
}

/** Universal Login (PKCE). Refresh tokens in localStorage: Safari blocks the silent-auth iframe, and a
 * receptionist must not be sent to the login page by a reload in the middle of an intake. */
export function AuthGate({ children, config = AUTH_CONFIG }: { children: ReactNode; config?: AuthConfig | null }) {
  if (!config) return <>{children}</>;
  return (
    <Auth0Provider domain={config.domain} clientId={config.clientId} cacheLocation="localstorage" useRefreshTokens
      authorizationParams={{ redirect_uri: window.location.origin, audience: config.audience }}>
      <Gate>{children}</Gate>
    </Auth0Provider>
  );
}

export function UserMenu({ enabled = AUTH_CONFIG !== null }: { enabled?: boolean }) {
  if (!enabled) return null;
  return <SignedInUser />;
}

function SignedInUser() {
  const { user, logout, isAuthenticated } = useAuth0();
  if (!isAuthenticated) return null;
  return (
    <span className="user-menu">
      <span className="user-name">{user?.name ?? user?.email}</span>
      <button type="button" className="ghost" onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}>Salir</button>
    </span>
  );
}

/** Link to the staff-only workshop sheet: a plain link without Auth0, a token-authenticated window with it. */
export function IntakeLink({ id, className, children, label }: { id: string; className?: string; children: ReactNode; label?: string }) {
  return (
    <a href={`/api/inspections/${id}/intake`} target="_blank" rel="noreferrer" className={className} aria-label={label}
      onClick={(e) => { if (hasToken()) { e.preventDefault(); void api.openIntake(id).catch((err) => alert((err as Error).message)); } }}>
      {children}
    </a>
  );
}
