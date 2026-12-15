import {
  AlertCircle,
  Calendar,
  Inbox,
  ListChecks,
  Mail,
  MessageSquare,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { OverviewStats } from "@/lib/types";

const items: {
  key: keyof OverviewStats;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { key: "total_emails_monitored", label: "Emails monitored", icon: Inbox },
  { key: "critical_emails", label: "Critical", icon: AlertCircle },
  { key: "high_priority_emails", label: "High priority", icon: AlertCircle },
  { key: "pending_actions", label: "Pending actions", icon: ListChecks },
  { key: "overdue_actions", label: "Overdue actions", icon: Calendar },
  { key: "upcoming_deadlines", label: "Upcoming deadlines", icon: Calendar },
  { key: "unresolved_conversations", label: "Open conversations", icon: MessageSquare },
  { key: "accounts_connected", label: "Accounts connected", icon: Mail },
];

export function StatCards({ stats }: { stats: OverviewStats | null }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {items.map(({ key, label, icon: Icon }) => (
        <Card key={key}>
          <CardContent className="flex items-start gap-4 p-6">
            <div className="rounded-md bg-brand/10 p-2.5 text-brand">
              <Icon className="h-5 w-5" aria-hidden />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">{label}</p>
              <p className="mt-1 text-2xl font-semibold text-navy tabular-nums">
                {stats ? stats[key] : "—"}
              </p>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}