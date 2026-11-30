import { Route, Routes } from "react-router-dom";
import RequireAuth from "./auth/RequireAuth";
import Layout from "./components/Layout";
import AuthPage from "./pages/AuthPage";
import CheckFarm from "./pages/CheckFarm";
import DistrictPage from "./pages/DistrictPage";
import HomeMap from "./pages/HomeMap";
import MyFarms from "./pages/MyFarms";
import MyHistory from "./pages/MyHistory";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        {/* public pages: anyone can browse */}
        <Route path="/" element={<HomeMap />} />
        <Route path="/district/:code" element={<DistrictPage />} />
        <Route path="/check" element={<CheckFarm />} />   {/* visible to all; Analyze needs login */}
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        {/* logged-in only */}
        <Route path="/farms" element={<RequireAuth><MyFarms /></RequireAuth>} />
        <Route path="/history" element={<RequireAuth><MyHistory /></RequireAuth>} />
      </Route>
    </Routes>
  );
}
