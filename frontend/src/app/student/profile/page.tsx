"use client";

import * as React from "react";

import { useQuery, useQueryClient } from "@tanstack/react-query";

import { toast } from "sonner";

import { api, fileUrl } from "@/lib/api";

import { useMe, type Me } from "@/lib/auth";

import { EDUCATION_LEVELS } from "@/lib/types";

import { fmtDate, label } from "@/lib/utils";

import { Button } from "@/components/ui/button";

import { Checkbox, Field, Input, Select, Textarea } from "@/components/ui/form";

import { Badge, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";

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

          <TabsTrigger value="projects">Projects</TabsTrigger>

          <TabsTrigger value="certifications">Certifications</TabsTrigger>

        </TabsList>

        <TabsContent value="basic"><BasicInfo /></TabsContent>

        <TabsContent value="education"><Education /></TabsContent>

        <TabsContent value="experience"><Experience /></TabsContent>

        <TabsContent value="projects"><Projects /></TabsContent>

        <TabsContent value="certifications"><Certifications /></TabsContent>

      </Tabs>

    </div>

  );

}



function BasicInfo() {

  const { data: me } = useMe();

  const p = useQuery({ queryKey: ["profile"], queryFn: () => api.get<Profile>("/student-profiles/me") });

  const [v, setV] = React.useState<Record<string, unknown>>({});

  const [u, setU] = React.useState<Record<string, string>>({});

  React.useEffect(() => { if (p.data) setV({ ...p.data, work_authorization_countries: (p.data.work_authorization_countries || []).join(", ") }); }, [p.data]);

  React.useEffect(() => { if (me) setU({ full_name: me.full_name, phone: me.phone || "", country: me.country || "", location: me.location || "" }); }, [me]);

  if (p.isLoading) return <Spinner />;

  if (p.error) return <ErrorState error={p.error} />;

  const t = (k: string, l: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (

    <Field label={l} htmlFor={k}><Input id={k} value={String(v[k] ?? "")} disabled {...props} /></Field>

  );

  return (

    <div className="grid gap-6 lg:grid-cols-[1fr_280px]">

      <Card>

        <CardHeader title="Personal and contact details" description="Registration details are locked after signup. Only password can be changed from Settings." />

        <CardBody>

          <div className="space-y-4">

            <div className="grid gap-4 sm:grid-cols-2">

              <Field label="Full name" htmlFor="full_name"><Input id="full_name" value={u.full_name || ""} disabled /></Field>

              <Field label="Phone" htmlFor="phone"><Input id="phone" value={u.phone || ""} disabled /></Field>

              {t("headline", "Professional headline")}

              <Field label="Highest education" htmlFor="highest_education">

                <Select id="highest_education" value={String(v.highest_education ?? "")} disabled>

                  <option value="">-</option>{EDUCATION_LEVELS.map((x) => <option key={x} value={x}>{label(x)}</option>)}

                </Select>

              </Field>

            </div>

            <Field label="About me" htmlFor="about"><Textarea id="about" rows={5} value={String(v.about ?? "")} disabled /></Field>

            <div className="grid gap-4 sm:grid-cols-2">

              <Field label="Country" htmlFor="country"><Input id="country" value={String(v.country ?? "")} disabled /></Field>

              <Field label="Province / State" htmlFor="province"><Input id="province" value={String(v.province ?? "")} disabled /></Field>

              <Field label="District / Region" htmlFor="district"><Input id="district" value={String(v.district ?? "")} disabled /></Field>

              {t("city", "City")}

              <Field label="Date of birth" htmlFor="dob"><Input id="dob" type="date" value={String(v.date_of_birth ?? "")} disabled /></Field>

              <Field label="Work authorization countries" htmlFor="wa"><Input id="wa" value={String(v.work_authorization_countries ?? "")} disabled /></Field>

              {t("portfolio_url", "Portfolio URL")}

              {t("github_url", "GitHub")}

              {t("linkedin_url", "LinkedIn")}

            </div>

            <div className="space-y-1 rounded-lg border border-slate-200 p-4 text-sm text-slate-600">

              <p>Email visible to verified organizations: <span className="font-medium">{v.contact_email_visible ? "Yes" : "No"}</span></p>

              <p>Phone visible to verified organizations: <span className="font-medium">{v.contact_phone_visible ? "Yes" : "No"}</span></p>

            </div>

          </div>

        </CardBody>

      </Card>

      <Card>

        <CardHeader title="Profile photo" />

        <CardBody className="space-y-4">

          {v.photo_file_id ? <img src={fileUrl(String(v.photo_file_id))} alt="Profile photo" className="h-40 w-40 rounded-xl border object-cover" /> : <div className="flex h-40 w-40 items-center justify-center rounded-xl border border-dashed border-slate-300 text-sm text-slate-500">No photo</div>}

        </CardBody>

      </Card>

    </div>

  );

}



const eduFields: FieldDef[] = [

  { name: "level", label: "Level", type: "select", required: true, options: EDUCATION_LEVELS },

  { name: "institution", label: "Institution", required: true }, { name: "degree", label: "Degree / program", required: true },

  { name: "major", label: "Major" }, { name: "start_year", label: "Start year", type: "number", required: true },

  { name: "end_year", label: "End year", type: "number" }, { name: "is_current", label: "Currently studying here", type: "checkbox" },

  { name: "grade", label: "Grade / GPA" }, { name: "description", label: "Description", type: "textarea" },

];

function Education() {

  return <CrudSection title="Education" listUrl="/education" itemUrl={(id) => `/education/${id}`} queryKey={["education"]} fields={eduFields} emptyText="No education added yet"

    render={(i) => (<><p className="font-medium">{String(i.degree)} - {String(i.institution)}</p><p className="text-sm text-slate-500">{label(String(i.level))}{i.major ? ` - ${i.major}` : ""} - {String(i.start_year)}-{i.is_current ? "present" : String(i.end_year ?? "")}{i.grade ? ` - ${i.grade}` : ""}</p>

      {i.certificate_file_id ? <a className="text-xs text-brand-700 hover:underline" href={fileUrl(String(i.certificate_file_id))} target="_blank" rel="noreferrer">View certificate</a> : null}</>)} />;

}



const expFields: FieldDef[] = [

  { name: "position", label: "Position", required: true }, { name: "organization", label: "Organization", required: true },

  { name: "employment_type", label: "Type", type: "select", required: true, options: ["internship", "full_time", "part_time", "freelance", "volunteer", "contract", "apprenticeship", "research"] },

  { name: "location", label: "Location" }, { name: "start_date", label: "Start date", type: "date", required: true }, { name: "end_date", label: "End date", type: "date" },

  { name: "is_current", label: "I currently work here", type: "checkbox" }, { name: "skills", label: "Skills used", type: "list", from: skillNames, full: true },

  { name: "description", label: "Description", type: "textarea", hint: "Skills you mention here (for example React, SQL or Figma) are added to My skills automatically." },

];

function Experience() {
  const qc = useQueryClient();
  const onSaved = (saved: Record<string, unknown>) => {
    const added = (saved.added_skills as { name: string }[] | undefined) || [];
    if (added.length) toast.success(`Added to your skills: ${added.map((s) => s.name).join(", ")}`);
    ["my-skills", "recommendations", "student-analytics"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  };
  return <CrudSection title="Experience" description="Skills found in your experience are added to My skills. You can remove any of them there." onSaved={onSaved} listUrl="/experience" itemUrl={(id) => `/experience/${id}`} queryKey={["experience"]} fields={expFields} emptyText="No experience added yet"

    render={(i) => (<><p className="font-medium">{String(i.position)} · {String(i.organization)}</p><p className="text-sm text-slate-500">{label(String(i.employment_type))} · {fmtDate(String(i.start_date))} – {i.is_current ? "present" : fmtDate(i.end_date as string)}</p>

      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div></>)} />;

}



const projFields: FieldDef[] = [

  { name: "title", label: "Title", required: true }, { name: "role", label: "Your role" },

  { name: "status", label: "Status", type: "select", options: ["planned", "in_progress", "completed"], required: true }, { name: "project_date", label: "Date", type: "date" },

  { name: "technologies", label: "Technologies / skills", type: "list", full: true, hint: "Comma separated. These count as evidence for matching skills." },

  { name: "github_url", label: "GitHub URL", type: "url" }, { name: "live_url", label: "Live URL", type: "url" },

  { name: "description", label: "Description", type: "textarea", required: true },

];

function Projects() {

  return <CrudSection title="Projects" listUrl="/student-projects" itemUrl={(id) => `/student-projects/${id}`} queryKey={["student-projects"]} fields={projFields} emptyText="No projects added yet"

    render={(i) => (<><p className="font-medium">{String(i.title)} <Badge>{label(String(i.status))}</Badge></p><p className="line-clamp-2 text-sm text-slate-600">{String(i.description)}</p>

      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div>

      <div className="mt-1 flex gap-3 text-xs">{i.github_url ? <a className="text-brand-700 hover:underline" href={String(i.github_url)} target="_blank" rel="noopener noreferrer">GitHub</a> : null}{i.live_url ? <a className="text-brand-700 hover:underline" href={String(i.live_url)} target="_blank" rel="noopener noreferrer">Live</a> : null}</div>

      {((i.image_file_ids as string[]) || []).length > 0 && <div className="mt-2 flex gap-2">{(i.image_file_ids as string[]).map((f) => (

        // eslint-disable-next-line @next/next/no-img-element

        <img key={f} src={fileUrl(f, { thumb: true })} alt="" className="h-14 w-14 rounded object-cover" />))}</div>}</>)} />;

}



const certFields: FieldDef[] = [

  { name: "name", label: "Name", required: true }, { name: "issuer", label: "Issuer" },

  { name: "kind", label: "Type", type: "select", options: ["certification", "training", "academic"], required: true },

  { name: "credential_url", label: "Credential URL", type: "url" }, { name: "issue_date", label: "Issue date", type: "date" }, { name: "expiry_date", label: "Expiry date", type: "date" },

  { name: "skills", label: "Skills covered", type: "list", from: skillNames, full: true },

];

function Certifications() {

  return <CrudSection title="Certifications" listUrl="/certifications" itemUrl={(id) => `/certifications/${id}`} queryKey={["certifications"]} fields={certFields} emptyText="No certifications added yet"

    fileUpload={{ url: (id) => `/certifications/${id}/file`, accept: ".pdf,.jpg,.jpeg,.png,.webp", label: "Certificate file (PDF, JPG, PNG, or WEBP)" }}

    render={(i) => (<><p className="font-medium">{String(i.name)}</p><p className="text-sm text-slate-500">{[i.issuer, label(String(i.kind)), i.issue_date ? fmtDate(String(i.issue_date)) : null].filter(Boolean).join(" · ")}</p>

      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div>

      {i.file_id ? <a className="text-xs text-brand-700 hover:underline" href={fileUrl(String(i.file_id))} target="_blank" rel="noreferrer">View file</a> : null}</>)} />;

}

