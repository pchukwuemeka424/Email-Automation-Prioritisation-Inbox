import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export const metadata = {
  title: "Terms of Service | Inbox Sentinel",
  description:
    "Terms governing use of Inbox Sentinel, including Google sign-in and read-only Gmail access.",
};

export default function TermsPage() {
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
        <h1 className="text-3xl font-semibold tracking-tight">
          Terms of Service
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Last updated: December 16, 2026
        </p>

        <div className="mt-8 space-y-8 text-sm leading-relaxed text-muted-foreground">
          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Agreement</h2>
            <p>
              These Terms of Service (&quot;Terms&quot;) govern your use of Inbox
              Sentinel (&quot;the app&quot;, &quot;we&quot;). By creating an
              account, signing in with Google, or connecting a mailbox, you
              agree to these Terms and to our{" "}
              <Link
                href="/privacy"
                className="font-medium text-brand underline-offset-2 hover:underline"
              >
                Privacy Policy
              </Link>
              .
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">The service</h2>
            <p>
              Inbox Sentinel helps you prioritize important email. After you
              sign in and connect a mailbox, we sync and score messages for
              your account, surface actions and deadlines, and may send alerts
              you configure. The app is a monitoring and prioritisation tool. It
              is not an email client, marketing product, or autonomous sending
              agent.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Accounts</h2>
            <ul className="list-disc space-y-2 pl-5">
              <li>
                You are responsible for keeping your sign-in credentials
                confidential and for activity on your account.
              </li>
              <li>
                Each person uses their own account. An assistant can view an
                executive mailbox only after the mailbox owner grants access.
              </li>
              <li>
                You must provide accurate account information and use the
                service only if you are legally able to do so.
              </li>
            </ul>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">
              Google and Gmail access
            </h2>
            <p>
              If you connect Gmail, you authorize Inbox Sentinel to use Google
              OAuth with the{" "}
              <code className="rounded bg-muted px-1 py-0.5 text-xs">
                gmail.readonly
              </code>{" "}
              scope. We use that access only to provide features you request.
              We do not send, delete, or modify your email. You can revoke
              access at any time in your Google Account security settings or by
              disconnecting Gmail in Inbox Sentinel.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Acceptable use</h2>
            <p>You agree not to:</p>
            <ul className="list-disc space-y-2 pl-5">
              <li>
                Use the service to access a mailbox you are not authorized to
                open.
              </li>
              <li>
                Attempt to bypass authentication, tenant isolation, or
                read-only mailbox controls.
              </li>
              <li>
                Interfere with the service, probe it without authorization, or
                use it for unlawful activity.
              </li>
              <li>
                Misrepresent your identity or the origin of connected accounts.
              </li>
            </ul>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">
              AI scoring and alerts
            </h2>
            <p>
              Priority scores, extracted actions, and notifications are
              automated aids. They may be incomplete or incorrect. You remain
              responsible for reviewing your mail and for any decisions you
              make from Inbox Sentinel.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">
              Suspension and termination
            </h2>
            <p>
              You may stop using the app and disconnect Gmail at any time. We
              may suspend or close access if these Terms are violated, if
              required for security, or if we discontinue the service. After
              termination, we handle remaining account data as described in the
              Privacy Policy.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Disclaimer</h2>
            <p>
              The service is provided as-is. We do not guarantee uninterrupted
              availability, error-free classification, or that every important
              message will be flagged. To the extent permitted by law, we are
              not liable for indirect or consequential loss arising from use of
              Inbox Sentinel.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Changes</h2>
            <p>
              We may update these Terms. The date at the top of this page shows
              the latest revision. Continued use of the app after an update
              means you accept the revised Terms.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold text-navy">Contact</h2>
            <p>
              Questions about these Terms:{" "}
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
            href="/privacy"
            className="font-medium text-brand underline-offset-2 hover:underline"
          >
            Privacy Policy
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
