import { Card } from "@/components/ui/misc";

export function AuthCard({ title, subtitle, children, wide }: { title: string; subtitle?: React.ReactNode; children: React.ReactNode; wide?: boolean }) {
  return (
    <div className="flex justify-center px-4 py-12">
      <Card className={`w-full ${wide ? "max-w-3xl" : "max-w-md"} p-6 sm:p-8`}>
        <h1 className="text-2xl font-bold">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </Card>
    </div>
  );
}
