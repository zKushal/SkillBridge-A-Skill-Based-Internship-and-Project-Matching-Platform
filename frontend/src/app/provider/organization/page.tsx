"use client";
import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorMessage, fileUrl } from "@/lib/api";
import { ORG_TYPES } from "@/lib/types";
import { label } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { CountrySelect, PhoneInput } from "@/components/ui/country-phone";
import { validatePhoneNumber } from "@/lib/countries";
import { Alert, Card, CardBody, CardHeader, ErrorState, PageHeader, Spinner } from "@/components/ui/misc";
import { UploadButton } from "@/components/common/crud-section";
import { WithOrg } from "@/components/common/org-guard";

type Org = Record<string, unknown> & { id: string; name: string; slug: string; logo_file_id: string | null; cover_file_id: string | null; social_links: Record<string, string>; verification_status: string };
const KEYS = ["name", "org_type", "industry", "description", "registration_number", "pan_vat_number", "website", "established_date", "official_email", "contact_phone", "address", "country", "province", "city", "postal_code", "company_size"];

export default function OrgProfile() {
  return <div><PageHeader title="Organization profile" /><WithOrg>{(orgId, role) => <Editor orgId={orgId} canEdit={["owner", "hr_manager"].includes(role)} />}</WithOrg></div>;
}

function Editor({ orgId, canEdit }: { orgId: string; canEdit: boolean }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["org", orgId], queryFn: () => api.get<Org>(`/organizations/${orgId}`) });
  const [v, setV] = React.useState<Record<string, string>>({});
  const [social, setSocial] = React.useState({ linkedin: "", facebook: "", twitter: "" });
  const [err, setErr] = React.useState<string | null>(null);
  React.useEffect(() => {
    if (q.data) {
      setV(Object.fromEntries(KEYS.map((k) => [k, (q.data[k] as string) ?? ""])));
      setSocial({ linkedin: q.data.social_links?.linkedin || "", facebook: q.data.social_links?.facebook || "", twitter: q.data.social_links?.twitter || "" });
    }
  }, [q.data]);
  const save = useMutation({
    mutationFn: () => {
      const body: Record<string, unknown> = Object.fromEntries(Object.entries(v).map(([k, x]) => [k, x === "" ? null : x]));
      delete body.name;
      delete body.org_type;
      delete body.official_email;
      body.social_links = Object.fromEntries(Object.entries(social).filter(([, x]) => x));
      return api.patch(`/organizations/${orgId}`, body);
    },
    onSuccess: () => { toast.success("Organization saved"); qc.invalidateQueries({ queryKey: ["org", orgId] }); qc.invalidateQueries({ queryKey: ["me"] }); },
    onError: (e) => setErr(errorMessage(e)),
  });
  if (q.isLoading) return <Spinner />;
  if (q.error) return <ErrorState error={q.error} />;
  const o = q.data!;
  const val = (k: string) => (v[k] ?? (q.data?.[k] as string) ?? "");
  const t = (k: string, l: string, p: React.InputHTMLAttributes<HTMLInputElement> = {}) => <Field label={l} htmlFor={k}><Input id={k} disabled={!canEdit} value={val(k)} onChange={(e) => setV({ ...v, [k]: e.target.value })} {...p} /></Field>;
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
      <Card><CardHeader title="Details" description={o.verification_status === "verified" ? "Changing legal details may require re-verification by an administrator." : undefined} /><CardBody>
        <form className="space-y-4" onSubmit={(e) => {
          e.preventDefault();
          setErr(null);
          const phoneErr = validatePhoneNumber(v.contact_phone, false);
          if (phoneErr) { setErr(phoneErr); return; }
          if (v.established_date && v.established_date > new Date().toISOString().slice(0,10)) { setErr("Established date cannot be in the future"); return; }
          save.mutate();
        }}>
          {err && <Alert tone="red">{err}</Alert>}
          {!canEdit && <Alert tone="blue">Your role can view but not edit the organization profile.</Alert>}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Name" htmlFor="name"><Input id="name" disabled value={val("name")} /></Field>
            <Field label="Type" htmlFor="org_type"><Select id="org_type" disabled value={val("org_type")}>{ORG_TYPES.map((x) => <option key={x} value={x}>{label(x)}</option>)}</Select></Field>
            {t("industry", "Industry")}
            <Field label="Company size" htmlFor="company_size"><Select id="company_size" disabled={!canEdit} value={val("company_size")} onChange={(e) => setV({ ...v, company_size: e.target.value })}><option value="">-</option>{["1-10", "11-50", "51-200", "201-500", "501-1000", "1000+"].map((x) => <option key={x}>{x}</option>)}</Select></Field>
            {t("registration_number", "Registration number")}{t("pan_vat_number", "PAN / VAT")}
            {t("website", "Website", { type: "url" })}{t("established_date", "Established", { type: "date", max: new Date().toISOString().slice(0,10) })}
            <Field label="Official email" htmlFor="official_email"><Input id="official_email" type="email" disabled value={val("official_email")} /></Field>
            <Field label="Contact phone" htmlFor="contact_phone">
              <PhoneInput id="contact_phone" disabled={!canEdit} value={val("contact_phone")} onChange={(val) => setV({ ...v, contact_phone: val })} defaultCountryName={val("country") || "Nepal"} />
            </Field>
            <Field label="Address" htmlFor="address" required><Input id="address" disabled={!canEdit} value={val("address")} onChange={(e) => setV({ ...v, address: e.target.value })} /></Field>
            <Field label="City" htmlFor="city" required><Input id="city" disabled={!canEdit} value={val("city")} onChange={(e) => setV({ ...v, city: e.target.value })} /></Field>
            {t("province", "Province")}
            <Field label="Country" htmlFor="country" required>
              <CountrySelect id="country" disabled={!canEdit} value={val("country") || "Nepal"} onChange={(e) => setV({ ...v, country: e.target.value })} />
            </Field>
            {t("postal_code", "Postal code")}
          </div>
          <Field label="Description" htmlFor="description" required><Textarea id="description" rows={5} disabled={!canEdit} value={val("description")} onChange={(e) => setV({ ...v, description: e.target.value })} /></Field>
          <div className="grid gap-4 sm:grid-cols-3">
            {(["linkedin", "facebook", "twitter"] as const).map((k) => <Field key={k} label={label(k)} htmlFor={k}><Input id={k} type="url" disabled={!canEdit} value={social[k]} onChange={(e) => setSocial({ ...social, [k]: e.target.value })} placeholder="https://" /></Field>)}
          </div>
          {canEdit && <div className="flex justify-end"><Button type="submit" loading={save.isPending}>Save</Button></div>}
        </form>
      </CardBody></Card>
      <div className="space-y-6">
        <Card><CardHeader title="Logo" /><CardBody className="flex flex-col items-center gap-3">
          {o.logo_file_id ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={fileUrl(o.logo_file_id, { thumb: true })} alt="Logo" className="h-24 w-24 rounded-md object-cover" />) : <div className="h-24 w-24 rounded-md bg-slate-100" />}
          {canEdit && <div className="flex flex-wrap gap-2">
            <UploadButton url={`/organizations/${orgId}/logo`} accept=".jpg,.jpeg,.png,.webp" label="Upload logo" extra={{ kind: "logo" }} onDone={() => qc.invalidateQueries({ queryKey: ["org", orgId] })} />
            {o.logo_file_id && <Button size="sm" variant="outline" onClick={async () => { try { await api.del(`/organizations/${orgId}/logo?kind=logo`); toast.success("Logo removed"); qc.invalidateQueries({ queryKey: ["org", orgId] }); } catch (e) { toast.error(errorMessage(e)); } }}>Remove</Button>}
          </div>}
        </CardBody></Card>
        <Card><CardHeader title="Cover image" /><CardBody className="flex flex-col items-center gap-3">
          {o.cover_file_id ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={fileUrl(o.cover_file_id)} alt="Cover" className="h-24 w-full rounded-md object-cover" />) : <div className="h-24 w-full rounded-md bg-slate-100" />}
          {canEdit && <div className="flex flex-wrap gap-2">
            <UploadButton url={`/organizations/${orgId}/logo`} accept=".jpg,.jpeg,.png,.webp" label="Upload cover" extra={{ kind: "cover" }} onDone={() => qc.invalidateQueries({ queryKey: ["org", orgId] })} />
            {o.cover_file_id && <Button size="sm" variant="outline" onClick={async () => { try { await api.del(`/organizations/${orgId}/logo?kind=cover`); toast.success("Cover removed"); qc.invalidateQueries({ queryKey: ["org", orgId] }); } catch (e) { toast.error(errorMessage(e)); } }}>Remove</Button>}
          </div>}
        </CardBody></Card>
        {o.verification_status === "verified" && <a className="block text-center text-sm text-brand-700 hover:underline" href={`/organizations/${o.slug}`} target="_blank" rel="noreferrer">View public page</a>}
      </div>
    </div>
  );
}
