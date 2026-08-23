import { NavLink, Outlet } from "react-router-dom";

const TABS = [
  { to: "/", label: "Jobs", end: true },
  { to: "/applications", label: "Applications" },
  { to: "/stats", label: "Stats" },
  { to: "/prep", label: "Prep" },
];

export default function Layout() {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-zinc-800 bg-zinc-900/60 backdrop-blur sticky top-0 z-10">
        <div className="mx-auto max-w-7xl px-6 h-14 flex items-center gap-8">
          <span className="font-semibold tracking-tight text-emerald-400">
            hw<span className="text-zinc-100">tracker</span>
          </span>
          <nav className="flex gap-1">
            {TABS.map((t) => (
              <NavLink
                key={t.to}
                to={t.to}
                end={"end" in t && t.end}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-md text-sm transition-colors ${
                    isActive
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800"
                  }`
                }
              >
                {t.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl px-6 py-8 flex-1">
        <Outlet />
      </main>
    </div>
  );
}
