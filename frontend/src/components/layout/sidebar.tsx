"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  Bell,
  CalendarDays,
  Inbox,
  Layers,
  ListChecks,
  Mail,
  Settings,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

const primaryNav = [
  { href: "/dashboard/priority", label: "Inbox", icon: Inbox, badgeKey: "inbox" as const },
  { href: "/dashboard/critical", label: "Critical", icon: AlertTriangle, badgeKey: null },
  { href: "/dashboard/actions", label: "Actions", icon: ListChecks, badgeKey: "actions" as const },
  { href: "/dashboard/deadlines", label: "Deadlines", icon: CalendarDays, badgeKey: "deadlines" as const },
];

const secondaryNav = [
  { href: "/dashboard/accounts", label: "Accounts", icon: Layers },
  { href: "/dashboard/notifications", label: "Alerts", icon: Bell },
  { href: "/dashboard/settings", label: "Settings", icon: Settings },
];

export function Sidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const [badges, setBadges] = useState({ inbox: 0, actions: 0, deadlines: 0 });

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

  function NavLink({
    href,
    label,
    icon: Icon,
    badge,
  }: {
    href: string;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: number;
  }) {
    const active =
      pathname === href ||
      (href !== "/dashboard/priority" && pathname.startsWith(href));
    return (
      <Link
        href={href}
        onClick={onClose}
        className={cn(
          "group flex items-center gap-3 rounded-full px-3 py-2.5 text-sm font-medium transition-colors",
          active
            ? "bg-brand-soft text-white"
            : "text-slate-300 hover:bg-white/5 hover:text-white"
        )}
      >
        <Icon
          className={cn(
            "h-[18px] w-[18px] shrink-0",
            active ? "text-white" : "text-slate-400 group-hover:text-white"
          )}
          aria-hidden
        />
        <span className="flex-1">{label}</span>
        {badge && badge > 0 ? (
          <span
            className={cn(
              "rounded-full px-1.5 py-0.5 text-[10px] font-semibold tabular-nums",
              active ? "bg-white/20 text-white" : "bg-brand-soft text-white"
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
      <div className="flex items-start gap-3 border-b border-white/10 px-5 py-5">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10">
          <Mail className="h-5 w-5 text-white" aria-hidden />
        </div>
        <div className="min-w-0 pt-0.5">
          <p className="truncate text-sm font-semibold text-white">
            Inbox Sentinel
          </p>
          <p className="mt-0.5 text-[11px] leading-snug text-slate-400">
            Email Prioritisation Assistant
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
      <nav className="flex flex-1 flex-col gap-6 overflow-y-auto px-3 py-5">
        <div className="space-y-1">
          <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Monitor
          </p>
          {primaryNav.map((item) => (
            <NavLink
              key={item.href}
              href={item.href}
              label={item.label}
              icon={item.icon}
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
        <div className="space-y-1">
          <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            System
          </p>
          {secondaryNav.map((item) => (
            <NavLink key={item.href} {...item} />
          ))}
        </div>
      </nav>
    </>
  );

  return (
    <>
      <aside className="hidden w-[16rem] shrink-0 flex-col bg-navy lg:flex">
        {content}
      </aside>
      {open ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-navy/70"
            onClick={onClose}
            aria-label="Close overlay"
          />
          <aside className="relative z-50 flex h-full w-[16rem] flex-col bg-navy shadow-soft">
            {content}
          </aside>
        </div>
      ) : null}
    </>
  );
}
