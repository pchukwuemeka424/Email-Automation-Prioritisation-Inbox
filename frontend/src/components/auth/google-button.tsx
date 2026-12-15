"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";

function GoogleIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M12 10.2v3.6h5.1c-.2 1.2-.9 2.2-1.9 2.9l3.1 2.4c1.8-1.7 2.9-4.1 2.9-7 0-.7-.1-1.3-.2-1.9H12z"
      />
      <path
        fill="#34A853"
        d="M6.6 14.3l-.5.4-2.1 1.6C5.5 19.1 8.5 21 12 21c2.4 0 4.4-.8 5.9-2.1l-3.1-2.4c-.8.6-1.9.9-2.8.9-2.2 0-4-1.5-4.7-3.4z"
      />
      <path
        fill="#4A90E2"
        d="M4 7.7C3.4 8.9 3 10.4 3 12s.4 3.1 1 4.3c0 .1 2.6-2 2.6-2-.3-.8-.4-1.5-.4-2.3s.2-1.5.4-2.3L4 7.7z"
      />
      <path
        fill="#FBBC05"
        d="M12 4.8c1.3 0 2.5.5 3.4 1.3l2.6-2.6C16.4 2.1 14.4 1.2 12 1.2 8.5 1.2 5.5 3.1 4 7.7l2.6 2C8 7.8 9.8 4.8 12 4.8z"
      />
    </svg>
  );
}

export function GoogleSignInButton({
  label = "Continue with Google",
}: {
  label?: string;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onClick() {
    setError(null);
    setLoading(true);
    try {
      const status = await api.googleStatus();
      if (!status.configured) {
        setError(
          "Google login is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to the server .env, then restart."
        );
        setLoading(false);
        return;
      }
      const res = await api.startGoogleLogin();
      window.location.href = res.authorization_url;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start Google login");
      setLoading(false);
    }
  }

  return (
    <div className="space-y-2">
      <Button
        type="button"
        variant="outline"
        className="w-full gap-2 border-border bg-white text-navy hover:bg-slate-50"
        onClick={onClick}
        disabled={loading}
      >
        {loading ? (
          <Spinner className="h-4 w-4" />
        ) : (
          <GoogleIcon className="h-4 w-4" />
        )}
        {label}
      </Button>
      {error ? (
        <p className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {error}
        </p>
      ) : null}
      <p className="text-center text-[11px] text-muted-foreground">
        Signs you in and connects Gmail with read-only access. Never sends or
        modifies email.
      </p>
    </div>
  );
}
