import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { UserMenu } from "./auth";
import { VIEW_KEY, type View } from "./resolveView";

export function Header({ view, children }: { view: View; children?: ReactNode }) {
  const nav = useNavigate();
  const other: View = view === "mobile" ? "dashboard" : "mobile";
  const go = () => { localStorage.setItem(VIEW_KEY, other); nav(other === "mobile" ? "/m" : "/d"); };
  return (
    <header className="appbar">
      <Link to={view === "mobile" ? "/m" : "/d"} className="brand" aria-label="Rodi Vision, inicio">
        <img src="/logo-rodi.png" alt="" width={74} height={43} />
        <span>Vision</span>
      </Link>
      <div className="appbar-slot">{children}</div>
      <UserMenu />
      {view === "mobile" && <Link to="/m/guia" className="help-btn" aria-label="Ayuda">?</Link>}
      <button type="button" className="ghost" onClick={go}>{view === "mobile" ? "Ver panel" : "Modo recepción"}</button>
    </header>
  );
}
