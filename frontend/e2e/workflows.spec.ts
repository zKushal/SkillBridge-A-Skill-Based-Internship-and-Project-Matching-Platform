/**
 * Acceptance workflows A–G, run in order against a live stack with real email delivery to Mailpit.
 * All people and organizations created here are fictional (example.com addresses).
 */
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { PASSWORD, admin, apiCall, emailCode, emailLink, login, logout, uniq } from "./helpers";

test.describe.configure({ mode: "serial" });

const run = Date.now().toString(36);
const student = { name: `Asha Test ${run}`, email: uniq("student") };
const provider = { name: `Ravi Recruiter ${run}`, email: uniq("provider") };
const orgName = `Fictional Labs ${run}`;
const oppTitle = `Junior React Developer Intern ${run}`;
let orgId = "";
let oppId = "";

async function fill(page: Page, labelText: string | RegExp, value: string) {
  await page.getByLabel(labelText).first().fill(value);
}

test("A. Student verifies email with a Mailpit code, registers and adds skills (aliases are normalized)", async ({ page }) => {
  await page.goto("/register/student");
  await fill(page, /^Full name/, student.name);
  await fill(page, /^Email/, student.email);
  await fill(page, /^Phone number/, "+9779800000000");
  await fill(page, /^Country/, "Nepal");
  await fill(page, /^City \/ location/, "Kathmandu");
  await fill(page, /^Password/, PASSWORD);
  await fill(page, /^Confirm password/, PASSWORD);
  await page.getByLabel(/I accept the/).check();
  await page.getByRole("button", { name: /email me a code/i }).click();

  // The account is not created until the emailed code is entered
  await expect(page.getByText(/Verify your email/).first()).toBeVisible();
  const code = await emailCode(page.request, student.email);
  await page.getByLabel(/^Verification code/).fill(code === "000000" ? "111111" : "000000");
  await page.getByRole("button", { name: "Verify and create account" }).click();
  await expect(page.getByText(/Incorrect code/).first()).toBeVisible();
  await page.getByLabel(/^Verification code/).fill(code);
  await page.getByRole("button", { name: "Verify and create account" }).click();
  await page.waitForURL((u) => u.pathname === "/student");

  // The address was proven by the code, so protected features work straight away
  const allowed = await apiCall(page, "GET", "/recommendations");
  expect(allowed.status).toBe(200);
  const me = await apiCall(page, "GET", "/auth/me");
  expect(me.body.email_verified).toBe(true);

  await login(page, student.email, PASSWORD);
  await page.goto("/student/skills");
  for (const [skill, level] of [["React.js", "intermediate"], ["JS", "advanced"], ["HTML", "advanced"], ["git", "intermediate"]]) {
    await page.getByLabel("Skill", { exact: true }).fill(skill);
    await page.getByLabel("Proficiency", { exact: true }).selectOption(level);
    await page.getByRole("button", { name: "Add skill" }).click();
    await expect(page.getByText(/^Added /)).toBeVisible();
  }
  await expect(page.getByText("JavaScript").first()).toBeVisible(); // "JS" normalized
  await expect(page.getByText("React").first()).toBeVisible();      // "React.js" normalized
  // Duplicate entry is rejected with a clear message
  await page.getByLabel("Skill", { exact: true }).fill("javascript");
  await page.getByRole("button", { name: "Add skill" }).click();
  await expect(page.getByText(/already in your profile/)).toBeVisible();
  await logout(page);
});

test("B. Provider registers an organization with a private document and submits verification", async ({ page }) => {
  await page.goto("/register/provider");
  await fill(page, /^Full name/, provider.name);
  await fill(page, /^Job title/, "HR Manager");
  await fill(page, /^Work email/, provider.email);
  await fill(page, /^Phone/, "+9779811111111");
  await fill(page, /^Password/, PASSWORD);
  await fill(page, /^Confirm password/, PASSWORD);
  await fill(page, /^Organization name/, orgName);
  await page.getByLabel(/^Organization type/).selectOption("company");
  await fill(page, /^Website/, "https://fictional-labs.example.com");
  await fill(page, /^Official email/, provider.email);
  await page.getByLabel(/^Description/).fill("A fictional software company created by automated acceptance tests.");
  await fill(page, /^Address/, "Test Street 1");
  await fill(page, /^City/, "Lalitpur");
  await fill(page, /^Country/, "Nepal");
  await page.getByLabel(/Registration certificate/).setInputFiles(path.join(__dirname, "fixtures", "registration-certificate.pdf"));
  await page.getByLabel(/I accept the/).check();
  await page.getByRole("button", { name: "Register organization" }).click();
  await page.waitForURL((u) => u.pathname === "/provider/verification");

  const link = await emailLink(page.request, provider.email, "/verify-email?token=");
  await page.goto(link.replace(/^https?:\/\/[^/]+/, ""));
  await expect(page.getByText(/verified/i).first()).toBeVisible();
  await login(page, provider.email, PASSWORD);
  const mine = await apiCall(page, "GET", "/organizations/mine");
  orgId = mine.body[0].organization.id;
  expect(mine.body[0].role).toBe("owner");

  // Documents are private: anonymous requests cannot list or fetch them
  const docs = await apiCall(page, "GET", `/organizations/${orgId}/documents`);
  const fileId = docs.body[0].file_id;
  const anon = await page.context().browser()!.newContext({ baseURL: test.info().project.use.baseURL });
  expect((await anon.request.get(`/api/v1/uploads/${fileId}`)).status()).toBeGreaterThanOrEqual(401);
  await anon.close();


  // Not verified yet: an opportunity can be drafted but not published
  const draft = await apiCall(page, "POST", `/organizations/${orgId}/opportunities`, {
    title: oppTitle, opportunity_type: "internship", short_description: "Build React interfaces with a friendly team.",
    description: "You will build and test React components, review pull requests and learn modern frontend practices in a fictional team.",
    experience_level: "entry", compensation: "paid", compensation_min: 15000, compensation_max: 20000, currency: "NPR", pay_frequency: "monthly",
    work_arrangement: "hybrid", city: "Lalitpur", country: "Nepal", application_deadline: new Date(Date.now() + 30 * 864e5).toISOString(),
    skills: [{ name: "React", kind: "required", importance: 5, min_proficiency: "intermediate" }, { name: "JavaScript", kind: "required", importance: 4 },
      { name: "TypeScript", kind: "required", importance: 3 }, { name: "Git", kind: "preferred", importance: 2 }],
  });
  expect(draft.status).toBe(201);
  oppId = draft.body.id;
  const early = await apiCall(page, "POST", `/organizations/${orgId}/opportunities/${oppId}/publish`);
  expect(early.status).toBe(403);

  await page.goto("/provider/verification");
  await page.getByRole("button", { name: "Submit for verification" }).click();
  await expect(page.getByText(/under review/i).first()).toBeVisible();
  await logout(page);
});

test("C. Admin reviews the documents and approves the organization (audit-logged)", async ({ page }) => {
  const a = admin();
  await login(page, a.email, a.password);
  await page.goto("/admin/verification");
  await page.getByRole("link", { name: orgName }).click();
  await expect(page.getByText(/Email verification alone does not prove/)).toBeVisible();
  await page.getByRole("button", { name: "Approve verification" }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: "Approve verification" }).click();
  await expect(page.getByText("verified", { exact: true }).first()).toBeVisible();
  const logs = await apiCall(page, "GET", `/admin/audit-logs?action=admin.organization.approve`);
  expect(logs.body.items.some((l: { entity_id: string }) => l.entity_id === orgId)).toBeTruthy();
  await logout(page);
});

test("D. Verified provider publishes; the student gets an explainable recommendation", async ({ page }) => {
  await login(page, provider.email, PASSWORD);
  await page.goto(`/provider/opportunities/${oppId}`);
  await page.getByRole("button", { name: "Publish" }).click();
  await expect(page.getByText("published", { exact: true }).first()).toBeVisible();
  await logout(page);

  await login(page, student.email, PASSWORD);
  await expect.poll(async () => {
    const r = await apiCall(page, "GET", "/recommendations");
    return (r.body?.items || []).some((o: { id: string }) => o.id === oppId);
  }, { timeout: 60_000, intervals: [2000] }).toBeTruthy();
  await page.goto(`/student/recommendations/${oppId}`);
  await expect(page.getByText("Compatibility score")).toBeVisible();
  await expect(page.getByText("TypeScript").first()).toBeVisible(); // a missing required skill is explained
  const detail = await apiCall(page, "GET", `/matching/opportunities/${oppId}`);
  expect(detail.status).toBe(200);
  // Reproducible: recalculating gives the same score
  const again = await apiCall(page, "GET", `/matching/opportunities/${oppId}`);
  expect(again.body.total_score).toBe(detail.body.total_score);
  expect(detail.body.reproducible).toBe(true);
  await logout(page);
});

test("E. Student applies; provider shortlists and schedules an interview; student sees both", async ({ page }) => {
  await login(page, student.email, PASSWORD);
  await page.goto(`/opportunities/${oppId}`);
  await page.getByRole("button", { name: "Apply now" }).click();
  await page.getByLabel("Cover letter (optional)").fill("I enjoy building accessible React interfaces.");
  await page.getByLabel(/I confirm that the information/).check();
  await page.getByRole("button", { name: "Submit application" }).click();
  await expect(page).toHaveURL(/\/student\/applications\//);
  // Applying twice is rejected
  const dup = await apiCall(page, "POST", `/applications/opportunities/${oppId}`, { confirm: true });
  expect(dup.status).toBe(409);
  await logout(page);

  await login(page, provider.email, PASSWORD);
  await page.goto("/provider/applications");
  await page.getByRole("link", { name: student.name }).click();
  await page.getByRole("button", { name: "Shortlisted" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Confirm" }).click();
  await expect(page.getByText("shortlisted", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Schedule interview" }).click();
  const dlg = page.getByRole("dialog");
  await dlg.getByLabel("Title").fill("First technical interview");
  const when = new Date(Date.now() + 3 * 864e5);
  when.setHours(10, 30, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  await dlg.getByLabel(/Date and time/).fill(`${when.getFullYear()}-${pad(when.getMonth() + 1)}-${pad(when.getDate())}T10:30`);
  await dlg.getByLabel("Meeting link").fill("https://meet.example.com/fictional");
  await dlg.getByRole("button", { name: "Schedule" }).click();
  await expect(page.getByText("First technical interview").first()).toBeVisible();
  await logout(page);

  await login(page, student.email, PASSWORD);
  await page.goto("/student/interviews");
  await expect(page.getByText("First technical interview")).toBeVisible();
  await page.goto("/student/applications");
  await expect(page.getByText("interview scheduled", { exact: true }).first()).toBeVisible();
  await expect.poll(async () => (await emailLink(page.request, student.email, "/student/interviews").catch(() => "")) !== "", { timeout: 60_000 }).toBeTruthy();
  await logout(page);
});

test("F. Provider and student exchange messages; a student cannot read another organization's data", async ({ page }) => {
  await login(page, provider.email, PASSWORD);
  await page.goto("/provider/messages");
  await page.getByRole("button", { name: "New message" }).click();
  const dlg = page.getByRole("dialog");
  await dlg.getByLabel("Candidate").selectOption({ label: `${student.name} — ${oppTitle}` });
  await dlg.getByLabel("Message").fill("Hello! Please bring a short demo of a React project.");
  await dlg.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Please bring a short demo").first()).toBeVisible();
  await logout(page);

  await login(page, student.email, PASSWORD);
  await page.goto("/student/messages");
  await page.getByText(orgName).first().click();
  await expect(page.getByText("Please bring a short demo").first()).toBeVisible();
  await page.getByPlaceholder(/message/i).fill("Thank you, I will.");
  await page.getByRole("button", { name: /send/i }).click();
  await expect(page.getByText("Thank you, I will.").first()).toBeVisible();

  // Ownership checks: the student cannot read the organization's private endpoints
  expect((await apiCall(page, "GET", `/organizations/${orgId}/applications`)).status).toBeGreaterThanOrEqual(403);
  expect((await apiCall(page, "GET", `/organizations/${orgId}/documents`)).status).toBeGreaterThanOrEqual(403);
  await logout(page);
});

test("G. Role protection and admin suspension revoke access", async ({ page }) => {
  await login(page, student.email, PASSWORD);
  await page.goto("/admin");
  await page.waitForURL((u) => u.pathname === "/student");
  expect((await apiCall(page, "GET", "/admin/stats")).status).toBe(403);
  // Role supplied by the client is ignored
  const prof = await apiCall(page, "GET", "/student-profiles/me");
  const me = await apiCall(page, "PUT", "/student-profiles/me", { ...prof.body, roles: ["admin"], role: "admin" });
  expect([200, 422]).toContain(me.status);
  expect((await apiCall(page, "GET", "/admin/stats")).status).toBe(403);
  const studentCtxCookies = await page.context().cookies();

  await page.context().clearCookies();
  const a = admin();
  await login(page, a.email, a.password);
  await page.goto("/admin/users");
  await page.getByLabel("Search users").fill(student.email);
  await page.getByRole("link", { name: student.name }).click();
  await page.getByRole("button", { name: "Suspend" }).click();
  await page.getByRole("dialog").getByRole("textbox").first().fill("Fictional suspension by automated acceptance test");
  await page.getByRole("dialog").getByRole("button", { name: "Suspend" }).click();
  await expect(page.getByText("suspended", { exact: true }).first()).toBeVisible();
  await logout(page);

  // The student's old session no longer works and a new login is refused
  await page.context().addCookies(studentCtxCookies);
  expect((await apiCall(page, "GET", "/auth/me")).status).toBe(401);
  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByLabel("Email").fill(student.email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByText(/suspended/i).first()).toBeVisible();
});
