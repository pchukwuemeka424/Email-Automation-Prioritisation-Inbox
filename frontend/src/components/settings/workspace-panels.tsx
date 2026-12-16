"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { ActivityItem, SessionItem, WorkspaceInfo } from "@/lib/types";
import { useAuth } from "@/contexts/auth-context";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatDate } from "@/lib/utils";

export function TeamPanel() {
  const { user, refreshUser } = useAuth();
  const [workspace, setWorkspace] = useState<WorkspaceInfo | null>(null);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const assistant = user?.workspace_role === "assistant";

  async function load() {
    try {
      setWorkspace(await api.workspace());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load team");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="space-y-4">
      {error ? <p className="text-sm text-red-800">{error}</p> : null}
      {message ? <p className="text-sm text-emerald-800">{message}</p> : null}
      <p className="text-sm text-muted-foreground">
        Role: {workspace?.role || "personal"}. Assistants never receive mailbox
        tokens. Full message bodies stay hidden unless the executive turns that on.
      </p>
      {!assistant ? (
        <>
          <label className="flex items-center gap-2 text-sm text-navy">
            <input
              type="checkbox"
              checked={Boolean(workspace?.share_full_body)}
              onChange={(e) =>
                void api
                  .updateWorkspace({ share_full_body: e.target.checked })
                  .then(setWorkspace)
              }
            />
            Allow assistants to read full message bodies
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input
              placeholder="assistant@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <Button
              type="button"
              onClick={() =>
                void api
                  .inviteAssistant(email)
                  .then(async (invite) => {
                    setMessage(`Invite code for ${invite.email}: ${invite.invite_code}`);
                    await load();
                  })
                  .catch((e) => setError(e instanceof Error ? e.message : "Invite failed"))
              }
            >
              Invite assistant
            </Button>
          </div>
          <ul className="space-y-2 text-sm">
            {(workspace?.invites || []).map((invite) => (
              <li key={invite.id}>
                Pending {invite.email} · code {invite.invite_code}
              </li>
            ))}
            {(workspace?.members || []).map((member) => (
              <li key={member.id} className="flex items-center justify-between gap-2">
                <span>
                  {member.email} · {member.role} · {member.status}
                </span>
                {member.role === "assistant" ? (
                  <button
                    type="button"
                    className="text-sm font-medium text-brand hover:underline"
                    onClick={() =>
                      void api.revokeMember(member.id).then(load)
                    }
                  >
                    Revoke
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="text-sm text-navy">
          You are working the executive queue. Mailbox connection stays with the executive.
        </p>
      )}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          placeholder="Invite code"
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
        <Button
          type="button"
          variant="outline"
          onClick={() =>
            void api
              .acceptInvite(code)
              .then(async () => {
                setMessage("Invite accepted");
                await refreshUser();
                await load();
              })
              .catch((e) => setError(e instanceof Error ? e.message : "Could not accept invite"))
          }
        >
          Accept invite
        </Button>
      </div>
    </div>
  );
}

export function ActivityPanel() {
  const { user } = useAuth();
  const [items, setItems] = useState<ActivityItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.workspace_role === "assistant") return;
    void api
      .activity({ page_size: 40 })
      .then((res) => setItems(res.items))
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load activity"));
  }, [user?.workspace_role]);

  if (user?.workspace_role === "assistant") {
    return (
      <p className="text-sm text-muted-foreground">
        The executive reviews who opened which thread.
      </p>
    );
  }

  return (
    <div className="space-y-2">
      {error ? <p className="text-sm text-red-800">{error}</p> : null}
      <ul className="space-y-2 text-sm">
        {items.map((item) => (
          <li key={item.id} className="rounded-lg border border-border px-3 py-2">
            <p className="font-medium text-navy">
              {item.actor_name || item.actor_email || "Someone"} · {item.operation}
            </p>
            <p className="text-xs text-muted-foreground">
              {formatDate(item.timestamp)}
              {typeof item.metadata.subject === "string"
                ? ` · ${item.metadata.subject}`
                : ""}
            </p>
          </li>
        ))}
        {!items.length ? (
          <li className="text-muted-foreground">No activity yet.</li>
        ) : null}
      </ul>
    </div>
  );
}

export function SecurityPanel() {
  const { user, refreshUser } = useAuth();
  const [secret, setSecret] = useState<string | null>(null);
  const [otpauth, setOtpauth] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    void api.sessions().then(setSessions).catch(() => setSessions([]));
  }, []);

  return (
    <div className="space-y-4">
      {error ? <p className="text-sm text-red-800">{error}</p> : null}
      {message ? <p className="text-sm text-emerald-800">{message}</p> : null}
      <p className="text-sm text-navy">
        MFA is {user?.mfa_enabled ? "on" : "off"}.
      </p>
      {!user?.mfa_enabled ? (
        <Button
          type="button"
          variant="outline"
          onClick={() =>
            void api.mfaSetup().then((res) => {
              setSecret(res.secret);
              setOtpauth(res.otpauth_url);
            })
          }
        >
          Set up authenticator
        </Button>
      ) : null}
      {secret ? (
        <div className="rounded-lg border border-border bg-surface px-3 py-2 text-xs">
          <p>Secret: {secret}</p>
          {otpauth ? <p className="mt-1 break-all">{otpauth}</p> : null}
        </div>
      ) : null}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          placeholder="6-digit code"
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
        {!user?.mfa_enabled ? (
          <Button
            type="button"
            onClick={() =>
              void api
                .mfaEnable(code)
                .then(async () => {
                  setMessage("MFA enabled");
                  await refreshUser();
                })
                .catch((e) => setError(e instanceof Error ? e.message : "Could not enable MFA"))
            }
          >
            Enable MFA
          </Button>
        ) : (
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              void api
                .mfaDisable(code)
                .then(async () => {
                  setMessage("MFA disabled");
                  await refreshUser();
                })
                .catch((e) => setError(e instanceof Error ? e.message : "Could not disable MFA"))
            }
          >
            Disable MFA
          </Button>
        )}
      </div>
      <div>
        <p className="text-sm font-semibold text-navy">Sessions</p>
        <ul className="mt-2 space-y-2 text-sm">
          {sessions.map((session) => (
            <li key={session.jti} className="flex items-center justify-between gap-2">
              <span>
                {session.created_at ? formatDate(session.created_at) : session.jti}
              </span>
              <button
                type="button"
                className="text-sm font-medium text-brand hover:underline"
                onClick={() =>
                  void api.revokeSession(session.jti).then(() =>
                    api.sessions().then(setSessions)
                  )
                }
              >
                Revoke
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
