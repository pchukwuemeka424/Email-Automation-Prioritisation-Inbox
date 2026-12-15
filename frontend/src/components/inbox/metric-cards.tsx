import { AlertTriangle, CalendarDays, Layers, Mail } from "lucide-react";
import { cn } from "@/lib/utils";

export function MetricCards({
  important,
  needsAction,
  upcomingDeadlines,
  autoPrioritisedPct,
  loading,
}: {
  important: number;
  needsAction: number;
  upcomingDeadlines: number;
  autoPrioritisedPct: number;
  loading?: boolean;
}) {
  const cards = [
    {
      value: loading ? "—" : String(important),
      label: "Important Emails",
      icon: Mail,
      wrap: "bg-brand-faint text-brand-deep",
    },
    {
      value: loading ? "—" : String(needsAction),
      label: "Needs Action",
      icon: AlertTriangle,
      wrap: "bg-red-50 text-accent-red",
    },
    {
      value: loading ? "—" : String(upcomingDeadlines),
      label: "Upcoming Deadlines",
      icon: CalendarDays,
      wrap: "bg-violet-50 text-accent-purple",
    },
    {
      value: loading ? "—" : `${autoPrioritisedPct}%`,
      label: "Auto-Prioritised",
      icon: Layers,
      wrap: "bg-amber-50 text-brand-deep",
    },
  ];

  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map(({ value, label, icon: Icon, wrap }) => (
        <div
          key={label}
          className="flex items-center gap-4 rounded-2xl border border-border bg-white p-4 shadow-card"
        >
          <div
            className={cn(
              "flex h-12 w-12 shrink-0 items-center justify-center rounded-xl",
              wrap
            )}
          >
            <Icon className="h-5 w-5" aria-hidden />
          </div>
          <div>
            <p className="text-2xl font-bold tabular-nums text-navy">{value}</p>
            <p className="text-sm text-muted-foreground">{label}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
