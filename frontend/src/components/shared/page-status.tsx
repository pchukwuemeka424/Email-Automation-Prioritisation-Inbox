import { Spinner } from "@/components/ui/spinner";

export function PageLoading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-20">
      <Spinner className="h-7 w-7" />
      <p className="text-sm text-muted-foreground">{label}</p>
    </div>
  );
}

export function PageEmpty({ children }: { children: React.ReactNode }) {
  return (
    <p className="px-1 py-6 text-sm text-muted-foreground">{children}</p>
  );
}
