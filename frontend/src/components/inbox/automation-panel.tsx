import { Check } from "lucide-react";

const CHECKLIST = [
  "Read-only mailbox sync",
  "Priority scoring",
  "Action and deadline extraction",
  "Assistant queue updates stay in the app",
];

export function AutomationPanel({
  totalEmails,
  needsAction,
  withDeadlines,
}: {
  active?: boolean;
  onToggle?: () => void;
  totalEmails: number;
  autoPrioritised?: number;
  needsAction: number;
  withDeadlines: number;
  hoursSaved?: number;
}) {
  return (
    <aside className="space-y-4">
      <div className="panel p-5">
        <p className="text-sm font-semibold text-navy">Monitoring</p>
        <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
          Mailboxes stay read-only. Work is completed in Inbox Sentinel.
        </p>
        <ul className="mt-4 space-y-2.5">
          {CHECKLIST.map((item) => (
            <li key={item} className="flex items-center gap-2.5 text-sm text-navy">
              <span className="flex h-5 w-5 items-center justify-center rounded-md bg-brand-faint text-brand-deep">
                <Check className="h-3 w-3" strokeWidth={3} />
              </span>
              {item}
            </li>
          ))}
        </ul>
      </div>
      <div className="panel p-5">
        <p className="text-sm font-semibold text-navy">Current load</p>
        <ul className="mt-4 space-y-3 text-sm">
          <li className="flex items-center justify-between gap-3">
            <span className="text-muted-foreground">Monitored emails</span>
            <span className="font-semibold tabular-nums text-navy">{totalEmails}</span>
          </li>
          <li className="flex items-center justify-between gap-3">
            <span className="text-muted-foreground">Needs action</span>
            <span className="font-semibold tabular-nums text-navy">{needsAction}</span>
          </li>
          <li className="flex items-center justify-between gap-3">
            <span className="text-muted-foreground">With deadlines</span>
            <span className="font-semibold tabular-nums text-navy">{withDeadlines}</span>
          </li>
        </ul>
      </div>
    </aside>
  );
}
