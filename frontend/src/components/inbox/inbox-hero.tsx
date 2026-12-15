export function InboxHero() {
  return (
    <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
      <div className="max-w-xl">
        <h1 className="text-3xl font-bold tracking-tight text-navy sm:text-4xl">
          Your Intelligent Email Automation Hub
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground sm:text-base">
          Automate triage, prioritise what matters, and surface actions and
          deadlines — without reading every message.
        </p>
      </div>
      <div className="relative mx-auto flex h-36 w-44 shrink-0 items-end justify-center lg:mx-0">
        <div className="absolute bottom-2 h-3 w-28 rounded-full bg-brand/25 blur-[2px]" />
        <div className="absolute bottom-4 h-4 w-32 rounded-[50%] bg-brand/40" />
        <div className="relative z-10 mb-6 flex h-24 w-28 items-center justify-center rounded-2xl border border-border bg-white shadow-soft">
          <svg
            viewBox="0 0 64 48"
            className="h-14 w-16 text-navy"
            fill="none"
            aria-hidden
          >
            <rect
              x="4"
              y="8"
              width="56"
              height="36"
              rx="6"
              className="fill-surface stroke-navy"
              strokeWidth="2"
            />
            <path
              d="M8 14 L32 30 L56 14"
              className="stroke-navy"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span className="absolute -right-2 -top-2 flex h-9 w-9 items-center justify-center rounded-full bg-brand text-white shadow-panel">
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden>
              <path d="M13 2L4 14h7l-1 8 10-14h-7l1-6z" />
            </svg>
          </span>
        </div>
      </div>
    </div>
  );
}
