import Link from "next/link";
import { Building2, GraduationCap } from "lucide-react";
import { Card } from "@/components/ui/misc";

export default function RegisterChooser() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12">
      <h1 className="text-center text-2xl font-bold">Create your SkillBridge account</h1>
      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <Link href="/register/student"><Card className="h-full p-6 transition hover:border-brand-400 hover:shadow">
          <GraduationCap className="h-8 w-8 text-brand-600" />
          <h2 className="mt-3 text-lg font-semibold">Student or graduate</h2>
          <p className="mt-1 text-sm text-slate-600">Build a skill profile, get explained matches and apply to opportunities.</p>
        </Card></Link>
        <Link href="/register/provider"><Card className="h-full p-6 transition hover:border-brand-400 hover:shadow">
          <Building2 className="h-8 w-8 text-brand-600" />
          <h2 className="mt-3 text-lg font-semibold">Organization</h2>
          <p className="mt-1 text-sm text-slate-600">Companies, startups, NGOs, institutions and research groups. Requires document verification.</p>
        </Card></Link>
      </div>
      <p className="mt-6 text-center text-sm text-slate-500">Already registered? <Link href="/login" className="text-brand-700 hover:underline">Log in</Link></p>
    </div>
  );
}
