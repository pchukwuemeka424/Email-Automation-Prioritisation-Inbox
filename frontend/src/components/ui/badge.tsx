import { cn } from "@/lib/utils";

const variants = {
  default: "bg-brand-faint text-brand border-transparent",
  secondary: "bg-surface-inset text-navy border-transparent",
  outline: "text-navy border-border bg-white",
  success: "bg-emerald-50 text-success border-transparent",
  warning: "bg-orange-50 text-warning border-transparent",
  danger: "bg-red-50 text-destructive border-transparent",
};

export function Badge({
  className,
  variant = "default",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  variant?: keyof typeof variants;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide",
        variants[variant],
        className
      )}
      {...props}
    />
  );
}
