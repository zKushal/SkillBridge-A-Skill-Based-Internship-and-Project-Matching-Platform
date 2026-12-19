"use client";
import * as React from "react";
import Link from "next/link";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

export default function ForgotPassword() {
  const [email, setEmail] = React.useState("");
  const [msg, setMsg] = React.useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = React.useState(false);
  return (
    <AuthCard title="Reset your password" subtitle="Enter your account email and we will send a reset link.">
      <form className="space-y-4" onSubmit={async (e) => {
        e.preventDefault(); setBusy(true);
        try { const r = await api.post<{ message: string }>("/auth/forgot-password", { email }); setMsg({ ok: true, text: r.message }); }
        catch (err) { setMsg({ ok: false, text: errorMessage(err) }); } finally { setBusy(false); }
      }}>
        {msg && <Alert tone={msg.ok ? "green" : "red"}>{msg.text}</Alert>}
        <Field label="Email" required htmlFor="email"><Input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Button className="w-full" type="submit" loading={busy}>Send reset link</Button>
        <p className="text-center text-sm"><Link href="/login" className="text-brand-700 hover:underline">Back to log in</Link></p>
      </form>
    </AuthCard>
  );
}
