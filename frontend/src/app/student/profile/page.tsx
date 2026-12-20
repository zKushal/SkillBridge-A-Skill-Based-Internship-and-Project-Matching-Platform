"use client";

import * as React from "react";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage, fileUrl } from "@/lib/api";

import { useMe, type Me } from "@/lib/auth";

import { EDUCATION_LEVELS } from "@/lib/types";

import { fmtDate, label } from "@/lib/utils";

import { Button } from "@/components/ui/button";

import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";
import { CountrySelect } from "@/components/ui/country-phone";

import { Alert, Badge, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import { CrudSection, type FieldDef } from "@/components/common/crud-section";



type Profile = {

  headline: string | null; about: string | null; date_of_birth: string | null; country: string | null; province: string | null; district: string | null;

  city: string | null; portfolio_url: string | null; github_url: string | null; linkedin_url: string | null; contact_email_visible: boolean;

  contact_phone_visible: boolean; highest_education: string | null; work_authorization_countries: string[]; photo_file_id: string | null;

};

type SkillRef = { id: string; name: string };

const skillNames = (i: Record<string, unknown>) => ((i.skills as SkillRef[]) || []).map((s) => s.name);



export default function ProfilePage() {

  return (

    <div>

      <PageHeader title="My profile" description="Organizations see what you choose to share. Matching uses skills, education, experience and preferences only." />

      <Tabs defaultValue="basic">
        <TabsList>
          <TabsTrigger value="basic">Basic information</TabsTrigger>
          <TabsTrigger value="education">Education</TabsTrigger>
          <TabsTrigger value="experience">Experience</TabsTrigger>
          <TabsTrigger value="certifications">Certifications</TabsTrigger>
        </TabsList>
        <TabsContent value="basic"><BasicInfo /></TabsContent>
        <TabsContent value="education"><Education /></TabsContent>
        <TabsContent value="experience"><Experience /></TabsContent>
        <TabsContent value="certifications"><Certifications /></TabsContent>
      </Tabs>

    </div>

  );

}



function BasicInfo() {
  const qc = useQueryClient();
  const { data: me } = useMe();
  const p = useQuery({ queryKey: ["profile"], queryFn: () => api.get<Profile>("/student-profiles/me") });
  const [v, setV] = React.useState<Record<string, unknown> | null>(null);
  const [err, setErr] = React.useState<string | null>(null);
  React.useEffect(() => { if (p.data) setV({ ...p.data }); }, [p.data]);
  const form = v ?? (p.data ? { ...p.data } : {});
  const save = useMutation({
    mutationFn: async () => {
      const body: Record<string, unknown> = {};
      const src = v ?? (p.data ? { ...p.data } : {});
      for (const k of ["headline", "about", "date_of_birth", "country", "province", "district", "city", "portfolio_url", "github_url", "linkedin_url"]) body[k] = src[k] === "" ? null : src[k];
      body.contact_email_visible = !!src.contact_email_visible;
      body.contact_phone_visible = !!src.contact_phone_visible;
      await api.put("/student-profiles/me", body);
    },
    onSuccess: () => { toast.success("Profile saved"); qc.invalidateQueries({ queryKey: ["profile"] }); qc.invalidateQueries({ queryKey: ["student-analytics"] }); qc.invalidateQueries({ queryKey: ["completion"] }); },
    onError: (e) => setErr(errorMessage(e)),
  });
  if (p.isLoading) return <Spinner />;
  if (p.error) return <ErrorState error={p.error} />;
  const set = (k: string, val: unknown) => setV((s) => ({ ...(s ?? (p.data ? { ...p.data } : {})), [k]: val }));
  const t = (k: string, l: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Field label={l} htmlFor={k}><Input id={k} value={String(form[k] ?? "")} onChange={(e) => set(k, e.target.value)} {...props} /></Field>
  );
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
      <Card>
        <CardHeader title="Personal and contact details" description="Registration details (name/phone) are locked. You can complete the rest of your profile here." />
        <CardBody>
          <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); setErr(null); save.mutate(); }}>
            {err && <Alert tone="red">{err}</Alert>}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Full name" htmlFor="full_name" hint="Locked after registration"><Input id="full_name" value={me?.full_name || ""} disabled /></Field>
              <Field label="Phone" htmlFor="phone" hint="Locked after registration"><Input id="phone" value={me?.phone || ""} disabled /></Field>
              {t("headline", "Professional headline", { placeholder: "e.g. BSc CSIT student interested in backend development" })}
              <Field label="Date of birth" htmlFor="dob"><Input id="dob" type="date" max={new Date().toISOString().slice(0,10)} value={String(form.date_of_birth ?? "")} onChange={(e) => set("date_of_birth", e.target.value)} /></Field>
            </div>
            <Field label="About me" htmlFor="about" hint="At least 50 characters helps profile completion"><Textarea id="about" rows={5} value={String(form.about ?? "")} onChange={(e) => set("about", e.target.value)} /></Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Country" htmlFor="country"><CountrySelect id="country" includeEmpty value={String(form.country ?? "")} onChange={(e) => set("country", e.target.value)} /></Field>
              <Field label="Province / State" htmlFor="province"><Input id="province" value={String(form.province ?? "")} onChange={(e) => set("province", e.target.value)} /></Field>
              <Field label="District / Region" htmlFor="district"><Input id="district" value={String(form.district ?? "")} onChange={(e) => set("district", e.target.value)} /></Field>
              {t("city", "City")}
              {t("portfolio_url", "Portfolio URL", { type: "url" })}
              {t("github_url", "GitHub", { type: "url" })}
              {t("linkedin_url", "LinkedIn", { type: "url" })}
            </div>
            <div className="space-y-2 rounded-lg border border-slate-200 p-4">
              <Checkbox checked={!!form.contact_email_visible} onChange={(e) => set("contact_email_visible", e.target.checked)} label="Let verified organizations see my email address" />
              <Checkbox checked={!!form.contact_phone_visible} onChange={(e) => set("contact_phone_visible", e.target.checked)} label="Let verified organizations see my phone number" />
            </div>
            <div className="flex justify-end"><Button type="submit" loading={save.isPending}>Save profile</Button></div>
          </form>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Profile photo" />
        <CardBody className="space-y-4">
          {form.photo_file_id ? <img src={fileUrl(String(form.photo_file_id))} alt="Profile photo" className="h-40 w-40 rounded-xl border object-cover" /> : <div className="flex h-40 w-40 items-center justify-center rounded-xl border border-dashed border-slate-300 text-sm text-slate-500">No photo</div>}
          <label className="inline-flex cursor-pointer items-center">
            <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={async (e) => {
              const file = e.target.files?.[0]; if (!file) return;
              const fd = new FormData(); fd.append("file", file);
              try { await api.post("/student-profiles/me/photo", fd); toast.success("Photo updated"); qc.invalidateQueries({ queryKey: ["profile"] }); } catch (err) { toast.error(errorMessage(err)); }
              e.target.value = "";
            }} />
            <span className="inline-flex items-center rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">Upload photo</span>
          </label>
          {form.photo_file_id ? <Button variant="ghost" size="sm" onClick={async () => { try { await api.del("/student-profiles/me/photo"); toast.success("Photo removed"); qc.invalidateQueries({ queryKey: ["profile"] }); } catch (e) { toast.error(errorMessage(e)); } }}>Remove</Button> : null}
        </CardBody>
      </Card>
    </div>
  );
}

const eduFields: FieldDef[] = [
  { name: "level", label: "Level", type: "select", required: true, options: EDUCATION_LEVELS },
  { name: "institution", label: "Institution", required: true }, { name: "degree", label: "Degree / program", required: true },
  { name: "major", label: "Major" },
  { name: "start_date", label: "Start date", type: "date", required: true, max: new Date().toISOString().slice(0, 10) },
  { name: "end_date", label: "End date", type: "date", max: new Date().toISOString().slice(0, 10) },
  { name: "is_current", label: "Currently studying here", type: "checkbox" },
  { name: "grade", label: "Grade / GPA" }, { name: "description", label: "Description", type: "textarea" },
];

function Education() {

  return <CrudSection title="Education" listUrl="/education" itemUrl={(id) => `/education/${id}`} queryKey={["education"]} fields={eduFields} emptyText="No education added yet"

    render={(i) => (<><p className="font-medium">{String(i.degree)} - {String(i.institution)}</p><p className="text-sm text-slate-500">{label(String(i.level))}{i.major ? ` - ${i.major}` : ""} - {fmtDate((i.start_date as string) || (i.start_year ? `${i.start_year}-01-01` : "")) || String(i.start_year ?? "")}-{i.is_current ? "present" : (fmtDate((i.end_date as string) || (i.end_year ? `${i.end_year}-01-01` : "")) || String(i.end_year ?? ""))}{i.grade ? ` - ${i.grade}` : ""}</p>

      {i.certificate_file_id ? <a className="text-xs text-brand-700 hover:underline" href={fileUrl(String(i.certificate_file_id))} target="_blank" rel="noreferrer">View certificate</a> : null}</>)} />;

}



const expFields: FieldDef[] = [

  { name: "position", label: "Position", required: true }, { name: "organization", label: "Organization", required: true },

  { name: "employment_type", label: "Type", type: "select", required: true, options: ["internship", "full_time", "part_time", "freelance", "volunteer", "contract", "apprenticeship", "research"] },

  { name: "location", label: "Location" }, { name: "start_date", label: "Start date", type: "date", required: true, max: new Date().toISOString().slice(0, 10) }, { name: "end_date", label: "End date", type: "date", max: new Date().toISOString().slice(0, 10) },

  { name: "is_current", label: "I currently work here", type: "checkbox" }, { name: "skills", label: "Skills used", type: "list", from: skillNames, full: true },

  { name: "description", label: "Description", type: "textarea" },

];

function Experience() {

  return <CrudSection title="Experience" listUrl="/experience" itemUrl={(id) => `/experience/${id}`} queryKey={["experience"]} fields={expFields} emptyText="No experience added yet"

    render={(i) => (<><p className="font-medium">{String(i.position)} · {String(i.organization)}</p><p className="text-sm text-slate-500">{label(String(i.employment_type))} · {fmtDate(String(i.start_date))} – {i.is_current ? "present" : fmtDate(i.end_date as string)}</p>

      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div></>)} />;

}



const certFields: FieldDef[] = [
  { name: "name", label: "Name", required: true }, { name: "issuer", label: "Issuer" },
  { name: "kind", label: "Type", type: "select", options: ["certification", "training", "academic"], required: true },
  { name: "credential_url", label: "Credential URL", type: "url" },
  { name: "issue_date", label: "Issue date", type: "date", max: new Date().toISOString().slice(0, 10) },
  { name: "skills", label: "Skills covered", type: "list", from: skillNames, full: true },
];

function Certifications() {

  return <CrudSection title="Certifications" listUrl="/certifications" itemUrl={(id) => `/certifications/${id}`} queryKey={["certifications"]} fields={certFields} emptyText="No certifications added yet"

    fileUpload={{ url: (id) => `/certifications/${id}/file`, accept: ".pdf,.jpg,.jpeg,.png,.webp", label: "Certificate file (PDF, JPG, PNG, or WEBP)" }}

    render={(i) => (<><p className="font-medium">{String(i.name)}</p><p className="text-sm text-slate-500">{[i.issuer, label(String(i.kind)), i.issue_date ? fmtDate(String(i.issue_date)) : null].filter(Boolean).join(" · ")}</p>

      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div>

      {i.file_id ? <a className="text-xs text-brand-700 hover:underline" href={fileUrl(String(i.file_id))} target="_blank" rel="noreferrer">View file</a> : null}</>)} />;

}

