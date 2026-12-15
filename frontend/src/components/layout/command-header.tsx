"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  ChevronDown,
  LogOut,
  Mail,
  Search,
  Settings,
  Layers,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { cn } from "@/lib/utils";

function initials(name?: string | null, email?: string | null): string {
  const source = (name || email || "U").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export function CommandHeader() {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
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
    <header className="sticky top-0 z-30 border-b border-border bg-white">
      <div className="mx-auto flex h-[4.5rem] max-w-[1400px] items-center gap-4 px-4 lg:px-8">
        <Link href="/dashboard/priority" className="flex shrink-0 items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand text-white shadow-panel">
            <Mail className="h-5 w-5" aria-hidden />
          </span>
          <span className="hidden min-w-0 sm:block">
            <span className="block text-sm font-bold tracking-tight text-navy">
              Inbox Sentinel
            </span>
            <span className="block text-[11px] text-muted-foreground">
              Email Automation & Prioritisation
            </span>
          </span>
        </Link>

        <nav className="ml-2 hidden items-center gap-1 lg:flex">
          {(
            [
              ["/dashboard/priority", "Inbox"],
              ["/dashboard/actions", "Actions"],
              ["/dashboard/accounts", "Accounts"],
              ["/dashboard/settings", "Settings"],
            ] as const
          ).map(([href, label]) => {
            const active =
              pathname === href ||
              (href !== "/dashboard/priority" && pathname.startsWith(href));
            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors",
                  active
                    ? "bg-brand text-white shadow-panel"
                    : "text-muted-foreground hover:bg-surface hover:text-navy"
                )}
              >
                {label}
              </Link>
            );
          })}
        </nav>

        <form
          className="mx-auto hidden w-full max-w-lg flex-1 md:block"
          onSubmit={(e) => {
            e.preventDefault();
            const q = query.trim();
            router.push(
              q
                ? `/dashboard/priority?search=${encodeURIComponent(q)}`
                : "/dashboard/priority"
            );
          }}
        >
          <label className="relative block">
            <span className="sr-only">Search</span>
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search mail, actions, senders…"
              className="h-11 w-full rounded-full border border-border bg-surface pl-10 pr-14 text-sm text-navy placeholder:text-slate-400 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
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
          <Link
            href="/dashboard/accounts"
            className="hidden h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy sm:flex"
            aria-label="Accounts"
          >
            <Layers className="h-5 w-5" />
          </Link>
          <Link
            href="/dashboard/settings"
            className="hidden h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy sm:flex lg:hidden"
            aria-label="Settings"
          >
            <Settings className="h-5 w-5" />
          </Link>

          <div className="relative" ref={ref}>
            <button
              type="button"
              className="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-surface sm:pr-3"
              onClick={() => setOpen((v) => !v)}
              aria-expanded={open}
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
                {initials(user?.full_name, user?.email)}
              </span>
              <span className="hidden text-sm font-medium text-navy sm:block">
                {user?.full_name || "Account"}
              </span>
              <ChevronDown className="hidden h-4 w-4 text-slate-400 sm:block" />
            </button>
            {open ? (
              <div
                role="menu"
                className="absolute right-0 z-50 mt-2 w-48 overflow-hidden rounded-xl border border-border bg-white py-1 shadow-soft"
              >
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
      </div>
    </header>
  );
}
