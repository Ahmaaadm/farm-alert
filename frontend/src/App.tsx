// Which address shows which page.
//
//   /                  HomeMap        the national map (everyone)
//   /district/LB44     DistrictPage   one district (everyone)
//   /check             CheckFarm      check a farm (anyone can look, Analyze needs login)
//   /login, /register  AuthPage
//   /farms             MyFarms        logged in only
//   /history           MyHistory      logged in only
//   /ask               AskAdvice      logged in only (short farming questions to the AI)
//
// All pages are shown inside Layout (the top bar and the footer).
import { Route, Routes } from "react-router-dom";
import RequireAuth from "./auth/RequireAuth";
import Layout from "./components/Layout";
import AskAdvice from "./pages/AskAdvice";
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
        <Route path="/check" element={<CheckFarm />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />

        {/* logged-in only: <RequireAuth> sends other visitors to the login page */}
        <Route path="/farms" element={<RequireAuth><MyFarms /></RequireAuth>} />
        <Route path="/history" element={<RequireAuth><MyHistory /></RequireAuth>} />
        <Route path="/ask" element={<RequireAuth><AskAdvice /></RequireAuth>} />
      </Route>
    </Routes>
  );
}
