"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
  Bell,
  CalendarDays,
  Home,
  Inbox,
  Layers,
  ListChecks,
  MessageSquare,
  Search,
  Settings,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

const groups = [
  {
    label: "Command",
    items: [
      { href: "/dashboard", label: "Home", icon: Home, badgeKey: null },
      { href: "/dashboard/priority", label: "Inbox", icon: Inbox, badgeKey: "inbox" as const },
      { href: "/dashboard/critical", label: "Critical", icon: AlertTriangle, badgeKey: null },
      { href: "/dashboard/search", label: "Search", icon: Search, badgeKey: null },
    ],
  },
  {
    label: "Work",
    items: [
      { href: "/dashboard/actions", label: "Actions", icon: ListChecks, badgeKey: "actions" as const },
      { href: "/dashboard/obligations", label: "Obligations", icon: CalendarDays, badgeKey: "deadlines" as const },
      { href: "/dashboard/deadlines", label: "Deadlines", icon: CalendarDays, badgeKey: "deadlines" as const },
      { href: "/dashboard/conversations", label: "Conversations", icon: MessageSquare, badgeKey: null },
      { href: "/dashboard/analytics", label: "Analytics", icon: BarChart3, badgeKey: null },
    ],
  },
  {
    label: "Workspace",
    items: [
      { href: "/dashboard/accounts", label: "Accounts", icon: Layers, badgeKey: null },
      { href: "/dashboard/notifications", label: "Alerts", icon: Bell, badgeKey: null },
      { href: "/dashboard/settings", label: "Settings", icon: Settings, badgeKey: null },
    ],
  },
] as const;

function isActivePath(pathname: string, href: string) {
  if (href === "/dashboard") return pathname === "/dashboard";
  if (href === "/dashboard/priority") {
    return pathname === "/dashboard/priority" || pathname.startsWith("/dashboard/emails");
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const [badges, setBadges] = useState({ inbox: 0, actions: 0, deadlines: 0 });
  const firstLinkRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    void (async () => {
      try {
        const stats = await api.overview();
        const important = await api.emails({ page: 1, page_size: 1 });
        setBadges({
          inbox: important.total || 0,
          actions: stats.pending_actions || 0,
          deadlines: stats.upcoming_deadlines || 0,
        });
      } catch {
        /* ignore badge failures */
      }
    })();
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    firstLinkRef.current?.focus();
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  function NavLink({
    href,
    label,
    icon: Icon,
    badge,
    first,
  }: {
    href: string;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: number;
    first?: boolean;
  }) {
    const active = isActivePath(pathname, href);
    return (
      <Link
        ref={first ? firstLinkRef : undefined}
        href={href}
        onClick={onClose}
        aria-current={active ? "page" : undefined}
        className={cn(
          "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
          active
            ? "bg-white/10 text-white"
            : "text-slate-300 hover:bg-white/5 hover:text-white"
        )}
      >
        {active ? (
          <span className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-brand-soft" />
        ) : null}
        <Icon
          className={cn(
            "h-[18px] w-[18px] shrink-0",
            active ? "text-brand-soft" : "text-slate-400 group-hover:text-white"
          )}
          aria-hidden
        />
        <span className="flex-1">{label}</span>
        {badge && badge > 0 ? (
          <span
            className={cn(
              "rounded-md px-1.5 py-0.5 text-[10px] font-semibold tabular-nums",
              active ? "bg-brand/30 text-brand-faint" : "bg-white/10 text-slate-200"
            )}
          >
            {badge > 99 ? "99+" : badge}
          </span>
        ) : null}
      </Link>
    );
  }

  const content = (
    <>
      <div className="flex items-center gap-3 border-b border-white/10 px-4 py-4">
        <Image
          src="/icon.svg"
          alt=""
          width={36}
          height={36}
          className="h-9 w-9 shrink-0 rounded-lg"
        />
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-white">
            Inbox Sentinel
          </p>
          <p className="mt-0.5 truncate text-[11px] leading-snug text-slate-400">
            Executive inbox intelligence
          </p>
        </div>
        <button
          type="button"
          className="ml-auto rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          onClick={onClose}
          aria-label="Close menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>
      <nav className="flex flex-1 flex-col gap-6 overflow-y-auto px-3 py-4" aria-label="Dashboard">
        {groups.map((group, groupIndex) => (
          <div key={group.label} className="space-y-1">
            <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              {group.label}
            </p>
            {group.items.map((item, itemIndex) => (
              <NavLink
                key={item.href}
                href={item.href}
                label={item.label}
                icon={item.icon}
                first={groupIndex === 0 && itemIndex === 0}
                badge={
                  item.badgeKey === "inbox"
                    ? badges.inbox
                    : item.badgeKey === "actions"
                      ? badges.actions
                      : item.badgeKey === "deadlines"
                        ? badges.deadlines
                        : undefined
                }
              />
            ))}
          </div>
        ))}
      </nav>
      <div className="border-t border-white/10 px-4 py-3">
        <p className="text-[11px] leading-relaxed text-slate-500">
          Read-only mailboxes. Completing work stays in Inbox Sentinel.
        </p>
      </div>
    </>
  );

  return (
    <>
      <aside className="hidden w-[15.5rem] shrink-0 flex-col bg-navy lg:flex">
        {content}
      </aside>
      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-navy/60"
            onClick={onClose}
            aria-label="Close overlay"
          />
          <aside
            className="relative z-50 flex h-full w-[16rem] flex-col bg-navy shadow-soft"
            role="dialog"
            aria-modal="true"
            aria-label="Dashboard navigation"
          >
            {content}
          </aside>
        </div>
      ) : null}
    </>
  );
}
