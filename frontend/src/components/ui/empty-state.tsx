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
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-white px-6 py-16 text-center shadow-panel">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-brand-faint">
        <Icon className="h-6 w-6 text-brand" aria-hidden />
      </div>
      <p className="text-base font-semibold text-navy">{title}</p>
      {description ? (
        <p className="mt-1.5 max-w-sm text-sm text-muted-foreground">
          {description}
        </p>
      ) : null}
    </div>
  );
}
