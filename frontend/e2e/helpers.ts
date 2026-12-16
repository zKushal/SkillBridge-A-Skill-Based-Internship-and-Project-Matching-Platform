import { expect, type APIRequestContext, type BrowserContext, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";

export const MAILPIT = process.env.MAILPIT_URL || "http://localhost:8025";
export const PASSWORD = "Fictional-Pass-2026!";
export const admin = () => JSON.parse(readFileSync(path.join(__dirname, ".admin.json"), "utf8")) as { email: string; password: string };
export const uniq = (prefix: string) => `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1e4)}@example.com`;

/** Waits for an email to `to` in Mailpit and returns the first link containing `pathPart`. */
export async function emailLink(request: APIRequestContext, to: string, pathPart: string, timeoutMs = 60_000): Promise<string> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const r = await request.get(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}"`)}`);
    if (r.ok()) {
      const j = await r.json();
      for (const m of j.messages || []) {
        const full = await (await request.get(`${MAILPIT}/api/v1/message/${m.ID}`)).json();
        const match = String(full.Text || full.HTML || "").match(new RegExp(`https?://[^\\s"<>]*${pathPart.replace(/[/?]/g, "\\$&")}[^\\s"<>]*`));
        if (match) return match[0].replace(/&amp;/g, "&");
      }
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
  throw new Error(`No email to ${to} containing ${pathPart}`);
}

/** Waits for the newest registration code email to `to` in Mailpit and returns the 6-digit code. */
export async function emailCode(request: APIRequestContext, to: string, timeoutMs = 60_000): Promise<string> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const r = await request.get(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}" subject:"verification code"`)}`);
    if (r.ok()) {
      const first = ((await r.json()).messages || [])[0];  // Mailpit lists newest first
      if (first) {
        const full = await (await request.get(`${MAILPIT}/api/v1/message/${first.ID}`)).json();
        const match = String(full.Text || "").match(/^\s+(\d{6})\s*$/m);
        if (match) return match[1];
      }
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
  throw new Error(`No verification code email to ${to}`);
}

/** Registers a student through the API: request a code, read it from Mailpit, register with it. */
export async function registerStudentApi(request: APIRequestContext, data: Record<string, unknown> & { email: string }) {
  const sent = await request.post("/api/v1/auth/register/student/send-otp", { data: { email: data.email } });
  expect(sent.status(), await sent.text()).toBe(200);
  const otp = await emailCode(request, data.email);
  return request.post("/api/v1/auth/register/student", { data: { ...data, otp } });
}

/** Counts emails to an address whose subject contains `subject`. */
export async function emailCount(request: APIRequestContext, to: string, subject: string): Promise<number> {
  const r = await request.get(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}" subject:"${subject}"`)}`);
  return r.ok() ? ((await r.json()).messages_count ?? (await r.json()).messages?.length ?? 0) : 0;
}

async function csrf(context: BrowserContext) {
  return (await context.cookies()).find((c) => c.name === "sb_csrf")?.value || "";
}

/** Calls the API with the page's session cookie and CSRF token (same as the frontend does). */
export async function apiCall(page: Page, method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE", url: string, data?: unknown) {
  const headers: Record<string, string> = method === "GET" ? {} : { "X-CSRF-Token": await csrf(page.context()) };
  const res = await page.request.fetch(`/api/v1${url}`, { method, headers, data });
  return { status: res.status(), body: await res.json().catch(() => null) };
}

export async function login(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page).not.toHaveURL(/\/login/);
}

export async function logout(page: Page) {
  await apiCall(page, "POST", "/auth/logout");
  await page.context().clearCookies();
}
