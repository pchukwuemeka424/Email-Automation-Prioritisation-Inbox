"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  ChevronDown,
  Layers,
  LogOut,
  Menu,
  Search,
  Settings,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

function initials(name?: string | null, email?: string | null): string {
  const source = (name || email || "U").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

const TITLES: Record<string, string> = {
  "/dashboard": "Home",
  "/dashboard/priority": "Inbox",
  "/dashboard/critical": "Critical",
  "/dashboard/actions": "Actions",
  "/dashboard/obligations": "Obligations",
  "/dashboard/deadlines": "Deadlines",
  "/dashboard/conversations": "Conversations",
  "/dashboard/analytics": "Analytics",
  "/dashboard/accounts": "Accounts",
  "/dashboard/notifications": "Alerts",
  "/dashboard/settings": "Settings",
  "/dashboard/search": "Search",
};

function pageTitle(pathname: string) {
  if (TITLES[pathname]) return TITLES[pathname];
  if (pathname.startsWith("/dashboard/emails/")) return "Message";
  return "Dashboard";
}

export function TopBar({ onMenuClick }: { onMenuClick: () => void }) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [alertCount, setAlertCount] = useState(0);
  const ref = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    }
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  useEffect(() => {
    void api
      .notifications({ page: 1, page_size: 1 })
      .then((res) => setAlertCount(res.total || 0))
      .catch(() => setAlertCount(0));
  }, [pathname]);

  function submitSearch() {
    const q = query.trim();
    router.push(q ? `/dashboard/search?q=${encodeURIComponent(q)}` : "/dashboard/search");
  }

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border bg-white/95 px-3 backdrop-blur sm:px-5 lg:px-6">
      <Button
        type="button"
        variant="ghost"
        size="icon"
        className="h-9 w-9 lg:hidden"
        onClick={onMenuClick}
        aria-label="Open navigation"
      >
        <Menu className="h-5 w-5" />
      </Button>

      <div className="min-w-0 shrink-0">
        <p className="truncate text-sm font-semibold text-navy">
          {pageTitle(pathname)}
        </p>
        <p className="hidden text-[11px] text-muted-foreground sm:block">
          {user?.workspace_role === "assistant"
            ? "Assistant workspace"
            : "Executive command center"}
        </p>
      </div>

      <form
        className="mx-auto hidden w-full max-w-md md:block"
        onSubmit={(e) => {
          e.preventDefault();
          submitSearch();
        }}
      >
        <label className="relative block">
          <span className="sr-only">Search mail, actions, and senders</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            ref={searchRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search mail, actions, senders…"
            className="h-9 w-full rounded-lg border border-border bg-surface pl-9 pr-12 text-sm text-navy placeholder:text-slate-400 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                submitSearch();
              }
            }}
          />
          <kbd className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 rounded border border-border bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
            ⌘K
          </kbd>
          <button type="submit" className="sr-only">
            Search
          </button>
        </label>
      </form>

      <div className="ml-auto flex items-center gap-1 sm:gap-1.5">
        <Link
          href="/dashboard/search"
          className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-surface hover:text-navy md:hidden"
          aria-label="Search"
        >
          <Search className="h-4 w-4" />
        </Link>
        <Link
          href="/dashboard/notifications"
          className="relative flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-surface hover:text-navy"
          aria-label={alertCount ? `Alerts, ${alertCount} items` : "Alerts"}
        >
          <Bell className="h-4 w-4" />
          {alertCount > 0 ? (
            <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-destructive" />
          ) : null}
        </Link>
        <Link
          href="/dashboard/accounts"
          className="hidden h-9 w-9 items-center justify-center rounded-lg text-slate-500 hover:bg-surface hover:text-navy sm:flex"
          aria-label="Accounts"
        >
          <Layers className="h-4 w-4" />
        </Link>

        <div className="relative" ref={ref}>
          <button
            type="button"
            className={cn(
              "flex items-center gap-2 rounded-lg py-1 pl-1 pr-1.5 transition-colors hover:bg-surface sm:pr-2"
            )}
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-haspopup="menu"
            aria-label="Account menu"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy text-[11px] font-semibold text-white">
              {initials(user?.full_name, user?.email)}
            </span>
            <span className="hidden text-left md:block">
              <span className="block max-w-[9.5rem] truncate text-sm font-medium text-navy">
                {user?.full_name || "Account"}
              </span>
              <span className="block max-w-[9.5rem] truncate text-[11px] text-muted-foreground">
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
                <p className="mt-1 text-[11px] capitalize text-muted-foreground">
                  {user?.workspace_role || "personal"}
                </p>
              </div>
              <Link
                href="/dashboard/accounts"
                role="menuitem"
                className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-navy hover:bg-surface"
                onClick={() => setOpen(false)}
              >
                <Layers className="h-4 w-4 text-muted-foreground" />
                Accounts
              </Link>
              <Link
                href="/dashboard/settings"
                role="menuitem"
                className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-navy hover:bg-surface"
                onClick={() => setOpen(false)}
              >
                <Settings className="h-4 w-4 text-muted-foreground" />
                Settings
              </Link>
              <button
                type="button"
                role="menuitem"
                className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-sm text-navy hover:bg-surface"
                onClick={() => {
                  setOpen(false);
                  void logout();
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
