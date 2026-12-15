import { Alert } from "@/components/ui/misc";

export const metadata = { title: "Privacy policy (draft)" };

export default function Privacy() {
  return (
    <article className="mx-auto max-w-3xl space-y-4 px-4 py-10 text-sm leading-relaxed text-slate-700">
      <h1 className="text-2xl font-bold text-slate-900">Privacy policy</h1>
      <Alert tone="amber" title="Draft for legal review">This policy is a working draft prepared with the software. It has not been reviewed by a lawyer and must be reviewed and adapted to the operator’s jurisdiction before public launch.</Alert>
      <h2 className="text-lg font-semibold text-slate-900">What we collect</h2>
      <p>Account data (name, email, phone, country, city), profile data you add (education, experience, skills, projects, certifications, resumes), organization registration data and documents, applications, messages, and technical logs (login history with IP address and browser, audit logs of administrative actions).</p>
      <h2 className="text-lg font-semibold text-slate-900">How we use it</h2>
      <p>To operate the platform: authenticate you, compute skill-based compatibility scores, show recommendations, deliver applications to the organizations you apply to, send the emails you have enabled, prevent abuse and keep the service secure.</p>
      <h2 className="text-lg font-semibold text-slate-900">Matching and fairness</h2>
      <p>Compatibility scores use skills, proficiency, evidence, education, experience and your stated preferences. They never use gender, age, religion, caste, ethnicity, marital status, disability, photos or similar protected characteristics. Scores are advisory and do not decide hiring outcomes.</p>
      <h2 className="text-lg font-semibold text-slate-900">Who can see your data</h2>
      <p>Your visibility setting controls whether verified organizations can find your profile. Contact details and resumes are shared with an organization only when you apply to it and consent to share your resume. Organization registration documents are visible only to that organization and to administrators.</p>
      <h2 className="text-lg font-semibold text-slate-900">Retention and your rights</h2>
      <p>You can edit your profile, delete resumes, change visibility, and deactivate your account from Settings. Contact the operator to request a copy or deletion of your data, subject to legal retention requirements.</p>
      <h2 className="text-lg font-semibold text-slate-900">Security</h2>
      <p>Passwords are hashed with Argon2id; sessions use HttpOnly cookies with CSRF protection; uploaded files are stored privately and served only after an authorization check.</p>
    </article>
  );
}
