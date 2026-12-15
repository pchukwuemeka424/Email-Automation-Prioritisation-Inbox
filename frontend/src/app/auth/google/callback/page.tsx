"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { setTokens } from "@/lib/auth-storage";
import { Spinner } from "@/components/ui/spinner";
import { useAuth } from "@/contexts/auth-context";

function GoogleCallbackInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { refreshUser } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const code = searchParams.get("code");
    const oauthError = searchParams.get("error");
    if (oauthError) {
      setError(oauthError);
      return;
    }
    if (!code) {
      setError("Missing login code from Google");
      return;
    }

    void (async () => {
      try {
        const tokens = await api.exchangeGoogleCode(code);
        setTokens(tokens.access_token, tokens.refresh_token);
        await refreshUser();
        router.replace("/dashboard/accounts?connected=gmail");
      } catch (e) {
        setError(e instanceof Error ? e.message : "Google sign-in failed");
      }
    })();
  }, [searchParams, router, refreshUser]);

  if (error) {
    return (
      <div className="mx-auto max-w-md space-y-4 rounded-lg border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm text-red-800">{error}</p>
        <a href="/login" className="text-sm font-medium text-brand hover:underline">
          Back to sign in
        </a>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center gap-3 py-16">
      <Spinner className="h-8 w-8" />
      <p className="text-sm text-muted-foreground">
        Completing Google sign-in and connecting Gmail…
      </p>
    </div>
  );
}

export default function GoogleCallbackPage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-white px-4">
      <Suspense
        fallback={
          <div className="flex justify-center py-16">
            <Spinner className="h-8 w-8" />
          </div>
        }
      >
        <GoogleCallbackInner />
      </Suspense>
    </main>
  );
}
