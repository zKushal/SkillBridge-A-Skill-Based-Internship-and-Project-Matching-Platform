"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { label, passwordProblems } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/form";
import { Alert, ErrorState, Spinner } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

export default function InvitePage() { return <Suspense fallback={<Spinner />}><Invite /></Suspense>; }

function Invite() {
  const token = useSearchParams().get("token") || "";
  const router = useRouter();
  const qc = useQueryClient();
  const { data: me } = useMe();
  const inv = useQuery({ queryKey: ["invite", token], queryFn: () => api.get<{ email: string; organization: string; role: string; has_account: boolean }>("/organization-invites/lookup", { token }), enabled: !!token });
  const [name, setName] = React.useState("");
  const [pw, setPw] = React.useState("");
  const [pw2, setPw2] = React.useState("");
  const [err, setErr] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  if (!token) return <AuthCard title="Invitation"><Alert tone="red">The invitation link is incomplete.</Alert></AuthCard>;
  if (inv.isLoading) return <Spinner />;
  if (inv.error) return <AuthCard title="Invitation"><ErrorState error={inv.error} /></AuthCard>;
  const d = inv.data!;
  const done = async () => { await qc.invalidateQueries({ queryKey: ["me"] }); router.push("/provider"); };
  return (
    <AuthCard title={`Join ${d.organization}`} subtitle={`You were invited as ${label(d.role)} (${d.email}).`}>
      {err && <Alert tone="red" className="mb-4">{err}</Alert>}
      {me ? (
        me.email === d.email ? (
          <Button className="w-full" loading={busy} onClick={async () => {
            setBusy(true); setErr(null);
            try { await api.post("/organization-invites/accept", { token }); await done(); } catch (e) { setErr(errorMessage(e)); } finally { setBusy(false); }
          }}>Accept invitation</Button>
        ) : <Alert tone="amber">You are logged in as {me.email}. Log out and log in as {d.email} to accept.</Alert>
      ) : d.has_account ? (
        <Button asChild className="w-full"><Link href={`/login?next=${encodeURIComponent(`/invite?token=${token}`)}`}>Log in to accept</Link></Button>
      ) : (
        <form className="space-y-4" onSubmit={async (e) => {
          e.preventDefault(); setErr(null);
          if (passwordProblems(pw).length || pw !== pw2) { setErr("Check the password requirements"); return; }
          setBusy(true);
          try { await api.post("/organization-invites/register", { token, full_name: name, password: pw, confirm_password: pw2 }); await done(); }
          catch (x) { setErr(errorMessage(x)); } finally { setBusy(false); }
        }}>
          <Field label="Full name" required htmlFor="n"><Input id="n" value={name} onChange={(e) => setName(e.target.value)} required minLength={2} /></Field>
          <Field label="Password" required htmlFor="p" hint="At least 10 characters with 3 of: lowercase, uppercase, digit, symbol"><PasswordInput id="p" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
          <Field label="Confirm password" required htmlFor="p2"><PasswordInput id="p2" value={pw2} onChange={(e) => setPw2(e.target.value)} /></Field>
          <Button className="w-full" type="submit" loading={busy}>Create account and join</Button>
        </form>
      )}
    </AuthCard>
  );
}
