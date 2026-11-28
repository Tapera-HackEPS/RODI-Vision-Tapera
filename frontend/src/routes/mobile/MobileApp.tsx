import { Route, Routes, useParams } from "react-router-dom";
import type { Position } from "../../api/types";
import { Header } from "../../app/Header";
import { DamageStep } from "./DamageStep";
import { Guide } from "./Guide";
import { InspectionHub } from "./InspectionHub";
import { ReportStep } from "./ReportStep";
import { Start } from "./Start";
import { TyreStep } from "./TyreStep";

function HubRoute() {
  const { id = "" } = useParams();
  return <InspectionHub inspectionId={id} />;
}

function TyreRoute() {
  const { id = "", pos = "FL" } = useParams();
  return <TyreStep key={`${id}-${pos}`} inspectionId={id} position={pos as Position} />;
}

function DamageRoute() {
  const { id = "" } = useParams();
  return <DamageStep inspectionId={id} />;
}

function ReportRoute() {
  const { id = "" } = useParams();
  return <ReportStep inspectionId={id} />;
}

export default function MobileApp() {
  return (
    <>
      <Header view="mobile" />
      <Routes>
        <Route index element={<Start />} />
        <Route path="guia" element={<Guide />} />
        <Route path="inspections/:id" element={<HubRoute />} />
        <Route path="inspections/:id/tyres/:pos" element={<TyreRoute />} />
        <Route path="inspections/:id/damages" element={<DamageRoute />} />
        <Route path="inspections/:id/report" element={<ReportRoute />} />
      </Routes>
    </>
  );
}
