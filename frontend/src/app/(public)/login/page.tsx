"use client";
import * as React from "react";
import { Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { Building2, GraduationCap } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { homeFor, useMe, type Me } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Field, Input, PasswordInput } from "@/components/ui/form";
import { Alert, Card, Spinner } from "@/components/ui/misc";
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
  const { data: me } = useMe();
  const [error, setError] = React.useState<string | null>(null);
  const roleParam = sp.get("as");
  const next = sp.get("next");
  const isAdminNext = Boolean(next && next.startsWith("/admin"));

  React.useEffect(() => {
    if (!me) return;
    router.replace(next && next.startsWith("/") && !next.startsWith("//") ? next : homeFor(me));
  }, [me, next, router]);

  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<F>({ resolver: zodResolver(schema) });
  const onSubmit = async (v: F) => {
    setError(null);
    try {
      const me = await api.post<Me>("/auth/login", { ...v, ...(isAdminNext ? {} : { expected_role: roleParam }) });
      qc.setQueryData(["me"], me);
      const actual = me.roles?.includes("provider") ? "provider" : me.roles?.includes("admin") ? "admin" : "student";
      if (!isAdminNext && ((roleParam === "student" && actual !== "student") || (roleParam === "provider" && actual !== "provider"))) {
        setError("Invalid credentials");
        await api.post("/auth/logout").catch(() => undefined);
        qc.setQueryData(["me"], null);
        return;
      }
      router.push(me.must_change_password ? "/change-password" : next && next.startsWith("/") && !next.startsWith("//") ? next : homeFor(me));
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  if (!isAdminNext && roleParam !== "student" && roleParam !== "provider") {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <h1 className="text-center text-2xl font-bold">Log in to SkillBridge</h1>
        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          <Link href="/login?as=student">
            <Card className="h-full p-6 transition hover:border-brand-400 hover:shadow">
              <GraduationCap className="h-8 w-8 text-brand-600" />
              <h2 className="mt-3 text-lg font-semibold">Student or graduate</h2>
              <p className="mt-1 text-sm text-slate-600">Sign in to your student profile, view matched opportunities, and track applications.</p>
            </Card>
          </Link>
          <Link href="/login?as=provider">
            <Card className="h-full p-6 transition hover:border-brand-400 hover:shadow">
              <Building2 className="h-8 w-8 text-brand-600" />
              <h2 className="mt-3 text-lg font-semibold">Organization</h2>
              <p className="mt-1 text-sm text-slate-600">Sign in to your organization dashboard, manage postings, and review candidates.</p>
            </Card>
          </Link>
        </div>
        <p className="mt-6 text-center text-sm text-slate-500">
          New to SkillBridge? <Link href="/register" className="text-brand-700 hover:underline">Create an account</Link>
        </p>
      </div>
    );
  }

  const isProvider = roleParam === "provider";
  const title = isAdminNext ? "Admin log in" : isProvider ? "Organization log in" : "Student & graduate log in";
  const subtitle = isAdminNext
    ? "Sign in to the SkillBridge administration panel"
    : isProvider
      ? "Welcome back — sign in to your organization account"
      : "Welcome back — sign in to your student account";
  const registerHref = isProvider ? "/register/provider" : "/register/student";

  return (
    <AuthCard title={title} subtitle={subtitle}>
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {!isAdminNext && (
          <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1 text-sm">
            <Link
              href="/login?as=student"
              className={`rounded-md py-1.5 text-center font-medium transition ${!isProvider ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}
            >
              Student / Graduate
            </Link>
            <Link
              href="/login?as=provider"
              className={`rounded-md py-1.5 text-center font-medium transition ${isProvider ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}
            >
              Organization
            </Link>
          </div>
        )}
        {error && <Alert tone="red">{error}</Alert>}
        <Field label={isProvider ? "Work email" : "Email"} htmlFor="email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" {...register("email")} aria-invalid={!!errors.email} />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password?.message}>
          <PasswordInput id="password" autoComplete="current-password" {...register("password")} aria-invalid={!!errors.password} />
        </Field>
        <div className="flex justify-end text-sm"><Link href="/forgot-password" className="text-brand-700 hover:underline">Forgot password?</Link></div>
        <Button type="submit" className="w-full" loading={isSubmitting}>Log in</Button>
        {!isAdminNext && (
          <p className="text-center text-sm text-slate-500">
            New to SkillBridge? <Link href={registerHref} className="text-brand-700 hover:underline">Create an account</Link>
          </p>
        )}
      </form>
    </AuthCard>
  );
}
