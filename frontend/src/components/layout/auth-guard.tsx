"use client";

import { useEffect, useRef } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Spinner } from "@/components/ui/spinner";
import { useAuth } from "@/contexts/auth-context";
import { hasStoredSession } from "@/lib/auth-storage";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, loading, refreshUser } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const hydrating = useRef(false);

  useEffect(() => {
    if (loading) return;
    if (user) return;

    if (!hasStoredSession()) {
      const next = encodeURIComponent(pathname || "/dashboard/priority");
      router.replace(`/login?next=${next}`);
      return;
    }

    if (hydrating.current) return;
    hydrating.current = true;
    void refreshUser().finally(() => {
      hydrating.current = false;
      if (!hasStoredSession()) {
        router.replace(`/login?next=${encodeURIComponent(pathname || "/dashboard/priority")}`);
      }
    });
  }, [loading, user, router, pathname, refreshUser]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }

  return <>{children}</>;
}
