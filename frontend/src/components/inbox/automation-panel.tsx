"use client";

import { Check } from "lucide-react";
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
} from "recharts";
import { cn } from "@/lib/utils";

const CHECKLIST = [
  "Scan new emails",
  "Prioritise important mail",
  "Detect action items",
  "Track deadlines",
];

export function AutomationPanel({
  active,
  onToggle,
  totalEmails,
  autoPrioritised,
  needsAction,
  withDeadlines,
  hoursSaved,
}: {
  active: boolean;
  onToggle: () => void;
  totalEmails: number;
  autoPrioritised: number;
  needsAction: number;
  withDeadlines: number;
  hoursSaved: number;
}) {
  const chartData = [
    { name: "Auto-Prioritised", value: Math.max(autoPrioritised, 1), color: "#B8860B" },
    { name: "Needs Action", value: Math.max(needsAction, 0) || 0.01, color: "#EF4444" },
    { name: "With Deadlines", value: Math.max(withDeadlines, 0) || 0.01, color: "#7C3AED" },
  ];

  const bars = [40, 65, 50, 80, 55, 90, 70];

  return (
    <aside className="space-y-4">
      <div className="rounded-2xl border border-border bg-white p-5 shadow-card">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold text-navy">Automation Status</p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Background sync & AI triage
            </p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={active}
            onClick={onToggle}
            className={cn(
              "relative h-7 w-12 rounded-full transition-colors",
              active ? "bg-success" : "bg-slate-300"
            )}
          >
            <span
              className={cn(
                "absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-transform",
                active ? "left-5" : "left-0.5"
              )}
            />
          </button>
        </div>
        <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-success">
          {active ? "Active" : "Paused"}
        </p>
        <ul className="mt-4 space-y-2.5">
          {CHECKLIST.map((item) => (
            <li key={item} className="flex items-center gap-2.5 text-sm text-navy">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-brand-faint text-brand-deep">
                <Check className="h-3 w-3" strokeWidth={3} />
              </span>
              {item}
            </li>
          ))}
        </ul>
      </div>

      <div className="rounded-2xl border border-border bg-white p-5 shadow-card">
        <p className="text-sm font-semibold text-navy">Inbox Insights</p>
        <div className="mt-4 flex items-center gap-4">
          <div className="relative h-28 w-28 shrink-0">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={chartData}
                  dataKey="value"
                  innerRadius={34}
                  outerRadius={48}
                  paddingAngle={2}
                  strokeWidth={0}
                >
                  {chartData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <p className="text-lg font-bold tabular-nums text-navy">
                {totalEmails}
              </p>
              <p className="text-[10px] text-muted-foreground">Total Emails</p>
            </div>
          </div>
          <ul className="min-w-0 flex-1 space-y-2 text-xs">
            <li className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-muted-foreground">
                <span className="h-2 w-2 rounded-full bg-brand" />
                Auto-Prioritised
              </span>
              <span className="font-semibold tabular-nums text-navy">
                {autoPrioritised}
              </span>
            </li>
            <li className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-muted-foreground">
                <span className="h-2 w-2 rounded-full bg-accent-red" />
                Needs Action
              </span>
              <span className="font-semibold tabular-nums text-navy">
                {needsAction}
              </span>
            </li>
            <li className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-muted-foreground">
                <span className="h-2 w-2 rounded-full bg-accent-purple" />
                With Deadlines
              </span>
              <span className="font-semibold tabular-nums text-navy">
                {withDeadlines}
              </span>
            </li>
          </ul>
        </div>
      </div>

      <div className="rounded-2xl border border-border bg-white p-5 shadow-card">
        <p className="text-sm font-semibold text-navy">Time Saved</p>
        <p className="mt-2 text-3xl font-bold tabular-nums text-navy">
          {hoursSaved.toFixed(1)}{" "}
          <span className="text-base font-medium text-muted-foreground">
            hours
          </span>
        </p>
        <p className="mt-1 text-xs text-muted-foreground">Estimated this week</p>
        <div className="mt-4 flex h-16 items-end gap-1.5">
          {bars.map((h, i) => (
            <div
              key={i}
              className="flex-1 rounded-t-md bg-brand/80"
              style={{ height: `${h}%` }}
            />
          ))}
        </div>
      </div>
    </aside>
  );
}
