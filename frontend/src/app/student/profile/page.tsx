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
import { CountrySelect, PhoneInput } from "@/components/ui/country-phone";
import { getAdminDivisions, NEPAL_PROVINCES, validatePhoneNumber } from "@/lib/countries";
import { Alert, Badge, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CrudSection, UploadButton, type FieldDef } from "@/components/common/crud-section";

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
  const qc = useQueryClient();
  const { data: me } = useMe();
  const p = useQuery({ queryKey: ["profile"], queryFn: () => api.get<Profile>("/student-profiles/me") });
  const [v, setV] = React.useState<Record<string, unknown>>({});
  const [u, setU] = React.useState<Record<string, string>>({});
  const [err, setErr] = React.useState<string | null>(null);
  React.useEffect(() => {
    if (p.data) setV({ ...p.data, work_authorization_countries: p.data.work_authorization_countries.join(", ") });
  }, [p.data]);
  React.useEffect(() => { if (me) setU({ full_name: me.full_name, phone: me.phone || "", country: me.country || "", location: me.location || "" }); }, [me]);
  const save = useMutation({
    mutationFn: async () => {
      const body: Record<string, unknown> = {};
      for (const k of ["headline", "about", "date_of_birth", "country", "province", "district", "city", "portfolio_url", "github_url", "linkedin_url", "highest_education"]) body[k] = v[k] === "" ? null : v[k];
      body.contact_email_visible = !!v.contact_email_visible;
      body.contact_phone_visible = !!v.contact_phone_visible;
      body.work_authorization_countries = String(v.work_authorization_countries || "").split(",").map((s) => s.trim()).filter(Boolean);
      const me2 = await api.patch<Me>("/auth/me", u);
      await api.put("/student-profiles/me", body);
      return me2;
    },
    onSuccess: (me2) => { toast.success("Profile saved"); qc.setQueryData(["me"], me2); qc.invalidateQueries({ queryKey: ["profile"] }); qc.invalidateQueries({ queryKey: ["student-analytics"] }); },
    onError: (e) => setErr(errorMessage(e)),
  });
  if (p.isLoading) return <Spinner />;
  if (p.error) return <ErrorState error={p.error} />;
  const t = (k: string, l: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <Field label={l} htmlFor={k}><Input id={k} value={String(v[k] ?? "")} onChange={(e) => setV({ ...v, [k]: e.target.value })} {...props} /></Field>
  );
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
      <Card>
        <CardHeader title="Personal and contact details" />
        <CardBody>
          <form className="space-y-4" onSubmit={(e) => {
            e.preventDefault();
            setErr(null);
            const phoneErr = validatePhoneNumber(u.phone, false);
            if (phoneErr) { setErr(phoneErr); return; }
            save.mutate();
          }}>
            {err && <Alert tone="red">{err}</Alert>}
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Full name" htmlFor="full_name" required><Input id="full_name" value={u.full_name || ""} onChange={(e) => setU({ ...u, full_name: e.target.value })} /></Field>
              <Field label="Phone" htmlFor="phone" required>
                <PhoneInput id="phone" value={u.phone || ""} onChange={(val) => setU({ ...u, phone: val })} defaultCountryName={String(v.country || u.country || "Nepal")} />
              </Field>
              {t("headline", "Professional headline", { placeholder: "e.g. BSc CSIT student interested in backend development" })}
              <Field label="Highest education" htmlFor="highest_education" required>
                <Select id="highest_education" value={String(v.highest_education ?? "")} onChange={(e) => setV({ ...v, highest_education: e.target.value })}>
                  <option value="">—</option>{EDUCATION_LEVELS.map((x) => <option key={x} value={x}>{label(x)}</option>)}
                </Select>
              </Field>
            </div>
            <Field label="About me" htmlFor="about" hint="At least 50 characters counts toward profile completion"><Textarea id="about" rows={5} value={String(v.about ?? "")} onChange={(e) => setV({ ...v, about: e.target.value })} /></Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Country" htmlFor="country" required>
                <CountrySelect
                  id="country"
                  includeEmpty
                  value={String(v.country ?? "")}
                  onChange={(e) => setV({ ...v, country: e.target.value, province: "", district: "", city: "" })}
                />
              </Field>
              {String(v.country ?? "").toLowerCase() === "nepal" ? (
                <>
                  <Field label={getAdminDivisions("Nepal").primary} htmlFor="province">
                    <Select
                      id="province"
                      value={String(v.province ?? "")}
                      onChange={(e) => setV({ ...v, province: e.target.value, district: "" })}
                    >
                      <option value="">Select province</option>
                      {Object.keys(NEPAL_PROVINCES).map((p) => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </Select>
                  </Field>
                  <Field label={getAdminDivisions("Nepal").secondary} htmlFor="district">
                    <Select
                      id="district"
                      value={String(v.district ?? "")}
                      onChange={(e) => setV({ ...v, district: e.target.value })}
                    >
                      <option value="">Select district</option>
                      {(v.province && NEPAL_PROVINCES[String(v.province)]
                        ? NEPAL_PROVINCES[String(v.province)]
                        : Object.values(NEPAL_PROVINCES).flat().sort()
                      ).map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </Select>
                  </Field>
                </>
              ) : (
                <>
                  {t("province", getAdminDivisions(String(v.country ?? "")).primary)}
                  {t("district", getAdminDivisions(String(v.country ?? "")).secondary)}
                </>
              )}
              <Field label="City" htmlFor="city" required><Input id="city" value={String(v.city ?? "")} onChange={(e) => setV({ ...v, city: e.target.value })} /></Field>
              {t("github_url", "GitHub URL", { type: "url", placeholder: "https://github.com/…" })}{t("linkedin_url", "LinkedIn URL", { type: "url" })}
              {t("portfolio_url", "Portfolio URL", { type: "url" })}
              {t("work_authorization_countries", "Work authorization (countries)", { placeholder: "Nepal, India" })}
              {t("date_of_birth", "Date of birth (optional, never used for matching)", { type: "date" })}
            </div>
            <div className="space-y-2">
              <Checkbox checked={!!v.contact_email_visible} onChange={(e) => setV({ ...v, contact_email_visible: e.target.checked })} label="Show my email to organizations I apply to" />
              <Checkbox checked={!!v.contact_phone_visible} onChange={(e) => setV({ ...v, contact_phone_visible: e.target.checked })} label="Show my phone number to organizations I apply to" />
            </div>
            <div className="flex justify-end"><Button type="submit" loading={save.isPending}>Save profile</Button></div>
          </form>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Profile photo" description="Optional. Never used for matching." />
        <CardBody className="flex flex-col items-center gap-3">
          {p.data?.photo_file_id ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={fileUrl(p.data.photo_file_id, { thumb: true })} alt="Profile" className="h-32 w-32 rounded-full object-cover" />
          ) : <div className="flex h-32 w-32 items-center justify-center rounded-full bg-slate-100 text-3xl font-bold text-slate-400">{me?.full_name.slice(0, 1)}</div>}
          <UploadButton url="/student-profiles/me/photo" accept=".jpg,.jpeg,.png" label="Upload photo (JPG/PNG, max 5 MB)" onDone={() => qc.invalidateQueries({ queryKey: ["profile"] })} />
        </CardBody>
      </Card>
    </div>
  );
}

const eduFields: FieldDef[] = [
  { name: "institution", label: "Institution", required: true }, { name: "degree", label: "Degree / programme", required: true },
  { name: "level", label: "Level", type: "select", options: EDUCATION_LEVELS, required: true }, { name: "faculty", label: "Faculty" },
  { name: "major", label: "Major / field of study" }, { name: "grade", label: "Grade / GPA" },
  { name: "start_year", label: "Start year", type: "number", required: true }, { name: "end_year", label: "End year", type: "number" },
  { name: "is_current", label: "Currently studying here", type: "checkbox" }, { name: "achievements", label: "Achievements", type: "textarea" },
];
function Education() {
  const qc = useQueryClient();
  return <CrudSection title="Education" listUrl="/education" itemUrl={(id) => `/education/${id}`} queryKey={["education"]} fields={eduFields} emptyText="No education added yet"
    render={(i) => (<><p className="font-medium">{String(i.degree)} · {String(i.institution)}</p><p className="text-sm text-slate-500">{label(String(i.level))}{i.major ? ` · ${i.major}` : ""} · {String(i.start_year)}–{i.is_current ? "present" : String(i.end_year ?? "")}{i.grade ? ` · ${i.grade}` : ""}</p>
      {i.certificate_file_id ? <a className="text-xs text-brand-700 hover:underline" href={fileUrl(String(i.certificate_file_id))} target="_blank" rel="noreferrer">View certificate</a> : null}</>)}
    extraActions={(i) => <UploadButton url={`/education/${i.id}/certificate`} accept=".pdf,.jpg,.jpeg,.png" label="Certificate" onDone={() => qc.invalidateQueries({ queryKey: ["education"] })} />} />;
}

const expFields: FieldDef[] = [
  { name: "position", label: "Position", required: true }, { name: "organization", label: "Organization", required: true },
  { name: "employment_type", label: "Type", type: "select", required: true, options: ["internship", "full_time", "part_time", "freelance", "volunteer", "contract", "apprenticeship", "research"] },
  { name: "location", label: "Location" }, { name: "start_date", label: "Start date", type: "date", required: true }, { name: "end_date", label: "End date", type: "date" },
  { name: "is_current", label: "I currently work here", type: "checkbox" }, { name: "skills", label: "Skills used", type: "list", from: skillNames, full: true },
  { name: "description", label: "Description", type: "textarea" },
];
function Experience() {
  return <CrudSection title="Experience" listUrl="/experience" itemUrl={(id) => `/experience/${id}`} queryKey={["experience"]} fields={expFields} emptyText="No experience added yet"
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
  const qc = useQueryClient();
  return <CrudSection title="Projects" listUrl="/student-projects" itemUrl={(id) => `/student-projects/${id}`} queryKey={["student-projects"]} fields={projFields} emptyText="No projects added yet"
    render={(i) => (<><p className="font-medium">{String(i.title)} <Badge>{label(String(i.status))}</Badge></p><p className="line-clamp-2 text-sm text-slate-600">{String(i.description)}</p>
      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div>
      <div className="mt-1 flex gap-3 text-xs">{i.github_url ? <a className="text-brand-700 hover:underline" href={String(i.github_url)} target="_blank" rel="noopener noreferrer">GitHub</a> : null}{i.live_url ? <a className="text-brand-700 hover:underline" href={String(i.live_url)} target="_blank" rel="noopener noreferrer">Live</a> : null}</div>
      {((i.image_file_ids as string[]) || []).length > 0 && <div className="mt-2 flex gap-2">{(i.image_file_ids as string[]).map((f) => (
        // eslint-disable-next-line @next/next/no-img-element
        <img key={f} src={fileUrl(f, { thumb: true })} alt="" className="h-14 w-14 rounded object-cover" />))}</div>}</>)}
    extraActions={(i) => <UploadButton url={`/student-projects/${i.id}/images`} accept=".jpg,.jpeg,.png" label="Image" onDone={() => qc.invalidateQueries({ queryKey: ["student-projects"] })} />} />;
}

const certFields: FieldDef[] = [
  { name: "name", label: "Name", required: true }, { name: "issuer", label: "Issuer" },
  { name: "kind", label: "Type", type: "select", options: ["certification", "training", "academic"], required: true },
  { name: "credential_url", label: "Credential URL", type: "url" }, { name: "issue_date", label: "Issue date", type: "date" }, { name: "expiry_date", label: "Expiry date", type: "date" },
  { name: "skills", label: "Skills covered", type: "list", from: skillNames, full: true },
];
function Certifications() {
  const qc = useQueryClient();
  return <CrudSection title="Certifications" listUrl="/certifications" itemUrl={(id) => `/certifications/${id}`} queryKey={["certifications"]} fields={certFields} emptyText="No certifications added yet"
    fileUpload={{ url: (id) => `/certifications/${id}/file`, accept: ".pdf,.jpg,.jpeg,.png", label: "Certificate file (PDF, JPG or PNG)" }}
    render={(i) => (<><p className="font-medium">{String(i.name)}</p><p className="text-sm text-slate-500">{[i.issuer, label(String(i.kind)), i.issue_date ? fmtDate(String(i.issue_date)) : null].filter(Boolean).join(" · ")}</p>
      <div className="mt-1 flex flex-wrap gap-1">{skillNames(i).map((s) => <Badge key={s} tone="brand">{s}</Badge>)}</div>
      {i.file_id ? <a className="text-xs text-brand-700 hover:underline" href={fileUrl(String(i.file_id))} target="_blank" rel="noreferrer">View file</a> : null}</>)}
    extraActions={(i) => <UploadButton url={`/certifications/${i.id}/file`} accept=".pdf,.jpg,.jpeg,.png" label="File" onDone={() => qc.invalidateQueries({ queryKey: ["certifications"] })} />} />;
}
