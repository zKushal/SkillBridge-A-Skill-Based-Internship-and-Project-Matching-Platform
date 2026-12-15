import { execSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { writeFileSync } from "node:fs";
import path from "node:path";

/**
 * Provides an administrator for the admin workflows without any hard-coded credentials:
 *  - If E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD are set, they are used as-is.
 *  - Otherwise a throwaway admin with a random password is created through the official CLI.
 *    E2E_ADMIN_CMD is the command prefix that runs `python -m app.cli` (default for Docker Compose below).
 */
export default async function globalSetup() {
  let email = process.env.E2E_ADMIN_EMAIL;
  let password = process.env.E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    email = `e2e-admin-${Date.now()}@example.com`;
    password = `E2e-${randomBytes(12).toString("hex")}!`;
    const cmd = process.env.E2E_ADMIN_CMD || "docker compose exec -T backend python -m app.cli";
    execSync(`${cmd} create-admin --email ${email} --name "E2E Administrator" --password-stdin`, {
      input: password + "\n", stdio: ["pipe", "inherit", "inherit"], cwd: path.resolve(__dirname, "..", ".."),
    });
  }
  writeFileSync(path.join(__dirname, ".admin.json"), JSON.stringify({ email, password }), { mode: 0o600 });
}
