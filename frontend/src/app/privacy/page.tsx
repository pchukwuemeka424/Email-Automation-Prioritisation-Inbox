import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export const metadata = {
  title: "Privacy Policy | Inbox Sentinel",
  description:
    "How Inbox Sentinel handles Google account data and Gmail read-only access.",
};

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-surface text-navy">
      <header className="border-b border-border/60 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-6 py-5">
          <Link href="/login" className="flex items-center gap-3 text-navy">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white">
              <ShieldCheck className="h-4 w-4" aria-hidden />
            </span>
            <span className="text-base font-semibold tracking-tight">
              Inbox Sentinel
            </span>
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-6 py-12">
        <h1 className="text-3xl font-semibold tracking-tight">Privacy Policy</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Last updated: December 15, 2026
        </p>

        <div className="mt-8 space-y-8 text-sm leading-relaxed text-muted-foreground">
          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Overview</h2>
            <p>
              Inbox Sentinel (&quot;we&quot;, &quot;the app&quot;) helps you prioritize important
              email. When you sign in with Google and connect Gmail, we request
              read-only access so we can sync and score messages for your
              account. We do not send, delete, or modify your email.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">
              Information we collect
            </h2>
            <ul className="list-disc space-y-2 pl-5">
              <li>
                Account details you provide or that Google returns during
                sign-in (such as name and email address).
              </li>
              <li>
                Gmail message metadata and content needed for priority scoring,
                accessed only with the{" "}
                <code className="rounded bg-muted px-1 py-0.5 text-xs">
                  gmail.readonly
                </code>{" "}
                OAuth scope.
              </li>
              <li>
                OAuth tokens used to keep your mailbox connected, stored
                securely for your account.
              </li>
            </ul>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">How we use data</h2>
            <p>
              We use this information solely to provide Inbox Sentinel features:
              authentication, mailbox sync, priority scoring, alerts, and
              related product functionality for the signed-in user. We do not
              sell personal data. Mailbox intelligence is shared with an
              assistant only after the mailbox owner grants access.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">
              Google user data
            </h2>
            <p>
              Google user data obtained via OAuth is used only to provide and
              improve the features you request. Access is limited to the scopes
              you approve. You can revoke access at any time in your Google
              Account security settings, or by disconnecting Gmail inside Inbox
              Sentinel.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Data retention</h2>
            <p>
              We retain account and synced email data while your account is
              active and as needed to operate the service. You may request
              deletion of your account data by contacting support.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Contact</h2>
            <p>
              Questions about this policy:{" "}
              <a
                className="font-medium text-brand underline-offset-2 hover:underline"
                href="mailto:pchukwuemeka424@gmail.com"
              >
                pchukwuemeka424@gmail.com
              </a>
              .
            </p>
          </section>
        </div>

        <p className="mt-12 flex flex-wrap gap-x-4 gap-y-2 text-sm">
          <Link
            href="/terms"
            className="font-medium text-brand underline-offset-2 hover:underline"
          >
            Terms of Service
          </Link>
          <Link
            href="/login"
            className="font-medium text-brand underline-offset-2 hover:underline"
          >
            Back to sign in
          </Link>
        </p>
      </main>
    </div>
  );
}
