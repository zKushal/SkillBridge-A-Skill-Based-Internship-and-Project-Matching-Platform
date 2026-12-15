"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Alert, Spinner } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

export default function VerifyPage() { return <Suspense fallback={<Spinner />}><Verify /></Suspense>; }

function Verify() {
  const token = useSearchParams().get("token");
  const qc = useQueryClient();
  const [state, setState] = React.useState<{ ok?: boolean; msg?: string }>({});
  const started = React.useRef(false);
  React.useEffect(() => {
    if (!token || started.current) return;
    started.current = true;
    api.post<{ message: string }>("/auth/verify-email", { token })
      .then((r) => { setState({ ok: true, msg: r.message }); qc.invalidateQueries({ queryKey: ["me"] }); })
      .catch((e) => setState({ ok: false, msg: errorMessage(e) }));
  }, [token, qc]);
  return (
    <AuthCard title="Email verification">
      {!token ? <Alert tone="red">This link is missing its token. Open the link from your email again.</Alert>
        : state.ok === undefined ? <Spinner label="Verifying…" />
        : state.ok ? <div className="space-y-4"><Alert tone="green">{state.msg}</Alert><Button asChild className="w-full"><Link href="/login">Continue</Link></Button></div>
        : <div className="space-y-4"><Alert tone="red">{state.msg}</Alert><p className="text-sm text-slate-600">Log in and use “Resend email” on your dashboard to get a new link.</p><Button asChild variant="outline" className="w-full"><Link href="/login">Log in</Link></Button></div>}
    </AuthCard>
  );
}
