"use client";
import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { api, ApiError, errorMessage as errorText } from "@/lib/api";
import type { Me } from "@/lib/auth";
import { applyServerErrors } from "@/lib/forms";
import { passwordField } from "@/lib/validation";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, PasswordInput } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";
import { CountrySelect, PhoneInput } from "@/components/ui/country-phone";
import { validatePhoneNumber } from "@/lib/countries";
import { AuthCard } from "@/components/common/auth-card";

const schema = z.object({
  full_name: z.string().min(2, "Enter your full name"),
  email: z.string().email("Enter a valid email"),
  phone: z.string().superRefine((val, ctx) => {
    const err = validatePhoneNumber(val, true);
    if (err) ctx.addIssue({ code: z.ZodIssueCode.custom, message: err });
  }),
  country: z.string().min(2, "Required"),
  location: z.string().min(2, "Required"),
  password: passwordField,
  confirm_password: z.string(),
  accept_terms: z.boolean().refine((v) => v, "You must accept the terms and privacy policy"),
}).refine((v) => v.password === v.confirm_password, { path: ["confirm_password"], message: "Passwords do not match" });
type F = z.infer<typeof schema>;

const FIELDS = ["full_name", "email", "phone", "country", "location", "password", "confirm_password", "accept_terms"];
const RESEND_SECONDS = 60;

export default function RegisterStudent() {
  const router = useRouter();
  const qc = useQueryClient();
  const [error, setError] = React.useState<string | null>(null);
  // Step 1 collects the details and emails a code; step 2 checks the code and creates the account.
  const [pending, setPending] = React.useState<F | null>(null);
  const [code, setCode] = React.useState("");
  const [codeError, setCodeError] = React.useState<string | null>(null);
  const [info, setInfo] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [wait, setWait] = React.useState(0);
  const { register, control, watch, handleSubmit, setError: setFieldError, formState: { errors, isSubmitting } } = useForm<F>({
    resolver: zodResolver(schema), defaultValues: { country: "Nepal", phone: "", accept_terms: false },
  });
  React.useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const sendCode = async (email: string) => {
    const r = await api.post<{ message: string }>("/auth/register/student/send-otp", { email });
    setInfo(r.message);
    setWait(RESEND_SECONDS);
  };
  const onSubmit = async (v: F) => {
    setError(null);
    try {
      await sendCode(v.email);
      setPending(v);
      setCode("");
      setCodeError(null);
    } catch (e) {
      if (e instanceof ApiError && e.code === "otp_cooldown") {
        // A code was sent moments ago: go straight to entering it.
        setPending(v);
        setInfo(e.message);
        setWait(Number((e.details as { retry_after?: number } | undefined)?.retry_after) || RESEND_SECONDS);
        return;
      }
      if (e instanceof ApiError && e.code === "email_taken") { setFieldError("email" as any, { message: e.message }); return; }
      setError(applyServerErrors(e, setFieldError, FIELDS));
    }
  };
  const resend = async () => {
    if (!pending) return;
    setCodeError(null);
    try { await sendCode(pending.email); } catch (e) { setCodeError(errorText(e)); }
  };
  const verify = async (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!pending) return;
    if (!/^\d{6}$/.test(code.trim())) { setCodeError("Enter the 6-digit code from the email"); return; }
    setBusy(true);
    setCodeError(null);
    try {
      const me = await api.post<Me>("/auth/register/student", { ...pending, otp: code.trim() });
      qc.setQueryData(["me"], me);
      router.push("/student?welcome=1");
    } catch (e) {
      if (e instanceof ApiError && e.fieldErrors.some((f) => f.field.split(".").pop() !== "otp")) {
        // A detail was rejected by the server: go back to the form and show it there.
        setPending(null);
        if (e instanceof ApiError && e.code === "email_taken") { setFieldError("email" as any, { message: e.message }); return; }
      setError(applyServerErrors(e, setFieldError, FIELDS));
      } else {
        setCodeError(errorText(e));
      }
    } finally {
      setBusy(false);
    }
  };

  if (pending) {
    return (
      <AuthCard title="Verify your email" subtitle="Your account is created once you enter the code from the email.">
        <form onSubmit={verify} className="space-y-4" noValidate>
          {info && <Alert tone="blue">{info}</Alert>}
          <Field label="Verification code" htmlFor="otp" error={codeError ?? undefined} required>
            <Input id="otp" name="otp" inputMode="numeric" autoComplete="one-time-code" maxLength={6} autoFocus
              value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
              aria-invalid={!!codeError} className="text-center text-xl tracking-[0.5em]" />
          </Field>
          <Button type="submit" className="w-full" loading={busy}>Verify and create account</Button>
          <div className="flex items-center justify-between text-sm">
            <Button type="button" variant="link" onClick={() => { setPending(null); setInfo(null); }}>Change details</Button>
            <Button type="button" variant="link" disabled={wait > 0} onClick={resend}>
              {wait > 0 ? `Resend code in ${wait}s` : "Resend code"}
            </Button>
          </div>
          <p className="text-xs text-slate-500">Check your spam folder if the email does not arrive within a minute.</p>
        </form>
      </AuthCard>
    );
  }
  const f = (name: keyof F, labelText: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Field label={labelText} htmlFor={name} error={errors[name]?.message as string | undefined} required>
      <Input id={name} {...register(name)} aria-invalid={!!errors[name]} {...props} />
    </Field>
  );
  const fp = (name: keyof F, labelText: string, autoComplete: string) => (
    <Field label={labelText} htmlFor={name} error={errors[name]?.message as string | undefined} required>
      <PasswordInput id={name} autoComplete={autoComplete} {...register(name)} aria-invalid={!!errors[name]} />
    </Field>
  );
  return (
    <AuthCard title="Student registration" subtitle="We will email you a 6-digit code to confirm your address before creating your account.">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {f("full_name", "Full name", { autoComplete: "name" })}
        {f("email", "Email", { type: "email", autoComplete: "email" })}
        <Field label="Phone number" htmlFor="phone" error={errors.phone?.message} required>
          <Controller
            name="phone"
            control={control}
            render={({ field }) => (
              <PhoneInput
                id="phone"
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                defaultCountryName={watch("country")}
                aria-invalid={!!errors.phone}
              />
            )}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Country" htmlFor="country" error={errors.country?.message} required>
            <Controller name="country" control={control} render={({ field }) => (
              <CountrySelect id="country" name={field.name} value={field.value} onChange={field.onChange} onBlur={field.onBlur} aria-invalid={!!errors.country} />
            )} />
          </Field>
          {f("location", "City / location")}
        </div>
        {fp("password", "Password", "new-password")}
        {fp("confirm_password", "Confirm password", "new-password")}
        <Field error={errors.accept_terms?.message}>
          <Checkbox {...register("accept_terms")} label={<>I accept the <Link href="/terms" className="text-brand-700 underline" target="_blank">terms of use</Link> and <Link href="/privacy" className="text-brand-700 underline" target="_blank">privacy policy</Link>.</>} />
        </Field>
        {error && <Alert tone="red">{error}</Alert>}
        <Button type="submit" className="w-full" loading={isSubmitting}>Continue</Button>
        <p className="text-center text-sm text-slate-500">Already registered? <Link href="/login?as=student" className="text-brand-700 hover:underline">Log in</Link></p>
      </form>
    </AuthCard>
  );
}
