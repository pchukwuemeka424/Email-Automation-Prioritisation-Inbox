import { Inbox } from "lucide-react";

export function EmptyState({
  title,
  description,
  icon: Icon = Inbox,
}: {
  title: string;
  description?: string;
  icon?: React.ComponentType<{ className?: string }>;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-white px-6 py-14 text-center shadow-panel">
      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-lg bg-brand-faint">
        <Icon className="h-5 w-5 text-brand-deep" aria-hidden />
      </div>
      <p className="text-base font-semibold text-navy">{title}</p>
      {description ? (
        <p className="mt-1.5 max-w-sm text-sm leading-relaxed text-muted-foreground">
          {description}
        </p>
      ) : null}
    </div>
  );
}
