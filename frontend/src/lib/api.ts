// Typed fetch wrapper for the FastAPI backend. All calls send credentials
// (the httpOnly session cookie) - see backend/app/main.py CORS config.
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, body.detail ?? res.statusText);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export interface Me {
  id: string;
  email: string;
  name: string | null;
  picture_url: string | null;
  timezone: string;
}

export interface Platform {
  id: string;
  key: string;
  name: string;
  is_active: boolean;
}

export interface UserPlatform {
  platform: Platform;
  enabled: boolean;
}

export interface Contest {
  id: string;
  platform_id: string;
  external_id: string;
  name: string;
  url: string | null;
  start_time: string;
  end_time: string;
  duration_seconds: number;
  status: string;
  contest_type: string;
}

export interface UserSettings {
  target_calendar_id: string;
  target_calendar_name: string | null;
  event_color_id: string | null;
  reminder_minutes: number[];
  contest_types_enabled: string[];
  auto_sync_enabled: boolean;
  sync_only_future: boolean;
  min_duration_minutes: number;
  prep_block_minutes: number | null;
  review_block_minutes: number | null;
}

export interface GoogleCalendarListItem {
  id: string;
  summary: string;
  primary: boolean;
}

export interface CalendarEventItem {
  id: string;
  contest: Contest;
  google_event_id: string | null;
  calendar_id: string;
  event_type: "contest" | "prep" | "review";
  status: "active" | "cancelled" | "error";
  error_message: string | null;
}

export const api = {
  googleLoginUrl: () => `${API_BASE_URL}/api/v1/auth/google/login`,
  me: () => request<Me>("/api/v1/auth/me"),
  logout: () => request<{ detail: string }>("/api/v1/auth/logout", { method: "POST" }),

  platforms: () => request<Platform[]>("/api/v1/platforms"),
  myPlatforms: () => request<UserPlatform[]>("/api/v1/platforms/me"),
  updateMyPlatforms: (platforms: Record<string, boolean>) =>
    request<UserPlatform[]>("/api/v1/platforms/me", {
      method: "PUT",
      body: JSON.stringify({ platforms }),
    }),

  previewContests: (platform_keys: string[]) =>
    request<{ contests: Contest[] }>("/api/v1/contests/preview", {
      method: "POST",
      body: JSON.stringify({ platform_keys }),
    }),
  listContests: (upcomingOnly = true) =>
    request<Contest[]>(`/api/v1/contests?upcoming_only=${upcomingOnly}`),

  getSettings: () => request<UserSettings>("/api/v1/settings"),
  updateSettings: (payload: Partial<UserSettings>) =>
    request<UserSettings>("/api/v1/settings", { method: "PUT", body: JSON.stringify(payload) }),

  listGoogleCalendars: () => request<GoogleCalendarListItem[]>("/api/v1/calendar/list"),
  listCalendarEvents: () => request<CalendarEventItem[]>("/api/v1/calendar/events"),
  deleteCalendarEvent: (id: string) =>
    request<{ detail: string }>(`/api/v1/calendar/events/${id}`, { method: "DELETE" }),

  triggerSync: () => request<{ task_id: string }>("/api/v1/sync/run", { method: "POST" }),
  syncStatus: (taskId: string) => request<{ task_id: string; state: string; result: unknown }>(
    `/api/v1/sync/status/${taskId}`
  ),
};
