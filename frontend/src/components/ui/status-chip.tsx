import { cn } from "@/lib/utils";

const tones = {
  brand: "bg-brand-faint text-brand-deep",
  neutral: "bg-surface text-muted-foreground",
  danger: "bg-red-50 text-destructive",
  warning: "bg-orange-50 text-warning",
  success: "bg-emerald-50 text-success",
  amber: "bg-amber-50 text-amber-800",
} as const;

export function StatusChip({
  children,
  tone = "brand",
  className,
}: {
  children: React.ReactNode;
  tone?: keyof typeof tones;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
