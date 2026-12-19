'use client';

import { usePathname } from 'next/navigation';
import Sidebar from '@/components/layout/Sidebar';
import BottomNav from '@/components/layout/BottomNav';

// Pages affichées sans barre latérale ni navigation (accessibles sans connexion).
const PUBLIC_SECTIONS = ['/auth', '/conditions', '/confidentialite'];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isPublic = pathname === '/' || PUBLIC_SECTIONS.some(section => pathname === section || pathname.startsWith(`${section}/`));

  return (
    <div className={isPublic ? undefined : 'app-shell'}>
      {!isPublic && <Sidebar />}
      <main className={isPublic ? undefined : 'main-content'}>{children}</main>
      {!isPublic && <BottomNav />}
    </div>
  );
}
