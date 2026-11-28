import { Route, Routes, useParams } from "react-router-dom";
import type { Position } from "../../api/types";
import { Header } from "../../app/Header";
import { InspectionHub } from "./InspectionHub";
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

export default function MobileApp() {
  return (
    <>
      <Header view="mobile" />
      <Routes>
        <Route index element={<Start />} />
        <Route path="inspections/:id" element={<HubRoute />} />
        <Route path="inspections/:id/tyres/:pos" element={<TyreRoute />} />
      </Routes>
    </>
  );
}
