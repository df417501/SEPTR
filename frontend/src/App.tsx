import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Contacts } from "./pages/Contacts";
import { Dashboard } from "./pages/Dashboard";
import { HospitalDetail } from "./pages/HospitalDetail";
import { HospitalList } from "./pages/HospitalList";
import { IdentityReview } from "./pages/IdentityReview";
import { Pipeline } from "./pages/Pipeline";
import { Search } from "./pages/Search";
import { Settings } from "./pages/Settings";
import { Statistics } from "./pages/Statistics";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="hospitals" element={<HospitalList />} />
        <Route path="hospitals/:profileId" element={<HospitalDetail />} />
        <Route path="identity-review" element={<IdentityReview />} />
        <Route path="contacts" element={<Contacts />} />
        <Route path="pipeline" element={<Pipeline />} />
        <Route path="search" element={<Search />} />
        <Route path="statistics" element={<Statistics />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
