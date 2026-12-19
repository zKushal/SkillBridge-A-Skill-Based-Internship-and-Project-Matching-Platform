"use client";
import * as React from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "@/lib/api";
import { homeFor, useMe, type Me } from "@/lib/auth";
import { passwordProblems } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/form";
import { Alert, Spinner } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

export default function ChangePassword() {
  const { data: me, isLoading } = useMe();
  const router = useRouter();
  const qc = useQueryClient();
  const [cur, setCur] = React.useState("");
  const [pw, setPw] = React.useState("");
  const [pw2, setPw2] = React.useState("");
  const [err, setErr] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  if (isLoading) return <Spinner />;
  if (!me) { router.replace("/login"); return null; }
  const problems = pw ? passwordProblems(pw) : [];
  return (
    <AuthCard title="Change your password" subtitle={me.must_change_password ? "For security, you must set a new password before continuing." : undefined}>
      <form className="space-y-4" onSubmit={async (e) => {
        e.preventDefault(); setErr(null);
        if (problems.length || pw !== pw2) return;
        setBusy(true);
        try {
          await api.post("/auth/change-password", { current_password: cur, password: pw, confirm_password: pw2 });
          const fresh = await api.get<Me>("/auth/me");
          qc.setQueryData(["me"], fresh);
          router.push(homeFor(fresh));
        } catch (x) { setErr(errorMessage(x)); } finally { setBusy(false); }
      }}>
        {err && <Alert tone="red">{err}</Alert>}
        <Field label="Current password" required htmlFor="cur"><PasswordInput id="cur" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} /></Field>
        <Field label="New password" required htmlFor="pw" error={problems.length ? `Needs ${problems.join(" and ")}` : undefined}><PasswordInput id="pw" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
        <Field label="Confirm new password" required htmlFor="pw2" error={pw2 && pw !== pw2 ? "Passwords do not match" : undefined}><PasswordInput id="pw2" autoComplete="new-password" value={pw2} onChange={(e) => setPw2(e.target.value)} /></Field>
        <Button className="w-full" type="submit" loading={busy}>Update password</Button>
      </form>
    </AuthCard>
  );
}
