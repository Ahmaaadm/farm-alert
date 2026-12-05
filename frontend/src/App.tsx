// =====================================================================================
// App.tsx - THE LIST OF PAGES (which address shows which page).
//
//   Address              Page file                 Who can open it
//   /                    pages/HomeMap.tsx         everyone   (national map)
//   /district/LB44       pages/DistrictPage.tsx    everyone   (one district)
//   /check               pages/CheckFarm.tsx       everyone   (the Analyze button needs login)
//   /login, /register    pages/AuthPage.tsx        everyone
//   /farms               pages/MyFarms.tsx         logged-in users only
//   /history             pages/MyHistory.tsx       logged-in users only
//
// Every page is shown inside <Layout> (components/Layout.tsx): the green top bar + footer.
// =====================================================================================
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
        <Route path="/check" element={<CheckFarm />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />

        {/* logged-in only: <RequireAuth> sends other visitors to the login page */}
        <Route path="/farms" element={<RequireAuth><MyFarms /></RequireAuth>} />
        <Route path="/history" element={<RequireAuth><MyHistory /></RequireAuth>} />
      </Route>
    </Routes>
  );
}
