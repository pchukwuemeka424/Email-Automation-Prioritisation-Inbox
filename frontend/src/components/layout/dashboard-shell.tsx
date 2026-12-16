"use client";

import { useCallback, useState } from "react";
import { AuthGuard } from "@/components/layout/auth-guard";
import { Sidebar } from "@/components/layout/sidebar";
import { TopBar } from "@/components/layout/top-bar";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const [navOpen, setNavOpen] = useState(false);
  const closeNav = useCallback(() => setNavOpen(false), []);

  return (
    <AuthGuard>
      <div className="flex min-h-screen bg-surface">
        <Sidebar open={navOpen} onClose={closeNav} />
        <div className="flex min-w-0 flex-1 flex-col">
          <TopBar onMenuClick={() => setNavOpen(true)} />
          <main className="mx-auto w-full max-w-[1280px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-7">
            <div className="animate-fade-up">{children}</div>
          </main>
        </div>
      </div>
    </AuthGuard>
  );
}
