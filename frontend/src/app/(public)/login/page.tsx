"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "@/lib/api";
import { homeFor, type Me } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";
import { Alert, Spinner } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

const schema = z.object({ email: z.string().email("Enter a valid email"), password: z.string().min(1, "Enter your password") });
type F = z.infer<typeof schema>;

export default function LoginPage() {
  return <Suspense fallback={<Spinner />}><Login /></Suspense>;
}

function Login() {
  const router = useRouter();
  const sp = useSearchParams();
  const qc = useQueryClient();
  const [error, setError] = React.useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<F>({ resolver: zodResolver(schema) });
  const onSubmit = async (v: F) => {
    setError(null);
    try {
      const me = await api.post<Me>("/auth/login", v);
      qc.setQueryData(["me"], me);
      const next = sp.get("next");
      router.push(me.must_change_password ? "/change-password" : next && next.startsWith("/") && !next.startsWith("//") ? next : homeFor(me));
    } catch (e) {
      setError(errorMessage(e));
    }
  };
  return (
    <AuthCard title="Log in" subtitle="Welcome back to SkillBridge">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {error && <Alert tone="red">{error}</Alert>}
        <Field label="Email" htmlFor="email" error={errors.email?.message}><Input id="email" type="email" autoComplete="email" {...register("email")} aria-invalid={!!errors.email} /></Field>
        <Field label="Password" htmlFor="password" error={errors.password?.message}><Input id="password" type="password" autoComplete="current-password" {...register("password")} aria-invalid={!!errors.password} /></Field>
        <div className="flex justify-end text-sm"><Link href="/forgot-password" className="text-brand-700 hover:underline">Forgot password?</Link></div>
        <Button type="submit" className="w-full" loading={isSubmitting}>Log in</Button>
        <p className="text-center text-sm text-slate-500">New to SkillBridge? <Link href="/register" className="text-brand-700 hover:underline">Create an account</Link></p>
      </form>
    </AuthCard>
  );
}
