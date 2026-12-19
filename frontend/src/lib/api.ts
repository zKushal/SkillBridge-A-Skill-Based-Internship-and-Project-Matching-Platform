/**
 * Typed API client. All requests go to same-origin /api/v1 (proxied to FastAPI).
 * Authentication uses the HttpOnly session cookie; unsafe methods send the CSRF token
 * (double-submit: value of the readable `sb_csrf` cookie in the X-CSRF-Token header).
 */
export const API_BASE = "/api/v1";
const CSRF_COOKIE = "sb_csrf";

export type FieldError = { field: string; message: string };

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
  get fieldErrors(): FieldError[] {
    return Array.isArray(this.details) ? (this.details as FieldError[]).filter((d) => d && typeof d === "object" && "field" in d) : [];
  }
}

export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const m = document.cookie.split("; ").find((c) => c.startsWith(name + "="));
  return m ? decodeURIComponent(m.slice(name.length + 1)) : null;
}

export type Query = Record<string, string | number | boolean | null | undefined | (string | number)[]>;

export function qs(params?: Query): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => sp.append(k, String(x)));
    else sp.append(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

type Opts = { query?: Query; body?: unknown; signal?: AbortSignal; raw?: boolean };

async function request<T>(method: string, path: string, opts: Opts = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (opts.body instanceof FormData) body = opts.body;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = readCookie(CSRF_COOKIE);
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }
  let res: Response;
  const timeout = AbortSignal.timeout(15000);
  const signal = opts.signal ? AbortSignal.any([opts.signal, timeout]) : timeout;
  try {
    res = await fetch(`${API_BASE}${path}${qs(opts.query)}`, {
      method, headers, body, credentials: "same-origin", signal, cache: "no-store",
    });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the SkillBridge server. Check your connection and try again.");
  }
  if (opts.raw) {
    if (!res.ok) throw await toError(res);
    return res as unknown as T;
  }
  if (!res.ok) throw await toError(res);
  if (res.status === 204) return undefined as T;
  const ct = res.headers.get("content-type") || "";
  return (ct.includes("application/json") ? res.json() : res.text()) as Promise<T>;
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const j = await res.json();
    const e = j?.error;
    if (e) return new ApiError(res.status, e.code, e.message, e.details);
    return new ApiError(res.status, "http_error", j?.detail || res.statusText);
  } catch {
    return new ApiError(res.status, "http_error", res.status >= 500 ? "The server had a problem. Please try again." : res.statusText);
  }
}

export const api = {
  get: <T>(path: string, query?: Query, signal?: AbortSignal) => request<T>("GET", path, { query, signal }),
  post: <T>(path: string, body?: unknown, query?: Query) => request<T>("POST", path, { body, query }),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, { body }),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, { body }),
  del: <T>(path: string, body?: unknown) => request<T>("DELETE", path, { body }),
  raw: (method: string, path: string, query?: Query) => request<Response>(method, path, { query, raw: true }),
};

/** "start_year" / "education.0.start_year" -> "Start year". */
export function fieldLabel(field: string): string {
  const name = field.split(".").filter((p) => !/^\d+$/.test(p)).pop() || "";
  const text = name.replace(/_/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/**
 * The server already sends full sentences ("Institution is required."). Older or unexpected
 * messages without an ending get the field name in front so the person knows which box is meant.
 */
export function fieldErrorText(f: FieldError): string {
  if (!f.field || /[.!?/]$/.test(f.message.trim())) return f.message;
  return `${fieldLabel(f.field)}: ${f.message}`;
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) {
    const fe = e.fieldErrors;
    if (fe.length) return Array.from(new Set(fe.map(fieldErrorText))).join(" ");
    return e.message;
  }
  if (e instanceof Error) return e.message;
  return "Something went wrong";
}

export function fileUrl(fileId?: string | null, opts?: { thumb?: boolean; download?: boolean; applicationId?: string }) {
  if (!fileId) return undefined;
  return `${API_BASE}/uploads/${fileId}${qs({ thumb: opts?.thumb || undefined, download: opts?.download || undefined, application_id: opts?.applicationId })}`;
}

export type Paged<T> = { items: T[]; total: number; page: number; page_size: number; [k: string]: unknown };
