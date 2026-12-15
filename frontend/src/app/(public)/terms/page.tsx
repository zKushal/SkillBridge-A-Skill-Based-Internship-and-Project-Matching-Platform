import { Alert } from "@/components/ui/misc";

export const metadata = { title: "Terms of use (draft)" };

export default function Terms() {
  return (
    <article className="mx-auto max-w-3xl space-y-4 px-4 py-10 text-sm leading-relaxed text-slate-700">
      <h1 className="text-2xl font-bold text-slate-900">Terms of use</h1>
      <Alert tone="amber" title="Draft for legal review">These terms are a working draft and must be reviewed by a qualified lawyer before public launch.</Alert>
      <h2 className="text-lg font-semibold text-slate-900">Accounts</h2>
      <p>You must provide accurate information and keep your password secure. One person may hold one account. Organizations must be registered by an authorised representative.</p>
      <h2 className="text-lg font-semibold text-slate-900">Organizations and verification</h2>
      <p>A “verified” badge means an administrator reviewed the documents submitted to SkillBridge. It is not a legal certification of the organization, and SkillBridge does not guarantee any organization or opportunity. Organizations must not charge applicants fees or publish misleading or discriminatory listings.</p>
      <h2 className="text-lg font-semibold text-slate-900">Compatibility scores</h2>
      <p>Scores and AI-assisted suggestions are advisory estimates based on the data provided. They may be incomplete or wrong and must not be the sole basis of any decision about a person.</p>
      <h2 className="text-lg font-semibold text-slate-900">Acceptable use</h2>
      <p>No harassment, spam, scraping, impersonation, malware uploads or attempts to access data you are not authorised to see. Report problems using the report buttons; administrators may remove content or suspend accounts.</p>
      <h2 className="text-lg font-semibold text-slate-900">Liability</h2>
      <p>The service is provided “as is”. To the extent permitted by law, the operator is not liable for outcomes of applications, engagements or projects arranged through the platform.</p>
    </article>
  );
}
