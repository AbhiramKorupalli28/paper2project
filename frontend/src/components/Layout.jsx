import React, { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Home,
  FileText,
  Layers,
  BookOpen,
  Sparkles,
  Map,
  ClipboardCheck,
  Compass,
  Menu,
  X,
} from 'lucide-react';
import { usePipeline } from '../context/PipelineContext';
import { CursorGlow, Preloader } from './MotionPrimitives';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/input', label: 'Idea Input', icon: FileText },
  { to: '/decomposition', label: 'Decompose', icon: Layers },
  { to: '/retrieval', label: 'Literature', icon: BookOpen },
  { to: '/novelty', label: 'Novelty', icon: Sparkles },
  { to: '/roadmap', label: 'Roadmap', icon: Map },
  { to: '/report', label: 'Report', icon: ClipboardCheck },
];

export default function Layout({ children }) {
  const { analysis } = usePipeline();
  const location = useLocation();
  const [hidden, setHidden] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  // Close mobile menu on navigation
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let lastY = window.scrollY;
    const onScroll = () => {
      const y = window.scrollY;
      if (y > 90 && y > lastY + 4) {
        setHidden(true);
      } else if (y < lastY - 4 || y < 60) {
        setHidden(false);
      }
      lastY = y;
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <div className="relative min-h-screen flex flex-col bg-[#f8f7f4] text-[#141413]">
      <Preloader />
      <CursorGlow />
      <div className="noise-overlay" aria-hidden="true" />
      <div className="fixed inset-0 tech-grid pointer-events-none opacity-70 no-print" aria-hidden="true" />

      <header
        className={`sticky top-0 z-40 no-print transition-transform duration-300 ease-out ${
          hidden && !mobileOpen ? '-translate-y-full' : 'translate-y-0'
        }`}
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 pt-3 pb-2">
          <div className="glass-panel rounded-2xl px-4">
            <div className="h-14 flex items-center justify-between gap-4">
              <NavLink to="/" className="flex items-center gap-2.5 shrink-0 group">
                <div className="w-8 h-8 rounded-lg bg-[#141413] flex items-center justify-center transition-transform group-hover:scale-105">
                  <Compass className="w-4 h-4 text-[#f8f7f4]" />
                </div>
                <div className="leading-none">
                  <span className="font-display font-bold text-base tracking-tight text-[#141413]">
                    Paper<span className="text-[#b44a2f]">2</span>Project
                  </span>
                  <span className="hidden xl:inline text-[10px] font-mono uppercase tracking-widest text-[#8a8880] ml-2.5">
                    Scholarly Workbench
                  </span>
                </div>
              </NavLink>

              {/* Desktop navigation */}
              <nav className="hidden md:flex items-center gap-0.5 py-1">
                {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
                  const isActive =
                    to === '/' ? location.pathname === '/' : location.pathname.startsWith(to);
                  return (
                    <NavLink
                      key={to}
                      to={to}
                      end={to === '/'}
                      className={`relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-colors ${
                        isActive ? 'text-[#141413]' : 'text-[#64625b] hover:text-[#141413]'
                      }`}
                    >
                      {isActive && (
                        <motion.span
                          layoutId="nav-pill"
                          transition={{ type: 'spring', stiffness: 400, damping: 34 }}
                          className="absolute inset-0 rounded-lg bg-[#efede8] border border-[#dcd9d0]"
                        />
                      )}
                      <Icon
                        className={`w-3.5 h-3.5 relative z-10 ${isActive ? 'text-[#b44a2f]' : ''}`}
                      />
                      <span className="relative z-10">{label}</span>
                    </NavLink>
                  );
                })}
              </nav>

              <div className="flex items-center gap-2 shrink-0">
                {analysis && (
                  <NavLink
                    to="/report"
                    className="hidden lg:flex items-center gap-2 text-[11px] font-mono bg-[#f8f7f4] hover:bg-[#efede8] px-3 py-1.5 rounded-full border border-[#dcd9d0] shrink-0 transition-colors"
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-[#1f4e3d]" />
                    <span className="text-[#373632] truncate max-w-[140px]">{analysis.title}</span>
                  </NavLink>
                )}

                {/* Mobile hamburger toggle */}
                <button
                  type="button"
                  onClick={() => setMobileOpen((prev) => !prev)}
                  aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
                  aria-expanded={mobileOpen}
                  className="md:hidden w-9 h-9 rounded-xl bg-[#f8f7f4] border border-[#dcd9d0] flex items-center justify-center text-[#141413] hover:bg-[#efede8] transition-colors"
                >
                  {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {/* Mobile 2-column drawer */}
            <AnimatePresence>
              {mobileOpen && (
                <motion.nav
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                  className="md:hidden overflow-hidden border-t border-[#e4e1d9]"
                >
                  <div className="grid grid-cols-2 gap-1.5 py-3">
                    {NAV_ITEMS.map(({ to, label, icon: Icon }) => {
                      const isActive =
                        to === '/' ? location.pathname === '/' : location.pathname.startsWith(to);
                      return (
                        <NavLink
                          key={to}
                          to={to}
                          end={to === '/'}
                          className={`flex items-center gap-2 px-3 py-2.5 rounded-xl text-xs font-medium transition-colors ${
                            isActive
                              ? 'bg-[#efede8] border border-[#dcd9d0] text-[#141413]'
                              : 'text-[#4f4d47] hover:bg-[#f8f7f4] hover:text-[#141413]'
                          }`}
                        >
                          <Icon
                            className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-[#b44a2f]' : 'text-[#64625b]'}`}
                          />
                          <span className="truncate">{label}</span>
                        </NavLink>
                      );
                    })}
                  </div>
                </motion.nav>
              )}
            </AnimatePresence>
          </div>
        </div>
      </header>

      <main className="relative z-10 flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {children}
      </main>

      <footer className="relative z-10 border-t border-[#e4e1d9] bg-[#f8f7f4]/90 py-5 text-center text-[11px] font-mono text-[#64625b] no-print">
        Paper2Project · Estimates relative novelty against retrieved scholarly literature (OpenAlex / Semantic Scholar / arXiv) &amp; supervised ML · Does not prove absolute scientific novelty.
      </footer>
    </div>
  );
}
