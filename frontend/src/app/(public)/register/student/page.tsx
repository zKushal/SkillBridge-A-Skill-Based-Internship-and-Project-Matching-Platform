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
import { passwordField } from "@/lib/validation";
import { Button } from "@/components/ui/button";
import { Checkbox, Field, Input } from "@/components/ui/form";
import { Alert } from "@/components/ui/misc";
import { AuthCard } from "@/components/common/auth-card";

const schema = z.object({
  full_name: z.string().min(2, "Enter your full name"),
  email: z.string().email("Enter a valid email"),
  phone: z.string().regex(/^[0-9+()\-\s]{5,40}$/, "Enter a valid phone number"),
  country: z.string().min(2, "Required"),
  location: z.string().min(2, "Required"),
  password: passwordField,
  confirm_password: z.string(),
  accept_terms: z.boolean().refine((v) => v, "You must accept the terms and privacy policy"),
}).refine((v) => v.password === v.confirm_password, { path: ["confirm_password"], message: "Passwords do not match" });
type F = z.infer<typeof schema>;

export default function RegisterStudent() {
  const router = useRouter();
  const qc = useQueryClient();
  const [error, setError] = React.useState<string | null>(null);
  const { register, handleSubmit, setError: setFieldError, formState: { errors, isSubmitting } } = useForm<F>({
    resolver: zodResolver(schema), defaultValues: { country: "Nepal", accept_terms: false },
  });
  const onSubmit = async (v: F) => {
    setError(null);
    try {
      const me = await api.post<Me>("/auth/register/student", v);
      qc.setQueryData(["me"], me);
      router.push("/student?welcome=1");
    } catch (e) {
      setError(applyServerErrors(e, setFieldError, ["full_name", "email", "phone", "country", "location", "password", "confirm_password", "accept_terms"]));
    }
  };
  const f = (name: keyof F, labelText: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Field label={labelText} htmlFor={name} error={errors[name]?.message as string | undefined} required>
      <Input id={name} {...register(name)} aria-invalid={!!errors[name]} {...props} />
    </Field>
  );
  return (
    <AuthCard title="Student registration" subtitle="We will email you a link to verify your address.">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
        {error && <Alert tone="red">{error}</Alert>}
        {f("full_name", "Full name", { autoComplete: "name" })}
        {f("email", "Email", { type: "email", autoComplete: "email" })}
        {f("phone", "Phone number", { type: "tel", autoComplete: "tel" })}
        <div className="grid gap-4 sm:grid-cols-2">{f("country", "Country")}{f("location", "City / location")}</div>
        {f("password", "Password", { type: "password", autoComplete: "new-password" })}
        {f("confirm_password", "Confirm password", { type: "password", autoComplete: "new-password" })}
        <Field error={errors.accept_terms?.message}>
          <Checkbox {...register("accept_terms")} label={<>I accept the <Link href="/terms" className="text-brand-700 underline" target="_blank">terms of use</Link> and <Link href="/privacy" className="text-brand-700 underline" target="_blank">privacy policy</Link>.</>} />
        </Field>
        <Button type="submit" className="w-full" loading={isSubmitting}>Create account</Button>
        <p className="text-center text-sm text-slate-500">Already registered? <Link href="/login" className="text-brand-700 hover:underline">Log in</Link></p>
      </form>
    </AuthCard>
  );
}
