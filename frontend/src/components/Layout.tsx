import { NavLink, Outlet } from "react-router-dom";

const navItems = [
  { to: "/", label: "Dashboard" },
  { to: "/contacts", label: "Contact Directory" },
  { to: "/hospitals", label: "Hospitals" },
  { to: "/search", label: "Search" },
  { to: "/identity-review", label: "Identity Review" },
  { to: "/pipeline", label: "Pipeline" },
  { to: "/statistics", label: "Statistics" },
  { to: "/settings", label: "Settings" },
];

export function Layout() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">S</div>
          <div>
            <strong>SEPTR</strong>
            <span>Hospital Contact Finder</span>
          </div>
        </div>

        <nav className="nav-list" aria-label="Primary navigation">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-card">
          <span className="eyebrow">MVP mode</span>
          <p>No authentication is enabled. Use on trusted networks only.</p>
        </div>
      </aside>

      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
