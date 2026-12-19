"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api, errorMessage } from "@/lib/api";
import { passwordProblems } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Field, PasswordInput } from "@/components/ui/form";
import { Alert, Spinner } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

export default function ResetPage() { return <Suspense fallback={<Spinner />}><Reset /></Suspense>; }

function Reset() {
  const token = useSearchParams().get("token") || "";
  const [pw, setPw] = React.useState("");
  const [pw2, setPw2] = React.useState("");
  const [msg, setMsg] = React.useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = React.useState(false);
  const problems = pw ? passwordProblems(pw) : [];
  return (
    <AuthCard title="Choose a new password">
      {msg?.ok ? (
        <div className="space-y-4"><Alert tone="green">{msg.text}</Alert><Button asChild className="w-full"><Link href="/login">Log in</Link></Button></div>
      ) : (
        <form className="space-y-4" onSubmit={async (e) => {
          e.preventDefault();
          if (problems.length || pw !== pw2) return;
          setBusy(true);
          try { const r = await api.post<{ message: string }>("/auth/reset-password", { token, password: pw, confirm_password: pw2 }); setMsg({ ok: true, text: r.message }); }
          catch (err) { setMsg({ ok: false, text: errorMessage(err) }); } finally { setBusy(false); }
        }}>
          {!token && <Alert tone="red">The reset link is incomplete. Request a new one.</Alert>}
          {msg && !msg.ok && <Alert tone="red">{msg.text}</Alert>}
          <Field label="New password" required htmlFor="pw" error={problems.length ? `Needs ${problems.join(" and ")}` : undefined}><PasswordInput id="pw" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
          <Field label="Confirm new password" required htmlFor="pw2" error={pw2 && pw !== pw2 ? "Passwords do not match" : undefined}><PasswordInput id="pw2" autoComplete="new-password" value={pw2} onChange={(e) => setPw2(e.target.value)} /></Field>
          <Button className="w-full" type="submit" loading={busy} disabled={!token}>Reset password</Button>
        </form>
      )}
    </AuthCard>
  );
}
