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
import { ORG_TYPES } from "@/lib/types";
import { label } from "@/lib/utils";
import { optionalUrl, passwordField } from "@/lib/validation";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, PasswordInput, Select, Textarea } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";
import { CountrySelect, PhoneInput } from "@/components/ui/country-phone";
import { validatePhoneNumber } from "@/lib/countries";
import { AuthCard } from "@/components/common/auth-card";

const MAX_DOC = 10 * 1024 * 1024;
const MAX_IMG = 5 * 1024 * 1024;
const schema = z.object({
  full_name: z.string().min(2, "Required"),
  email: z.string().email("Enter a valid email"),
  phone: z.string().superRefine((val, ctx) => {
    const err = validatePhoneNumber(val, true);
    if (err) ctx.addIssue({ code: z.ZodIssueCode.custom, message: err });
  }),
  job_title: z.string().max(120).optional(),
  password: passwordField,
  confirm_password: z.string(),
  organization_name: z.string().min(2, "Required"),
  organization_type: z.string().min(1, "Required"),
  registration_number: z.string().max(100).optional(),
  pan_vat_number: z.string().max(100).optional(),
  website: optionalUrl,
  established_date: z.string().optional().refine((v) => !v || v <= new Date().toISOString().slice(0, 10), "Established date cannot be in the future"),
  industry: z.string().max(120).optional(),
  description: z.string().min(20, "Describe the organization in at least 20 characters"),
  official_email: z.string().email("Enter a valid email").or(z.literal("")).optional(),
  official_phone: z.string().superRefine((val, ctx) => {
    const err = validatePhoneNumber(val, false);
    if (err) ctx.addIssue({ code: z.ZodIssueCode.custom, message: err });
  }).optional(),
  address: z.string().min(2, "Required"),
  city: z.string().min(2, "Required"),
  province: z.string().optional(),
  country: z.string().min(2, "Required"),
  postal_code: z.string().max(20).optional(),
  accept_terms: z.boolean().refine((v) => v, "You must accept the terms and privacy policy"),
}).refine((v) => v.password === v.confirm_password, { path: ["confirm_password"], message: "Passwords do not match" });
type F = z.infer<typeof schema>;
const KEYS = ["full_name", "email", "phone", "job_title", "password", "confirm_password", "organization_name", "organization_type", "registration_number", "pan_vat_number", "website", "established_date", "industry", "description", "official_email", "official_phone", "address", "city", "province", "country", "postal_code", "accept_terms"];

function checkFile(f: File | undefined, types: string[], max: number): string | null {
  if (!f) return null;
  const ext = f.name.split(".").pop()?.toLowerCase() || "";
  if (!types.includes(ext)) return `Allowed types: ${types.join(", ").toUpperCase()}`;
  if (f.size > max) return `File is larger than ${Math.round(max / 1024 / 1024)} MB`;
  return null;
}

export default function RegisterProvider() {
  const router = useRouter();
  const qc = useQueryClient();
  const [error, setError] = React.useState<string | null>(null);
  const [cert, setCert] = React.useState<File>();
  const [logo, setLogo] = React.useState<File>();
  const [docs, setDocs] = React.useState<File[]>([]);
  const [fileErr, setFileErr] = React.useState<Record<string, string | null>>({});
  const [pending, setPending] = React.useState<F | null>(null);
  const [otp, setOtp] = React.useState("");
  const [otpError, setOtpError] = React.useState<string | null>(null);
  const [otpInfo, setOtpInfo] = React.useState<string | null>(null);
  const [otpBusy, setOtpBusy] = React.useState(false);
  const [wait, setWait] = React.useState(0);
  const { register, control, watch, handleSubmit, setError: setFieldError, formState: { errors, isSubmitting } } = useForm<F>({
    resolver: zodResolver(schema), defaultValues: { organization_type: "company", country: "Nepal", accept_terms: false },
  });
  React.useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const sendCode = async (email: string) => {
    await api.post("/auth/register/provider/send-otp", { email });
    setOtpInfo(null);
    setWait(60);
  };

  const onSubmit = async (v: F) => {
    setError(null);
    const fe = {
      cert: cert ? checkFile(cert, ["pdf", "jpg", "jpeg", "png"], MAX_DOC) : "The registration certificate is required",
      logo: checkFile(logo, ["jpg", "jpeg", "png"], MAX_IMG),
      docs: docs.length > 5 ? "At most 5 supporting documents" : docs.map((d) => checkFile(d, ["pdf", "jpg", "jpeg", "png"], MAX_DOC)).find(Boolean) || null,
    };
    setFileErr(fe);
    if (fe.cert || fe.logo || fe.docs) return;
    try {
      await sendCode(v.email);
      setPending(v);
      setOtp("");
      setOtpError(null);
    } catch (e) {
      if (e instanceof ApiError && e.code === "otp_cooldown") {
        setPending(v);
        setOtpInfo(e.message);
        setWait(Number((e.details as { retry_after?: number } | undefined)?.retry_after) || 60);
        return;
      }
      if (e instanceof ApiError && e.code === "email_taken") { setFieldError("email" as any, { message: e.message }); return; }
      setError(applyServerErrors(e, setFieldError, KEYS));
    }
  };

  const verify = async (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!pending) return;
    if (!/^\d{6}$/.test(otp.trim())) { setOtpError("Enter the 6-digit code from the email"); return; }
    setOtpBusy(true);
    setOtpError(null);
    const clean = Object.fromEntries(Object.entries(pending).filter(([, x]) => x !== "" && x !== undefined));
    clean.otp = otp.trim();
    const fd = new FormData();
    fd.append("data", JSON.stringify(clean));
    fd.append("registration_certificate", cert!);
    if (logo) fd.append("logo", logo);
    docs.forEach((d) => fd.append("supporting_documents", d));
    try {
      const me = await api.post<Me>("/auth/register/provider", fd);
      qc.setQueryData(["me"], me);
      router.push("/provider/verification?welcome=1");
    } catch (e) {
      if (e instanceof ApiError && e.fieldErrors.some((f) => f.field.split(".").pop() !== "otp")) {
        setPending(null);
        if (e.code === "email_taken") { setFieldError("email" as any, { message: e.message }); return; }
        setError(applyServerErrors(e, setFieldError, KEYS));
      } else {
        setOtpError(errorText(e));
      }
    } finally {
      setOtpBusy(false);
    }
  };

  const resend = async () => {
    if (!pending) return;
    setOtpError(null);
    try { await sendCode(pending.email); } catch (e) { setOtpError(errorText(e)); }
  };

  const f = (name: keyof F, labelText: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}, required = false) => (
    <Field label={labelText} htmlFor={name} error={errors[name]?.message as string | undefined} required={required}>
      <Input id={name} {...register(name)} aria-invalid={!!errors[name]} {...props} />
    </Field>
  );
  const fp = (name: keyof F, labelText: string, autoComplete: string, required = false) => (
    <Field label={labelText} htmlFor={name} error={errors[name]?.message as string | undefined} required={required}>
      <PasswordInput id={name} autoComplete={autoComplete} {...register(name)} aria-invalid={!!errors[name]} />
    </Field>
  );

  if (pending) {
    return (
      <AuthCard title="Verify your work email" subtitle={`Enter the 6-digit code sent to ${pending.email}.`}>
        <form onSubmit={verify} className="space-y-4" noValidate>
          {otpInfo && <Alert tone="blue">{otpInfo}</Alert>}
          {otpError && <Alert tone="red">{otpError}</Alert>}
          <Field label="Verification code" htmlFor="otp" error={otpError ?? undefined} required>
            <Input id="otp" name="otp" inputMode="numeric" autoComplete="one-time-code" maxLength={6} autoFocus
              value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
              aria-invalid={!!otpError} className="text-center text-xl tracking-[0.5em]" />
          </Field>
          <Button type="submit" className="w-full" loading={otpBusy}>Verify and create organization account</Button>
          <div className="flex items-center justify-between text-sm">
            <p className="text-slate-500">Code sent to this email. Use Resend if needed.</p>
            <Button type="button" variant="link" disabled={wait > 0} onClick={resend}>
              {wait > 0 ? `Resend code in ${wait}s` : "Resend code"}
            </Button>
          </div>
          <p className="text-xs text-slate-500">Check your spam folder if the email does not arrive within a minute.</p>
        </form>
      </AuthCard>
    );
  }

  return (
    <AuthCard wide title="Register your organization" subtitle="After you verify your email, an administrator reviews your documents before you can publish opportunities.">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-8" noValidate>
        <section className="space-y-4">
          <h2 className="font-semibold">Your account</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {f("full_name", "Full name", { autoComplete: "name" }, true)}
            {f("job_title", "Job title")}
            {f("email", "Work email", { type: "email", autoComplete: "email" }, true)}
            <Field label="Phone" htmlFor="phone" error={errors.phone?.message} required>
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
            {fp("password", "Password", "new-password", true)}
            {fp("confirm_password", "Confirm password", "new-password", true)}
          </div>
        </section>
        <section className="space-y-4">
          <h2 className="font-semibold">Organization</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {f("organization_name", "Organization name", {}, true)}
            <Field label="Organization type" htmlFor="organization_type" required error={errors.organization_type?.message}>
              <Select id="organization_type" {...register("organization_type")}>{ORG_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}</Select>
            </Field>
            {f("registration_number", "Registration number")}
            {f("pan_vat_number", "PAN / VAT number")}
            {f("website", "Website", { type: "url", placeholder: "https://" })}
            {f("established_date", "Established date", { type: "date", max: new Date().toISOString().slice(0, 10) })}
            {f("industry", "Industry")}
            {f("official_email", "Official email", { type: "email" })}
            <Field label="Official phone" htmlFor="official_phone" error={errors.official_phone?.message}>
              <Controller
                name="official_phone"
                control={control}
                render={({ field }) => (
                  <PhoneInput
                    id="official_phone"
                    value={field.value}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    defaultCountryName={watch("country")}
                    aria-invalid={!!errors.official_phone}
                  />
                )}
              />
            </Field>
          </div>
          <Field label="Description" htmlFor="description" required error={errors.description?.message}>
            <Textarea id="description" {...register("description")} aria-invalid={!!errors.description} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            {f("address", "Address", {}, true)}
            {f("city", "City", {}, true)}
            {f("province", "Province / state")}
            <Field label="Country" htmlFor="country" error={errors.country?.message} required>
              <CountrySelect id="country" {...register("country")} aria-invalid={!!errors.country} />
            </Field>
            {f("postal_code", "Postal code")}
          </div>
        </section>
        <section className="space-y-4">
          <h2 className="font-semibold">Documents</h2>
          <p className="text-sm text-slate-500">Documents are stored privately and are visible only to your organization and administrators.</p>
          <Field label="Registration certificate (PDF, JPG, PNG, or WEBP, max 10 MB)" htmlFor="cert" required error={fileErr.cert || undefined}>
            <Input id="cert" type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" onChange={(e) => setCert(e.target.files?.[0])} />
          </Field>
          <Field label="Logo (JPG, PNG, or WEBP, max 5 MB)" htmlFor="logo" error={fileErr.logo || undefined}>
            <Input id="logo" type="file" accept=".jpg,.jpeg,.png,.webp" onChange={(e) => setLogo(e.target.files?.[0])} />
          </Field>
          <Field label="Supporting documents (optional, up to 5)" htmlFor="docs" error={fileErr.docs || undefined}>
            <Input id="docs" type="file" multiple accept=".pdf,.jpg,.jpeg,.png,.webp" onChange={(e) => setDocs(Array.from(e.target.files || []))} />
          </Field>
        </section>
        <Field error={errors.accept_terms?.message}>
          <Checkbox {...register("accept_terms")} label={<>I accept the <Link href="/terms" target="_blank" className="text-brand-700 underline">terms of use</Link> and <Link href="/privacy" target="_blank" className="text-brand-700 underline">privacy policy</Link>, and confirm I am authorised to register this organization.</>} />
        </Field>
        {error && <Alert tone="red">{error}</Alert>}
        <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>Register organization</Button>
        <p className="text-center text-sm text-slate-500">Already registered? <Link href="/login?as=provider" className="text-brand-700 hover:underline">Log in</Link></p>
      </form>
    </AuthCard>
  );
}
