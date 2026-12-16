export type UserRole = "user" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  timezone: string;
  mfa_enabled: boolean;
  telegram_linked: boolean;
  whatsapp_linked?: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface SenderInfo {
  name: string | null;
  email: string;
}

export interface EmailListItem {
  id: string;
  account_id: string;
  provider: string;
  sender: SenderInfo;
  subject: string;
  snippet: string | null;
  received_at: string;
  classification: string | null;
  priority_score: number | null;
  requires_action: boolean;
  ai_summary: string | null;
  provider_thread_id: string | null;
  has_attachments: boolean;
  nearest_deadline?: string | null;
}

export interface EmailDetail extends EmailListItem {
  body_text: string | null;
  body_html_sanitized: string | null;
  recipients: { name: string | null; email: string; type: string }[];
  attachments: {
    filename: string;
    mime_type: string | null;
    size: number | null;
    attachment_id: string | null;
  }[];
  classification_explanation: string[];
  ai_confidence: number | null;
  provider_web_link: string | null;
  conversation_id: string | null;
  detected_actions: {
    id?: string;
    action_type?: string | null;
    description?: string | null;
    status?: string | null;
    deadline?: string | null;
    priority?: number | null;
  }[];
  extracted_deadlines: {
    raw_text?: string | null;
    resolved_at?: string | null;
    confidence?: number | null;
    verified?: boolean | null;
    deadline_type?: string | null;
  }[];
}

export interface PaginatedEmails {
  items: EmailListItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export type ActionStatus =
  | "pending"
  | "in_progress"
  | "completed"
  | "dismissed"
  | "expired";

export interface ActionItem {
  id: string;
  email_id: string;
  conversation_id: string | null;
  action_type: string;
  description: string;
  sender: string | null;
  subject: string | null;
  priority: number;
  confidence: number;
  deadline: string | null;
  deadline_verified: boolean;
  status: ActionStatus;
  ai_explanation: string | null;
  suggested_resolution: boolean;
  suggested_resolution_reason: string | null;
  snoozed_until: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedActions {
  items: ActionItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ConversationItem {
  id: string;
  account_id: string;
  provider_thread_id: string;
  email_ids: string[];
  participants: string[];
  summary: string | null;
  original_request: string | null;
  latest_development: string | null;
  outstanding_actions: string[];
  deadline: string | null;
  latest_activity: string;
  priority: number;
  status: string;
  email_count: number;
}

export interface PaginatedConversations {
  items: ConversationItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export type EmailProvider = "gmail" | "outlook";
export type SyncStatus =
  | "pending"
  | "syncing"
  | "idle"
  | "error"
  | "disconnected";

export interface EmailAccount {
  id: string;
  provider: EmailProvider;
  email_address: string;
  display_name: string | null;
  sync_status: SyncStatus;
  last_synced_at: string | null;
  granted_scopes: string[];
  created_at: string;
  error_message: string | null;
}

export interface OAuthStartResponse {
  authorization_url: string;
  state: string;
}

export interface TelegramLinkResponse {
  link_code: string;
  bot_username: string;
  deep_link: string;
  expires_in_seconds: number;
}

export interface TelegramStatus {
  configured: boolean;
  linked: boolean;
  bot_username: string | null;
  token_hint: string | null;
  polling_enabled: boolean;
}

export interface WhatsAppStatus {
  configured: boolean;
  linked: boolean;
  phone_number_id: string | null;
  display_phone_number: string | null;
  linked_phone: string | null;
  token_hint: string | null;
  pending_verification: boolean;
  /** Set on link/start — whether Cloud API accepted the OTP message. */
  delivery_ok?: boolean | null;
  delivery_message?: string | null;
  /** Present when Cloud API delivery failed so Settings can finish linking. */
  verification_code?: string | null;
  /** Development only. */
  debug_code?: string | null;
}

export interface NotificationPreferences {
  critical_immediate: boolean;
  high_prompt: boolean;
  medium_in_digest: boolean;
  low_in_daily: boolean;
  daily_briefing_enabled: boolean;
  daily_briefing_time: string;
  deadline_reminders: number[];
  working_hours_start: string;
  working_hours_end: string;
  quiet_hours_enabled: boolean;
}

export interface UserPreferences {
  timezone: string;
  monitoring_frequency_seconds: number;
  priority_thresholds: Record<string, number>;
  notifications: NotificationPreferences;
  important_senders: string[];
  trusted_organisations: string[];
  ignored_senders: string[];
  ai_provider: string;
  ai_model: string;
  data_retention_days: number;
  privacy_local_ai_preferred: boolean;
  important_only: boolean;
}

export interface UserPreferencesUpdate {
  timezone?: string;
  monitoring_frequency_seconds?: number;
  priority_thresholds?: Record<string, number>;
  notifications?: Partial<NotificationPreferences>;
  important_senders?: string[];
  trusted_organisations?: string[];
  ignored_senders?: string[];
  ai_provider?: string;
  ai_model?: string;
  data_retention_days?: number;
  privacy_local_ai_preferred?: boolean;
  important_only?: boolean;
}

export interface OverviewStats {
  total_emails_monitored: number;
  critical_emails: number;
  high_priority_emails: number;
  pending_actions: number;
  upcoming_deadlines: number;
  overdue_actions: number;
  unresolved_conversations: number;
  accounts_connected: number;
}

export interface ChartPoint {
  name: string;
  value: number;
  [key: string]: string | number;
}

export interface AnalyticsResponse {
  email_volume: ChartPoint[];
  priority_distribution: ChartPoint[];
  actions_by_status: ChartPoint[];
  sender_importance: ChartPoint[];
  category_distribution: ChartPoint[];
  action_completion_trends: ChartPoint[];
}

export interface NotificationItem {
  id: string;
  notification_type: string;
  channel: string;
  delivery_status: string;
  scheduled_at?: string | null;
  sent_at?: string | null;
  payload?: {
    sender?: string;
    subject?: string;
    summary?: string;
    text?: string;
    priority?: number;
    classification?: string;
    dashboard_url?: string;
  } | null;
  created_at: string;
}

export interface PaginatedNotifications {
  items: NotificationItem[];
  total: number;
  page: number;
  page_size: number;
  pages?: number;
}

export interface EmailQueryParams {
  classification?: string;
  min_priority?: number;
  requires_action?: boolean;
  has_upcoming_deadline?: boolean;
  account_id?: string;
  search?: string;
  include_unimportant?: boolean;
  page?: number;
  page_size?: number;
}

export interface ActionQueryParams {
  status?: ActionStatus;
  action_type?: string;
  exclude_action_type?: string;
  min_priority?: number;
  has_deadline?: boolean;
  upcoming_only?: boolean;
  page?: number;
  page_size?: number;
}

export interface ApiErrorBody {
  detail?: string | { msg: string }[];
  message?: string;
}