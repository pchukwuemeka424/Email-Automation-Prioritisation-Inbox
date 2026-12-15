"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Spinner } from "@/components/ui/spinner";

/** Conversations removed from product nav — redirect to inbox. */
export default function ConversationsRedirect() {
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
