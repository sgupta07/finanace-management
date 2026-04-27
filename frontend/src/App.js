import "@/App.css";
import { BrowserRouter, Routes, Route, NavLink } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import Dashboard from "@/pages/Dashboard";
import Transactions from "@/pages/Transactions";
import Budgets from "@/pages/Budgets";
import Goals from "@/pages/Goals";
import Categories from "@/pages/Categories";
import { LayoutDashboard, ArrowLeftRight, PiggyBank, Target, Tags, Wallet } from "lucide-react";

const navItems = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true, testId: "nav-overview" },
  { to: "/transactions", label: "Transactions", icon: ArrowLeftRight, testId: "nav-transactions" },
  { to: "/budgets", label: "Budgets", icon: PiggyBank, testId: "nav-budgets" },
  { to: "/goals", label: "Goals", icon: Target, testId: "nav-goals" },
  { to: "/categories", label: "Categories", icon: Tags, testId: "nav-categories" },
];

function Shell({ children }) {
  return (
    <div className="App min-h-screen bg-[#FBFBF9] text-[#212421]">
      <header className="sticky top-0 z-30 bg-[#FBFBF9]/85 backdrop-blur border-b border-[#EAE8E3]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-md bg-[#1F4E3D] flex items-center justify-center">
              <Wallet className="w-4 h-4 text-white" strokeWidth={1.5} />
            </div>
            <span className="font-display text-lg font-medium tracking-tight">Kosh</span>
            <span className="label-overline ml-3 hidden sm:inline">Personal Ledger</span>
          </div>
          <nav className="flex items-center gap-1" data-testid="primary-nav">
            {navItems.map((it) => (
              <NavLink
                key={it.to}
                to={it.to}
                end={it.end}
                data-testid={it.testId}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-md text-sm transition-colors flex items-center gap-1.5 ${
                    isActive
                      ? "bg-[#1F4E3D] text-white"
                      : "text-[#696E69] hover:text-[#212421] hover:bg-[#F3F1ED]"
                  }`
                }
              >
                <it.icon className="w-3.5 h-3.5" strokeWidth={1.5} />
                <span className="hidden md:inline">{it.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 fade-up">{children}</main>
      <footer className="border-t border-[#EAE8E3] mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 text-xs text-[#696E69] flex justify-between">
          <span className="label-overline">Kosh — A grounded ledger</span>
          <span className="font-mono-num">v1.0</span>
        </div>
      </footer>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Shell>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/transactions" element={<Transactions />} />
          <Route path="/budgets" element={<Budgets />} />
          <Route path="/goals" element={<Goals />} />
          <Route path="/categories" element={<Categories />} />
        </Routes>
      </Shell>
      <Toaster richColors position="top-right" />
    </BrowserRouter>
  );
}

export default App;
