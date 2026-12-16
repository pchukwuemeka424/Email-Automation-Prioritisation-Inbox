"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  ChevronDown,
  LogOut,
  Mail,
  Menu,
  Search,
  Settings,
  Layers,
  X,
} from "lucide-react";
import { useAuth } from "@/contexts/auth-context";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Home" },
  { href: "/dashboard/priority", label: "Inbox" },
  { href: "/dashboard/critical", label: "Critical" },
  { href: "/dashboard/actions", label: "Actions" },
  { href: "/dashboard/obligations", label: "Obligations" },
  { href: "/dashboard/deadlines", label: "Deadlines" },
  { href: "/dashboard/conversations", label: "Conversations" },
  { href: "/dashboard/analytics", label: "Analytics" },
  { href: "/dashboard/accounts", label: "Accounts" },
  { href: "/dashboard/notifications", label: "Alerts" },
  { href: "/dashboard/settings", label: "Settings" },
] as const;

const DESKTOP_NAV_ITEMS = [
  ["/dashboard", "Home"],
  ["/dashboard/priority", "Inbox"],
  ["/dashboard/actions", "Actions"],
  ["/dashboard/obligations", "Obligations"],
  ["/dashboard/deadlines", "Deadlines"],
  ["/dashboard/settings", "Settings"],
] as const;

function initials(name?: string | null, email?: string | null): string {
  const source = (name || email || "U").trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

function isActivePath(pathname: string, href: string) {
  return (
    pathname === href ||
    (href !== "/dashboard" && href !== "/dashboard/priority" && pathname.startsWith(href))
  );
}

export function CommandHeader() {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [mobileQuery, setMobileQuery] = useState("");
  const ref = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const firstMenuLinkRef = useRef<HTMLAnchorElement>(null);
  const wasMenuOpen = useRef(false);
  const restoreMenuFocus = useRef(true);
  const mobileNavId = useId();

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  useEffect(() => {
    restoreMenuFocus.current = false;
    setMenuOpen(false);
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1024px)");
    function onChange() {
      if (mq.matches) setMenuOpen(false);
    }
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (!menuOpen) {
      if (wasMenuOpen.current && restoreMenuFocus.current) {
        menuButtonRef.current?.focus();
      }
      wasMenuOpen.current = false;
      restoreMenuFocus.current = true;
      return;
    }
    wasMenuOpen.current = true;
    firstMenuLinkRef.current?.focus();
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        setMenuOpen(false);
      }
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  function closeMenu() {
    restoreMenuFocus.current = true;
    setMenuOpen(false);
  }

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  function submitSearch(raw: string) {
    const q = raw.trim();
    closeMenu();
    router.push(
      q ? `/dashboard/search?q=${encodeURIComponent(q)}` : "/dashboard/search"
    );
  }

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-white">
      <div className="mx-auto flex h-[4.5rem] max-w-[1400px] items-center gap-3 px-4 lg:gap-4 lg:px-8">
        <button
          ref={menuButtonRef}
          type="button"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand lg:hidden"
          onClick={() => {
            setOpen(false);
            setMenuOpen((v) => !v);
          }}
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          aria-expanded={menuOpen}
          aria-controls={mobileNavId}
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>

        <Link
          href="/dashboard"
          className="flex min-w-0 shrink items-center gap-3"
          onClick={closeMenu}
        >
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

        <nav className="ml-2 hidden items-center gap-1 lg:flex" aria-label="Primary">
          {DESKTOP_NAV_ITEMS.map(([href, label]) => {
            const active = isActivePath(pathname, href);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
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
            submitSearch(query);
          }}
        >
          <label className="relative block">
            <span className="sr-only">Search</span>
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              ref={searchRef}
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

        <div className="ml-auto flex items-center gap-1 sm:gap-2 lg:gap-3">
          <Link
            href="/dashboard/notifications"
            className="relative flex h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy"
            aria-label="Alerts"
            onClick={closeMenu}
          >
            <Bell className="h-5 w-5" />
            <span className="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-destructive ring-2 ring-white" />
          </Link>
          <Link
            href="/dashboard/accounts"
            className="hidden h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy sm:flex"
            aria-label="Accounts"
            onClick={closeMenu}
          >
            <Layers className="h-5 w-5" />
          </Link>
          <Link
            href="/dashboard/settings"
            className="hidden h-10 w-10 items-center justify-center rounded-full text-slate-500 hover:bg-surface hover:text-navy sm:flex lg:hidden"
            aria-label="Settings"
            onClick={closeMenu}
          >
            <Settings className="h-5 w-5" />
          </Link>

          <div className="relative" ref={ref}>
            <button
              type="button"
              className="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-surface sm:pr-3"
              onClick={() => {
                setMenuOpen(false);
                setOpen((v) => !v);
              }}
              aria-expanded={open}
              aria-haspopup="menu"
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

      {menuOpen ? (
        <div className="lg:hidden">
          <button
            type="button"
            className="fixed inset-0 top-[4.5rem] z-30 bg-navy/40"
            onClick={closeMenu}
            aria-label="Close navigation overlay"
            tabIndex={-1}
          />
          <nav
            id={mobileNavId}
            role="dialog"
            aria-modal="true"
            aria-label="Dashboard navigation"
            className="absolute inset-x-0 top-full z-40 max-h-[calc(100dvh-4.5rem)] overflow-y-auto border-b border-border bg-white px-4 py-4 shadow-soft"
          >
            <form
              className="mb-3 md:hidden"
              onSubmit={(e) => {
                e.preventDefault();
                submitSearch(mobileQuery);
              }}
            >
              <label className="relative block">
                <span className="sr-only">Search</span>
                <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  value={mobileQuery}
                  onChange={(e) => setMobileQuery(e.target.value)}
                  placeholder="Search mail, actions, senders…"
                  className="h-11 w-full rounded-full border border-border bg-surface pl-10 pr-4 text-sm text-navy placeholder:text-slate-400 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
                />
              </label>
            </form>
            <div className="flex flex-col gap-1">
              {NAV_ITEMS.map((item, index) => {
                const active = isActivePath(pathname, item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    ref={index === 0 ? firstMenuLinkRef : undefined}
                    onClick={closeMenu}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "rounded-xl px-3.5 py-3 text-sm font-medium transition-colors",
                      active
                        ? "bg-brand text-white shadow-panel"
                        : "text-navy hover:bg-surface"
                    )}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
