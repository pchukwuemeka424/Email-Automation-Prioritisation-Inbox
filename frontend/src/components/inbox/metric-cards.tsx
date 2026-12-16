import { AlertTriangle, CalendarDays, Mail, ShieldAlert } from "lucide-react";
import { StatTile } from "@/components/shared/stat-tile";

export function MetricCards({
  important,
  needsAction,
  upcomingDeadlines,
  overdue,
  loading,
}: {
  important: number;
  needsAction: number;
  upcomingDeadlines: number;
  overdue?: number;
  autoPrioritisedPct?: number;
  loading?: boolean;
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <StatTile
        value={loading ? "—" : important}
        label="Important emails"
        icon={Mail}
      />
      <StatTile
        value={loading ? "—" : needsAction}
        label="Needs action"
        icon={AlertTriangle}
        tone="danger"
      />
      <StatTile
        value={loading ? "—" : upcomingDeadlines}
        label="Upcoming deadlines"
        icon={CalendarDays}
        tone="warning"
      />
      <StatTile
        value={loading ? "—" : overdue ?? 0}
        label="Overdue"
        icon={ShieldAlert}
        tone="danger"
      />
    </div>
  );
}
