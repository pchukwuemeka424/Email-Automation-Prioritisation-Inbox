"use client";

import { AlertTriangle, CalendarDays, Mail } from "lucide-react";
import { cn } from "@/lib/utils";

export function InboxStats({
  important,
  needsAction,
  upcomingDeadlines,
  loading,
}: {
  important: number;
  needsAction: number;
  upcomingDeadlines: number;
  loading?: boolean;
}) {
  const cards = [
    {
      label: "Important Emails",
      value: important,
      icon: Mail,
      iconClass: "bg-brand-faint text-brand",
    },
    {
      label: "Needs Action",
      value: needsAction,
      icon: AlertTriangle,
      iconClass: "bg-red-50 text-destructive",
    },
    {
      label: "Upcoming Deadline",
      value: upcomingDeadlines,
      icon: CalendarDays,
      iconClass: "bg-orange-50 text-warning",
    },
  ];

  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {cards.map(({ label, value, icon: Icon, iconClass }) => (
        <div key={label} className="panel flex items-center gap-4 p-4 sm:p-5">
          <div
            className={cn(
              "flex h-11 w-11 shrink-0 items-center justify-center rounded-xl",
              iconClass
            )}
          >
            <Icon className="h-5 w-5" aria-hidden />
          </div>
          <div>
            <p className="text-2xl font-semibold tabular-nums text-navy">
              {loading ? "—" : value}
            </p>
            <p className="text-sm text-muted-foreground">{label}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
