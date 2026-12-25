import React from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Navbar from './Navbar';
import Footer from './Footer';

export default function AppLayout() {
  const { pathname } = useLocation();
  const isHome = pathname === '/';

  return (
    <div className="min-h-screen flex flex-col bg-canvas font-sans text-ink">
      <Navbar />
      <main
        className={
          isHome
            ? 'flex-1 w-full'
            : 'flex-1 max-w-[1280px] w-full mx-auto px-5 sm:px-8 lg:px-10 py-10'
        }
      >
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
