/**
 * Smoke test: every navigation page of each role renders without a crash, an error panel or an uncaught browser error.
 */
import path from "node:path";
import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { PASSWORD, admin, apiCall, emailLink, login, logout, uniq } from "./helpers";

test.describe.configure({ mode: "serial" });

async function visitAll(page: Page, base: string) {
  await page.goto(base);
  await page.locator(`nav a[href="${base}"]`).first().waitFor();
  const links = await page.locator(`nav a[href^="${base}"]`).evaluateAll((as) => [...new Set(as.map((a) => (a as HTMLAnchorElement).getAttribute("href")!))]);
  expect(links.length).toBeGreaterThan(5);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`${page.url()}: ${e.message}`));
  for (const href of links) {
    await page.goto(href);
    await page.waitForLoadState("networkidle");
    await expect(page.locator("h1").first(), `heading on ${href}`).toBeVisible();
    const errorPanels = await page.locator('[role="alert"].border-red-200').count();
    expect(errorPanels, `error panel on ${href}`).toBe(0);
    await expect(page.getByText("Application error")).toHaveCount(0);
  }
  expect(errors).toEqual([]);
}

test("admin pages render", async ({ page }) => {
  const a = admin();
  await login(page, a.email, a.password);
  await visitAll(page, "/admin");
  await logout(page);
});

test("student pages render", async ({ page }) => {
  const email = uniq("smoke-student");
  const r = await page.request.post("/api/v1/auth/register/student", { data: { full_name: "Smoke Student", email, phone: "+9779800000001", country: "Nepal", location: "Pokhara", password: PASSWORD, confirm_password: PASSWORD, accept_terms: true } });
  expect(r.status()).toBe(201);
  const link = await emailLink(page.request, email, "/verify-email?token=");
  const token = new URL(link).searchParams.get("token");
  expect((await apiCall(page, "POST", "/auth/verify-email", { token })).status).toBe(200);
  await login(page, email, PASSWORD);
  await visitAll(page, "/student");
  await logout(page);
});

test("provider pages render (unverified organization sees explanations, not errors)", async ({ page }) => {
  const email = uniq("smoke-provider");
  const data = { full_name: "Smoke Provider", email, phone: "+9779800000002", password: PASSWORD, confirm_password: PASSWORD, organization_name: `Smoke Org ${Date.now()}`,
    organization_type: "company", official_email: email, description: "Fictional organization used by the smoke test.", address: "Road 2", city: "Butwal", country: "Nepal", accept_terms: true };
  const r = await page.request.post("/api/v1/auth/register/provider", { multipart: {
    data: JSON.stringify(data),
    registration_certificate: { name: "cert.pdf", mimeType: "application/pdf", buffer: readFileSync(path.join(__dirname, "fixtures", "registration-certificate.pdf")) },
  } });
  expect(r.status(), await r.text()).toBe(201);
  const link = await emailLink(page.request, email, "/verify-email?token=");
  expect((await apiCall(page, "POST", "/auth/verify-email", { token: new URL(link).searchParams.get("token") })).status).toBe(200);
  await login(page, email, PASSWORD);
  await visitAll(page, "/provider");
  await logout(page);
});
