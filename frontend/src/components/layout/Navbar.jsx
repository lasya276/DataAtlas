import React, { useState, useEffect, useRef } from 'react';
import { NavLink, Link, useLocation } from 'react-router-dom';
import { AlertCircle, ChevronDown, Menu, X } from 'lucide-react';
import { useDataset } from '../../context/DatasetContext';

export default function Navbar() {
  const {
    activeDataset,
    isCleanedActive,
    clearActiveDataset,
    datasetNotice,
    dismissNotice,
  } = useDataset();
  const { pathname } = useLocation();

  const [datasetOpen, setDatasetOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const popoverRef = useRef(null);
  const triggerRef = useRef(null);

  const navItems = [
    { name: 'Overview', to: '/' },
    { name: 'Datasets', to: '/datasets' },
    { name: 'Experiments', to: '/experiments' },
    { name: 'Reports', to: '/reports' },
  ];

  // Close menus on route change
  useEffect(() => {
    setDatasetOpen(false);
    setMobileMenuOpen(false);
  }, [pathname]);

  // Close dataset disclosure when clicking outside or pressing Escape
  useEffect(() => {
    if (!datasetOpen) return undefined;

    function handleClickOutside(event) {
      if (
        popoverRef.current &&
        !popoverRef.current.contains(event.target) &&
        triggerRef.current &&
        !triggerRef.current.contains(event.target)
      ) {
        setDatasetOpen(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setDatasetOpen(false);
        triggerRef.current?.focus();
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [datasetOpen]);

  const handleClearDataset = () => {
    setDatasetOpen(false);
    clearActiveDataset();
  };

  return (
    <header className="sticky top-0 z-40 bg-canvas/92 backdrop-blur-md border-b border-line/70">
      {/* Notice banner for expired / unavailable dataset */}
      {datasetNotice && (
        <div
          role="alert"
          className="bg-[#FAF2E4] border-b border-[#E5D3B3] px-5 sm:px-8 lg:px-10 py-2.5 text-xs text-[#6B4A1E] flex items-center justify-between gap-4"
        >
          <div className="max-w-[1280px] mx-auto w-full flex items-center justify-between gap-4">
            <div className="flex items-center gap-2 min-w-0">
              <AlertCircle className="w-4 h-4 text-[#9A6B2F] shrink-0" aria-hidden="true" />
              <span className="leading-snug">
                <strong className="font-semibold">{datasetNotice.title}:</strong>{' '}
                {datasetNotice.message}
              </span>
            </div>
            <button
              type="button"
              onClick={dismissNotice}
              className="p-1.5 hover:bg-[#EFE2CB] rounded-full text-[#6B4A1E] transition-colors shrink-0"
              aria-label="Dismiss notice"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      <div className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 h-[76px] flex items-center justify-between gap-6">
        {/* Clean Editorial Wordmark */}
        <Link
          to="/"
          className="inline-flex items-center shrink-0 group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 rounded-sm"
          aria-label="DataAtlas home"
        >
          <span className="font-serif text-[34px] sm:text-[42px] lg:text-[52px] leading-none font-medium tracking-[-0.025em] text-ink group-hover:text-accent transition-colors duration-200 -translate-y-[1px]">
            DataAtlas
          </span>
        </Link>

        {/* Primary Desktop Navigation */}
        <nav aria-label="Main navigation" className="hidden md:flex items-center gap-8">
          {navItems.map((item) => (
            <NavLink
              key={item.name}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `relative py-1.5 text-[14px] font-sans tracking-[0.005em] transition-colors duration-150 ${
                  isActive
                    ? 'text-ink font-medium after:absolute after:left-0 after:right-0 after:-bottom-0.5 after:h-[1.5px] after:bg-accent after:rounded-full'
                    : 'text-ink-secondary hover:text-ink font-normal'
                }`
              }
            >
              {item.name}
            </NavLink>
          ))}
        </nav>

        {/* Right Utility Area */}
        <div className="flex items-center gap-2.5 shrink-0">
          {activeDataset ? (
            <div className="relative">
              <button
                ref={triggerRef}
                type="button"
                aria-expanded={datasetOpen}
                aria-controls="active-dataset-disclosure"
                onClick={() => setDatasetOpen((prev) => !prev)}
                className={`inline-flex items-center gap-2 h-9 pl-3 pr-2.5 rounded-full border text-[13px] font-sans transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 ${
                  datasetOpen
                    ? 'bg-surface border-accent/50 text-ink shadow-sm'
                    : 'bg-surface/80 border-line text-ink hover:bg-surface hover:border-line-strong'
                }`}
              >
                <span className="w-1.5 h-1.5 rounded-full bg-accent shrink-0" aria-hidden="true" />
                <span className="max-w-[120px] sm:max-w-[160px] truncate font-medium">
                  {activeDataset.filename}
                </span>
                <ChevronDown
                  className={`w-3.5 h-3.5 text-ink-muted shrink-0 transition-transform duration-150 ${
                    datasetOpen ? 'rotate-180' : ''
                  }`}
                  aria-hidden="true"
                />
              </button>

              {datasetOpen && (
                <div
                  id="active-dataset-disclosure"
                  ref={popoverRef}
                  role="dialog"
                  aria-label="Active dataset details"
                  className="absolute right-0 mt-2.5 w-[min(22rem,calc(100vw-2.5rem))] bg-surface border border-line rounded-2xl shadow-popover p-5 z-50"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-[11px] font-sans text-ink-muted">
                        Active dataset
                      </p>
                      <p
                        className="mt-0.5 text-[14px] font-medium text-ink break-words leading-snug"
                        title={activeDataset.filename}
                      >
                        {activeDataset.filename}
                      </p>
                    </div>
                    <span className="shrink-0 inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-accent-tint text-accent-hover border border-accent/20">
                      {isCleanedActive ? 'Cleaned' : 'Original'}
                    </span>
                  </div>

                  {(activeDataset.row_count !== null || activeDataset.column_count !== null) && (
                    <dl className="mt-4 pt-3.5 border-t border-line-light grid grid-cols-2 gap-3 text-xs">
                      {activeDataset.row_count !== null && activeDataset.row_count !== undefined && (
                        <div>
                          <dt className="text-ink-muted">Rows</dt>
                          <dd className="mt-0.5 font-medium text-ink text-[13px] tabular-nums">
                            {activeDataset.row_count.toLocaleString()}
                          </dd>
                        </div>
                      )}
                      {activeDataset.column_count !== null && activeDataset.column_count !== undefined && (
                        <div>
                          <dt className="text-ink-muted">Columns</dt>
                          <dd className="mt-0.5 font-medium text-ink text-[13px] tabular-nums">
                            {activeDataset.column_count.toLocaleString()}
                          </dd>
                        </div>
                      )}
                    </dl>
                  )}

                  <details className="mt-3 pt-3 border-t border-line-light text-xs group">
                    <summary className="cursor-pointer text-ink-muted hover:text-ink transition-colors list-none flex items-center justify-between">
                      <span>Dataset details</span>
                      <ChevronDown className="w-3.5 h-3.5 group-open:rotate-180 transition-transform" aria-hidden="true" />
                    </summary>
                    <p className="mt-2 font-mono text-[11px] text-ink-secondary break-all select-all bg-surface-soft border border-line-light rounded-lg px-2.5 py-2">
                      {activeDataset.dataset_id}
                    </p>
                  </details>

                  <div className="mt-4 pt-3.5 border-t border-line-light flex items-center justify-between gap-2">
                    <Link
                      to="/datasets"
                      onClick={() => setDatasetOpen(false)}
                      className="text-xs font-medium text-accent hover:text-accent-hover transition-colors"
                    >
                      Open workspace
                    </Link>
                    <button
                      type="button"
                      onClick={handleClearDataset}
                      className="text-xs font-medium text-ink-secondary hover:text-[#9A3F34] transition-colors px-2 py-1 rounded-full hover:bg-red-50/70"
                    >
                      Remove dataset
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <Link
              to="/datasets"
              className="hidden sm:inline-flex items-center justify-center h-9 px-4 rounded-full bg-ink text-canvas text-[13px] font-medium hover:bg-ink/88 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
            >
              Upload CSV
            </Link>
          )}

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-navigation"
            aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
            className="md:hidden inline-flex items-center justify-center w-9 h-9 rounded-full border border-line bg-surface/70 text-ink hover:bg-surface hover:border-line-strong transition-colors"
          >
            {mobileMenuOpen ? (
              <X className="w-4 h-4" aria-hidden="true" />
            ) : (
              <Menu className="w-4 h-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <nav
          id="mobile-navigation"
          aria-label="Mobile navigation"
          className="md:hidden border-t border-line/80 bg-canvas px-5 py-4 space-y-1"
        >
          {navItems.map((item) => (
            <NavLink
              key={item.name}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `block px-3.5 py-2.5 rounded-xl text-[15px] transition-colors ${
                  isActive
                    ? 'bg-accent-tint/70 text-ink font-medium'
                    : 'text-ink-secondary hover:bg-surface-muted/70 hover:text-ink'
                }`
              }
            >
              {item.name}
            </NavLink>
          ))}
          {!activeDataset && (
            <div className="pt-2">
              <Link
                to="/datasets"
                className="flex items-center justify-center w-full py-2.5 rounded-full bg-ink text-canvas text-sm font-medium hover:bg-ink/90 transition-colors"
              >
                Upload CSV
              </Link>
            </div>
          )}
        </nav>
      )}
    </header>
  );
}
