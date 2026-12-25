import React from 'react';
import { Link } from 'react-router-dom';

export default function Footer() {
  return (
    <footer className="border-t border-line/80 bg-canvas mt-16">
      <div className="max-w-[1280px] mx-auto px-5 sm:px-8 lg:px-10 py-10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
        <div className="space-y-1">
          <Link to="/" className="font-serif text-[22px] font-medium tracking-[-0.02em] text-ink">
            DataAtlas
          </Link>
          <p className="text-[13px] text-ink-secondary">
            Understand your data before putting it to work.
          </p>
        </div>
        <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-6 gap-y-2 text-[13px] text-ink-secondary">
          <Link to="/" className="hover:text-ink transition-colors">Overview</Link>
          <Link to="/datasets" className="hover:text-ink transition-colors">Datasets</Link>
          <Link to="/experiments" className="hover:text-ink transition-colors">Experiments</Link>
          <Link to="/reports" className="hover:text-ink transition-colors">Reports</Link>
        </nav>
      </div>
    </footer>
  );
}
