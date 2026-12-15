"use client";

import { AuthGuard } from "@/components/layout/auth-guard";
import { CommandHeader } from "@/components/layout/command-header";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  return (
    <AuthGuard>
      <div className="min-h-screen bg-surface">
        <CommandHeader />
        <main className="mx-auto max-w-[1400px] px-4 py-6 lg:px-8 lg:py-8">
          <div className="animate-fade-up">{children}</div>
        </main>
      </div>
    </AuthGuard>
  );
}
