import { cn } from "@/lib/utils";

export function StatTile({
  label,
  value,
  icon: Icon,
  hint,
  tone = "brand",
}: {
  label: string;
  value: string | number;
  icon?: React.ComponentType<{ className?: string }>;
  hint?: string;
  tone?: "brand" | "danger" | "warning" | "success" | "neutral";
}) {
  const wrap = {
    brand: "bg-brand-faint text-brand-deep",
    danger: "bg-red-50 text-destructive",
    warning: "bg-orange-50 text-warning",
    success: "bg-emerald-50 text-success",
    neutral: "bg-surface text-navy",
  }[tone];

  return (
    <div className="panel flex items-center gap-3.5 p-4">
      {Icon ? (
        <div
          className={cn(
            "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg",
            wrap
          )}
        >
          <Icon className="h-4 w-4" aria-hidden />
        </div>
      ) : null}
      <div className="min-w-0">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {label}
        </p>
        <p className="mt-0.5 text-2xl font-semibold tabular-nums tracking-tight text-navy">
          {value}
        </p>
        {hint ? (
          <p className="mt-0.5 truncate text-xs text-muted-foreground">{hint}</p>
        ) : null}
      </div>
    </div>
  );
}
