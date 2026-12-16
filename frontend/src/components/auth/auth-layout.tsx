import {
  BellRing,
  Lock,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import Link from "next/link";

export function AuthLayout({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col bg-surface lg:flex-row">
      <div className="flex flex-1 flex-col justify-center px-6 py-12 lg:max-w-md lg:px-12 xl:max-w-lg xl:px-16">
        <Link href="/login" className="mb-10 flex items-center gap-3 text-navy">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand text-white">
            <ShieldCheck className="h-5 w-5" aria-hidden />
          </span>
          <span className="text-lg font-semibold tracking-tight">
            Inbox Sentinel
          </span>
        </Link>
        <h1 className="text-3xl font-semibold tracking-tight text-navy">
          {title}
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
          {subtitle}
        </p>
        <div className="mt-8">{children}</div>
        <p className="mt-10 text-xs text-muted-foreground">
          <Link
            href="/privacy"
            className="underline-offset-2 hover:text-navy hover:underline"
          >
            Privacy Policy
          </Link>
          <span className="px-2" aria-hidden>
            ·
          </span>
          <Link
            href="/terms"
            className="underline-offset-2 hover:text-navy hover:underline"
          >
            Terms of Service
          </Link>
        </p>
      </div>
      <AuthSidePanel />
    </div>
  );
}

function AuthSidePanel() {
  const points = [
    {
      icon: Lock,
      title: "Read-only access",
      body: "OAuth never sends or modifies your mail.",
    },
    {
      icon: Sparkles,
      title: "Important only",
      body: "Spam and promotions are filtered out automatically.",
    },
    {
      icon: BellRing,
      title: "Action alerts",
      body: "Critical items and deadlines surface when they matter.",
    },
  ];

  return (
    <div className="relative hidden flex-1 flex-col justify-center bg-navy px-12 py-16 text-white lg:flex xl:px-20">
      <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand-soft">
        Enterprise inbox intelligence
      </p>
      <h2 className="mt-4 max-w-lg text-3xl font-semibold leading-tight tracking-tight xl:text-4xl">
        Focus on mail that needs a decision.
      </h2>
      <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-300">
        Sentinel monitors Gmail and Outlook in the background, scores priority,
        and keeps noise out of your queue.
      </p>
      <ul className="mt-10 max-w-md space-y-4">
        {points.map(({ icon: Icon, title, body }) => (
          <li
            key={title}
            className="flex gap-4 rounded-xl border border-white/10 bg-navy-soft/60 p-4"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand text-white">
              <Icon className="h-5 w-5" aria-hidden />
            </span>
            <div>
              <p className="text-sm font-semibold text-white">{title}</p>
              <p className="mt-1 text-sm text-slate-300">{body}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
