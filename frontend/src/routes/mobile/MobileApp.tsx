import { Route, Routes } from "react-router-dom";
import { Header } from "../../app/Header";

export default function MobileApp() {
  return (
    <>
      <Header view="mobile" />
      <Routes>
        <Route index element={<main className="screen"><h1>Nueva recepción</h1></main>} />
      </Routes>
    </>
  );
}
