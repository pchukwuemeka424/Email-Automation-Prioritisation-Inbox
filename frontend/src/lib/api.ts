import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from "@/lib/auth-storage";
import type {
  ActionItem,
  ActionQueryParams,
  AnalyticsResponse,
  ApiErrorBody,
  EmailAccount,
  EmailDetail,
  EmailQueryParams,
  OAuthStartResponse,
  OverviewStats,
  PaginatedActions,
  PaginatedConversations,
  PaginatedEmails,
  PaginatedNotifications,
  SearchResponse,
  TelegramLinkResponse,
  TelegramStatus,
  WhatsAppStatus,
  TokenResponse,
  User,
  UserPreferences,
  UserPreferencesUpdate,
  WorkspaceInfo,
  ActivityItem,
  DashboardHome,
  ObligationBoard,
  SessionItem,
} from "@/lib/types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

type RequestOptions = RequestInit & {
  skipAuth?: boolean;
  skipRefresh?: boolean;
};

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;

  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });

  if (!res.ok) {
    clearTokens();
    return null;
  }

  const data = (await res.json()) as TokenResponse;
  setTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

function serializeParams(
  params: Record<string, string | number | boolean | undefined>
): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") q.set(k, String(v));
  }
  const s = q.toString();
  return s ? `?${s}` : "";
}

export async function apiFetch<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const { skipAuth, skipRefresh, headers, ...rest } = options;
  const hdrs = new Headers(headers);

  if (!skipAuth) {
    const token = getAccessToken();
    if (token) hdrs.set("Authorization", `Bearer ${token}`);
  }

  if (rest.body && !hdrs.has("Content-Type")) {
    hdrs.set("Content-Type", "application/json");
  }

  let res = await fetch(`${API_BASE}${path}`, { ...rest, headers: hdrs });

  if (res.status === 401 && !skipAuth && !skipRefresh) {
    if (!refreshPromise) {
      refreshPromise = refreshAccessToken().finally(() => {
        refreshPromise = null;
      });
    }
    const newToken = await refreshPromise;
    if (newToken) {
      hdrs.set("Authorization", `Bearer ${newToken}`);
      res = await fetch(`${API_BASE}${path}`, { ...rest, headers: hdrs });
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { message: text };
    }
  }

  if (!res.ok) {
    const err = (data ?? {}) as ApiErrorBody;
    let message = "Request failed";
    if (typeof err.detail === "string") message = err.detail;
    else if (Array.isArray(err.detail)) {
      message = err.detail.map((d) => d.msg).join(", ");
    } else if (err.message) message = err.message;
    const error = new Error(message) as Error & { status?: number };
    error.status = res.status;
    throw error;
  }

  return data as T;
}

export const api = {
  login: (email: string, password: string, mfa_code?: string) =>
    apiFetch<TokenResponse>("/auth/login", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify({ email, password, mfa_code: mfa_code || null }),
    }),

  register: (body: {
    email: string;
    password: string;
    full_name: string;
    timezone?: string;
  }) =>
    apiFetch<TokenResponse>("/auth/register", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify(body),
    }),

  me: () => apiFetch<User>("/auth/me"),

  requestPasswordReset: (email: string) =>
    apiFetch<{ message: string; debug_reset_url?: string | null }>(
      "/auth/password-reset/request",
      {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ email }),
      }
    ),

  confirmPasswordReset: (token: string, new_password: string) =>
    apiFetch<{ message: string }>("/auth/password-reset/confirm", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify({ token, new_password }),
    }),

  mfaSetup: () =>
    apiFetch<{ secret: string; otpauth_url: string }>("/auth/mfa/setup", {
      method: "POST",
    }),

  mfaEnable: (code: string) =>
    apiFetch<User>("/auth/mfa/enable", {
      method: "POST",
      body: JSON.stringify({ code }),
    }),

  mfaDisable: (code: string) =>
    apiFetch<User>("/auth/mfa/disable", {
      method: "POST",
      body: JSON.stringify({ code }),
    }),

  sessions: () => apiFetch<SessionItem[]>("/auth/sessions"),

  revokeSession: (jti: string) =>
    apiFetch<{ message: string }>(`/auth/sessions/${encodeURIComponent(jti)}`, {
      method: "DELETE",
    }),

  workspace: () => apiFetch<WorkspaceInfo>("/workspace"),

  updateWorkspace: (body: { name?: string; share_full_body?: boolean }) =>
    apiFetch<WorkspaceInfo>("/workspace", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  inviteAssistant: (email: string) =>
    apiFetch<{ invite_code: string; email: string }>("/workspace/invites", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),

  acceptInvite: (code: string) =>
    apiFetch<WorkspaceInfo>("/workspace/invites/accept", {
      method: "POST",
      body: JSON.stringify({ code }),
    }),

  revokeMember: (id: string) =>
    apiFetch<{ message: string }>(`/workspace/members/${id}`, {
      method: "DELETE",
    }),

  activity: (params: { page?: number; page_size?: number } = {}) =>
    apiFetch<{ items: ActivityItem[]; total: number }>(
      `/workspace/activity${serializeParams(params)}`
    ),

  home: () => apiFetch<DashboardHome>("/dashboard/home"),

  obligations: (days = 7) =>
    apiFetch<ObligationBoard>(`/dashboard/obligations${serializeParams({ days })}`),

  updateConversation: (id: string, status: string) =>
    apiFetch(`/dashboard/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  suggestedReplyForEmail: (id: string) =>
    apiFetch<{ suggested_reply: string }>(`/emails/${id}/suggested-reply`, {
      method: "POST",
    }),

  suggestedReplyForAction: (id: string) =>
    apiFetch<{ suggested_reply: string }>(`/actions/${id}/suggested-reply`, {
      method: "POST",
    }),

  correctEmail: (id: string, kind: string, note?: string) =>
    apiFetch<EmailDetail>(`/emails/${id}/corrections`, {
      method: "POST",
      body: JSON.stringify({ kind, note }),
    }),

  escalateAction: (id: string, note: string) =>
    apiFetch<ActionItem>(`/actions/${id}/escalate`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),

  logout: () => {
    const refresh = getRefreshToken();
    return apiFetch<{ message: string }>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refresh || "" }),
    });
  },

  overview: () => apiFetch<OverviewStats>("/dashboard/overview"),

  analytics: () => apiFetch<AnalyticsResponse>("/dashboard/analytics"),

  emails: (params: EmailQueryParams = {}) =>
    apiFetch<PaginatedEmails>(
      `/emails${serializeParams(params as Record<string, string | number | boolean | undefined>)}`
    ),

  email: (id: string) => apiFetch<EmailDetail>(`/emails/${id}`),

  actions: (params: ActionQueryParams = {}) =>
    apiFetch<PaginatedActions>(
      `/actions${serializeParams(params as Record<string, string | number | boolean | undefined>)}`
    ),

  updateAction: (
    id: string,
    body: {
      status?: ActionItem["status"];
      notes?: string;
      deadline?: string;
      snoozed_until?: string | null;
      clear_snooze?: boolean;
      suggested_resolution?: boolean;
    }
  ) =>
    apiFetch<ActionItem>(`/actions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  bulkActions: (ids: string[], status: ActionItem["status"]) =>
    apiFetch<{ updated: number }>("/actions/bulk", {
      method: "POST",
      body: JSON.stringify({ ids, status }),
    }),

  conversations: (params: { page?: number; page_size?: number; status?: string; waiting_on?: string } = {}) =>
    apiFetch<PaginatedConversations>(
      `/dashboard/conversations${serializeParams(params)}`
    ),

  search: (q: string) =>
    apiFetch<SearchResponse>(`/dashboard/search${serializeParams({ q })}`),

  accounts: () => apiFetch<EmailAccount[]>("/oauth/accounts"),

  disconnectAccount: (id: string) =>
    apiFetch<{ message: string }>(`/oauth/accounts/${id}`, { method: "DELETE" }),

  syncAccount: (id: string) =>
    apiFetch<{ message: string }>(`/oauth/accounts/${id}/sync`, {
      method: "POST",
    }),

  startGmailOAuth: () =>
    apiFetch<OAuthStartResponse>("/oauth/gmail/start"),

  startOutlookOAuth: () =>
    apiFetch<OAuthStartResponse>("/oauth/outlook/start"),

  googleStatus: () =>
    apiFetch<{ configured: boolean; redirect_uri: string; scopes: string[] }>(
      "/oauth/google/status",
      { skipAuth: true }
    ),

  startGoogleLogin: () =>
    apiFetch<OAuthStartResponse>("/oauth/google/login/start", {
      skipAuth: true,
    }),

  exchangeGoogleCode: (code: string) =>
    apiFetch<TokenResponse>("/oauth/google/exchange", {
      method: "POST",
      skipAuth: true,
      body: JSON.stringify({ code }),
    }),

  preferences: () => apiFetch<UserPreferences>("/settings/preferences"),

  updatePreferences: (body: UserPreferencesUpdate) =>
    apiFetch<UserPreferences>("/settings/preferences", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  telegramStatus: () => apiFetch<TelegramStatus>("/telegram/status"),

  saveTelegramBot: (body: { bot_token: string; bot_username: string }) =>
    apiFetch<TelegramStatus>("/telegram/bot", {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  clearTelegramBot: () =>
    apiFetch<TelegramStatus>("/telegram/bot", { method: "DELETE" }),

  telegramLink: () =>
    apiFetch<TelegramLinkResponse>("/telegram/link", { method: "POST" }),

  telegramUnlink: () =>
    apiFetch<{ message: string }>("/telegram/link", { method: "DELETE" }),

  whatsappStatus: () => apiFetch<WhatsAppStatus>("/whatsapp/status"),

  saveWhatsAppCredentials: (body: {
    access_token: string;
    phone_number_id: string;
  }) =>
    apiFetch<WhatsAppStatus>("/whatsapp/credentials", {
      method: "PUT",
      body: JSON.stringify(body),
    }),

  clearWhatsAppCredentials: () =>
    apiFetch<WhatsAppStatus>("/whatsapp/credentials", { method: "DELETE" }),

  startWhatsAppLink: (phone: string) =>
    apiFetch<WhatsAppStatus>("/whatsapp/link/start", {
      method: "POST",
      body: JSON.stringify({ phone }),
    }),

  verifyWhatsAppLink: (code: string) =>
    apiFetch<WhatsAppStatus>("/whatsapp/link/verify", {
      method: "POST",
      body: JSON.stringify({ code }),
    }),

  unlinkWhatsApp: () =>
    apiFetch<WhatsAppStatus>("/whatsapp/link", { method: "DELETE" }),

  notifications: (params: { page?: number; page_size?: number } = {}) =>
    apiFetch<PaginatedNotifications>(
      `/notifications${serializeParams(params)}`
    ),
};

export { API_BASE };