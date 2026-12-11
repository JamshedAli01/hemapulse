import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { Activity, Menu, X } from 'lucide-react';
import { cn } from '../lib/utils';
import { useAuth } from '../contexts/AuthContext';
import ThemeToggle from '../components/shared/ThemeToggle';

const publicNavigation = [
  { label: 'Home', to: '/' },
  { label: 'How It Works', to: '/#how-it-works' },
  { label: 'Find Donors', to: '/donors' },
  { label: 'Emergency Requests', to: '/requests' },
  { label: 'About', to: '/#about' },
];

export default function PublicLayout() {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const { isAuthenticated } = useAuth();
  const isHome = location.pathname === '/';

  const navClass = ({ isActive }: { isActive: boolean }) =>
    cn(
      'text-sm font-medium transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
      isActive ? 'text-primary' : 'text-muted-foreground',
    );

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="sticky top-0 z-40 border-b border-border bg-surface">
        <div className="mx-auto flex h-[4.5rem] max-w-7xl items-center justify-between gap-5 px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex shrink-0 items-center gap-2 text-foreground" aria-label="HemaPulse home">
            <Activity className="h-6 w-6 text-primary" aria-hidden="true" />
            <span className="text-xl font-bold tracking-tight">HemaPulse</span>
          </Link>

          <nav className="hidden items-center gap-5 xl:flex" aria-label="Main navigation">
            {publicNavigation.map((item) => item.to.startsWith('/#') ? (
              <Link key={item.label} to={item.to} className={navClass({ isActive: false })}>{item.label}</Link>
            ) : (
              <NavLink key={item.label} to={item.to} end={item.to === '/'} className={navClass}>{item.label}</NavLink>
            ))}
          </nav>

          <div className="hidden shrink-0 items-center gap-2 xl:flex">
            <ThemeToggle />
            {isAuthenticated ? (
              <Link to="/dashboard" className="rounded-md px-4 py-2 text-sm font-semibold text-foreground hover:bg-muted">
                Dashboard
              </Link>
            ) : (
              <>
                <Link to="/login" className="rounded-md px-4 py-2 text-sm font-semibold text-foreground hover:bg-muted">
                  Login
                </Link>
                <Link to="/register" className="rounded-md bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2">
                  Register
                </Link>
              </>
            )}
          </div>

          <div className="flex items-center gap-2 xl:hidden">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => setMenuOpen((open) => !open)}
              className="inline-flex h-10 w-10 items-center justify-center rounded-md text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={menuOpen}
              aria-controls="mobile-public-navigation"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {menuOpen && (
          <nav id="mobile-public-navigation" className="border-t border-border bg-surface px-4 py-3 xl:hidden" aria-label="Mobile navigation">
            <div className="mx-auto flex max-w-7xl flex-col gap-1">
              {publicNavigation.map((item) => item.to.startsWith('/#') ? (
                <Link
                  key={item.label}
                  to={item.to}
                  onClick={() => setMenuOpen(false)}
                  className="rounded-md px-3 py-3 text-sm font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {item.label}
                </Link>
              ) : (
                <NavLink
                  key={item.label}
                  to={item.to}
                  end={item.to === '/'}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) => cn(
                    'rounded-md px-3 py-3 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                    isActive ? 'bg-accent text-accent-foreground' : 'text-foreground hover:bg-muted',
                  )}
                >
                  {item.label}
                </NavLink>
              ))}
              <div className="mt-2 grid grid-cols-2 gap-2 border-t border-border pt-3">
                {isAuthenticated ? (
                  <Link to="/dashboard" onClick={() => setMenuOpen(false)} className="col-span-2 rounded-md bg-primary px-3 py-3 text-center text-sm font-semibold text-primary-foreground">
                    Dashboard
                  </Link>
                ) : (
                  <>
                    <Link to="/login" onClick={() => setMenuOpen(false)} className="rounded-md border border-border px-3 py-3 text-center text-sm font-semibold text-foreground">
                      Login
                    </Link>
                    <Link to="/register" onClick={() => setMenuOpen(false)} className="rounded-md bg-primary px-3 py-3 text-center text-sm font-semibold text-primary-foreground">
                      Register
                    </Link>
                  </>
                )}
              </div>
            </div>
          </nav>
        )}
      </header>

      <main className={isHome ? 'w-full flex-1' : 'mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8'}>
        <Outlet />
      </main>

      <footer className="border-t border-border bg-surface">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-9 sm:px-6 md:grid-cols-[1fr_auto] lg:px-8">
          <div>
            <Link to="/" className="inline-flex items-center gap-2 font-bold text-foreground">
              <Activity className="h-5 w-5 text-primary" aria-hidden="true" />
              HemaPulse
            </Link>
            <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground">
              A coordination platform that helps people create blood requests and connect with compatible donors.
            </p>
            <p className="mt-3 max-w-2xl text-xs leading-5 text-muted-foreground">
              HemaPulse is not a medical service. Confirm blood compatibility and donation eligibility with qualified healthcare professionals.
            </p>
          </div>
          <div className="flex flex-wrap items-start gap-x-5 gap-y-3 text-sm">
            <Link to="/" className="text-muted-foreground hover:text-primary">Home</Link>
            <Link to="/#how-it-works" className="text-muted-foreground hover:text-primary">How It Works</Link>
            <Link to="/donors" className="text-muted-foreground hover:text-primary">Find Donors</Link>
            <Link to="/requests" className="text-muted-foreground hover:text-primary">Emergency Requests</Link>
            {!isAuthenticated && <Link to="/login" className="text-muted-foreground hover:text-primary">Login</Link>}
          </div>
        </div>
        <div className="border-t border-border px-4 py-4 text-center text-xs text-muted-foreground">
          © {new Date().getFullYear()} HemaPulse
        </div>
      </footer>
    </div>
  );
}
