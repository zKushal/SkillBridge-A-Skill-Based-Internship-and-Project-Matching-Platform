"use client";
import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Me } from "@/lib/auth";
import { applyServerErrors } from "@/lib/forms";
import { ORG_TYPES } from "@/lib/types";
import { label } from "@/lib/utils";
import { optionalUrl, passwordField } from "@/lib/validation";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

const MAX_DOC = 10 * 1024 * 1024;
const MAX_IMG = 5 * 1024 * 1024;
const schema = z.object({
  full_name: z.string().min(2, "Required"),
  email: z.string().email("Enter a valid email"),
  phone: z.string().regex(/^[0-9+()\-\s]{5,40}$/, "Enter a valid phone number"),
  job_title: z.string().max(120).optional(),
  password: passwordField,
  confirm_password: z.string(),
  organization_name: z.string().min(2, "Required"),
  organization_type: z.string().min(1, "Required"),
  registration_number: z.string().max(100).optional(),
  pan_vat_number: z.string().max(100).optional(),
  website: optionalUrl,
  established_date: z.string().optional(),
  industry: z.string().max(120).optional(),
  description: z.string().min(20, "Describe the organization in at least 20 characters"),
  official_email: z.string().email("Enter a valid email").or(z.literal("")).optional(),
  official_phone: z.string().max(40).optional(),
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
  const { register, handleSubmit, setError: setFieldError, formState: { errors, isSubmitting } } = useForm<F>({
    resolver: zodResolver(schema), defaultValues: { organization_type: "company", country: "Nepal", accept_terms: false },
  });

  const onSubmit = async (v: F) => {
    setError(null);
    const fe = {
      cert: cert ? checkFile(cert, ["pdf", "jpg", "jpeg", "png"], MAX_DOC) : "The registration certificate is required",
      logo: checkFile(logo, ["jpg", "jpeg", "png"], MAX_IMG),
      docs: docs.length > 5 ? "At most 5 supporting documents" : docs.map((d) => checkFile(d, ["pdf", "jpg", "jpeg", "png"], MAX_DOC)).find(Boolean) || null,
    };
    setFileErr(fe);
    if (fe.cert || fe.logo || fe.docs) return;
    const clean = Object.fromEntries(Object.entries(v).filter(([, x]) => x !== "" && x !== undefined));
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
      setError(applyServerErrors(e, setFieldError, KEYS));
    }
  };

  const f = (name: keyof F, labelText: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}, required = false) => (
    <Field label={labelText} htmlFor={name} error={errors[name]?.message as string | undefined} required={required}>
      <Input id={name} {...register(name)} aria-invalid={!!errors[name]} {...props} />
    </Field>
  );

  return (
    <AuthCard wide title="Register your organization" subtitle="After you verify your email, an administrator reviews your documents before you can publish opportunities.">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-8" noValidate>
        {error && <Alert tone="red">{error}</Alert>}
        <section className="space-y-4">
          <h2 className="font-semibold">Your account</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {f("full_name", "Full name", { autoComplete: "name" }, true)}
            {f("job_title", "Job title")}
            {f("email", "Work email", { type: "email", autoComplete: "email" }, true)}
            {f("phone", "Phone", { type: "tel" }, true)}
            {f("password", "Password", { type: "password", autoComplete: "new-password" }, true)}
            {f("confirm_password", "Confirm password", { type: "password", autoComplete: "new-password" }, true)}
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
            {f("established_date", "Established date", { type: "date" })}
            {f("industry", "Industry")}
            {f("official_email", "Official email", { type: "email" })}
            {f("official_phone", "Official phone", { type: "tel" })}
          </div>
          <Field label="Description" htmlFor="description" required error={errors.description?.message}>
            <Textarea id="description" {...register("description")} aria-invalid={!!errors.description} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            {f("address", "Address", {}, true)}
            {f("city", "City", {}, true)}
            {f("province", "Province / state")}
            {f("country", "Country", {}, true)}
            {f("postal_code", "Postal code")}
          </div>
        </section>
        <section className="space-y-4">
          <h2 className="font-semibold">Documents</h2>
          <p className="text-sm text-slate-500">Documents are stored privately and are visible only to your organization and administrators.</p>
          <Field label="Registration certificate (PDF, JPG or PNG, max 10 MB)" htmlFor="cert" required error={fileErr.cert || undefined}>
            <Input id="cert" type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setCert(e.target.files?.[0])} />
          </Field>
          <Field label="Logo (JPG or PNG, max 5 MB)" htmlFor="logo" error={fileErr.logo || undefined}>
            <Input id="logo" type="file" accept=".jpg,.jpeg,.png" onChange={(e) => setLogo(e.target.files?.[0])} />
          </Field>
          <Field label="Supporting documents (optional, up to 5)" htmlFor="docs" error={fileErr.docs || undefined}>
            <Input id="docs" type="file" multiple accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setDocs(Array.from(e.target.files || []))} />
          </Field>
        </section>
        <Field error={errors.accept_terms?.message}>
          <Checkbox {...register("accept_terms")} label={<>I accept the <Link href="/terms" target="_blank" className="text-brand-700 underline">terms of use</Link> and <Link href="/privacy" target="_blank" className="text-brand-700 underline">privacy policy</Link>, and confirm I am authorised to register this organization.</>} />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>Register organization</Button>
      </form>
    </AuthCard>
  );
}
