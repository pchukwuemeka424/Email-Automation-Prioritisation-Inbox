"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import {
  Bell,
  ChevronDown,
  LogOut,
  Menu,
  Search,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

function initials(name?: string | null, email?: string | null): string {
  const source = (name || email || "U").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export function TopBar({ onMenuClick }: { onMenuClick: () => void }) {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  return (
    <header className="flex h-[4.5rem] items-center gap-4 border-b border-border bg-white px-4 lg:px-8">
      <Button
        type="button"
        variant="ghost"
        size="icon"
        className="lg:hidden"
        onClick={onMenuClick}
        aria-label="Open navigation"
      >
        <Menu className="h-5 w-5" />
      </Button>

      <div className="hidden min-w-0 shrink-0 lg:block">
        <p className="text-base font-semibold text-navy">Command Center</p>
        <p className="text-xs text-muted-foreground">
          Priority mail, actions, and deadlines at a glance.
        </p>
      </div>

      <form
        className="mx-auto hidden w-full max-w-md md:block"
        onSubmit={(e) => {
          e.preventDefault();
          const q = query.trim();
          if (q) {
            window.location.href = `/dashboard/priority?search=${encodeURIComponent(q)}`;
          }
        }}
      >
        <label className="relative block">
          <span className="sr-only">Search mail</span>
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search mail, actions, senders…"
            className="h-10 w-full rounded-full border border-border bg-surface pl-10 pr-14 text-sm text-navy placeholder:text-slate-400 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
          />
          <kbd className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 rounded-md border border-border bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
            ⌘K
          </kbd>
        </label>
      </form>

      <div className="ml-auto flex items-center gap-2 sm:gap-3">
        <Link
          href="/dashboard/notifications"
          className="relative flex h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy"
          aria-label="Alerts"
        >
          <Bell className="h-5 w-5" />
          <span className="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-destructive ring-2 ring-white" />
        </Link>

        <div className="relative" ref={ref}>
          <button
            type="button"
            className={cn(
              "flex items-center gap-2 rounded-full py-1 pl-1 pr-2 transition-colors hover:bg-surface sm:pr-3"
            )}
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-haspopup="menu"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-navy text-xs font-semibold text-white">
              {initials(user?.full_name, user?.email)}
            </span>
            <span className="hidden text-left sm:block">
              <span className="block text-sm font-medium text-navy">
                {user?.full_name || "Account"}
              </span>
              <span className="block max-w-[10rem] truncate text-xs text-muted-foreground">
                {user?.email}
              </span>
            </span>
            <ChevronDown className="hidden h-4 w-4 text-slate-400 sm:block" />
          </button>
          {open ? (
            <div
              role="menu"
              className="absolute right-0 z-50 mt-2 w-56 overflow-hidden rounded-xl border border-border bg-white py-1 shadow-soft"
            >
              <div className="border-b border-border px-3 py-2">
                <p className="truncate text-sm font-medium text-navy">
                  {user?.full_name || "Account"}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {user?.email}
                </p>
              </div>
              <Link
                href="/dashboard/accounts"
                role="menuitem"
                className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-navy hover:bg-surface"
                onClick={() => setOpen(false)}
              >
                Connect email
              </Link>
              <button
                type="button"
                role="menuitem"
                className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-navy hover:bg-surface"
                onClick={() => {
                  setOpen(false);
                  logout();
                }}
              >
                <LogOut className="h-4 w-4 text-muted-foreground" />
                Sign out
              </button>
            </div>
          ) : null}
        </div>
      </div>
    </header>
  );
}
