"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Spinner } from "@/components/ui/spinner";
import { hasStoredSession } from "@/lib/auth-storage";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    router.replace(hasStoredSession() ? "/dashboard/priority" : "/login");
  }, [router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface">
      <Spinner className="h-8 w-8" />
    </div>
  );
}
