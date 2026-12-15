"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Spinner } from "@/components/ui/spinner";

/** Overview removed — Priority Inbox is the home. */
export default function DashboardHomeRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard/priority");
  }, [router]);
  return (
    <div className="flex justify-center py-16">
      <Spinner className="h-8 w-8" />
    </div>
  );
}
