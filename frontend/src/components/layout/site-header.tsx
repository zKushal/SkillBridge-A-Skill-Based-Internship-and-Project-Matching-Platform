"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { GraduationCap } from "lucide-react";
import { homeFor, useMe } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { MaintenanceBanner, SupportEmail } from "@/lib/public-settings";

export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="flex items-center gap-2 font-bold text-slate-900">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white"><GraduationCap className="h-5 w-5" /></span>
      SkillBridge
    </Link>
  );
}

export function SiteHeader() {
  const { data: me } = useMe();
  const pathname = usePathname();
  const navLinks = [
    { href: "/opportunities", label: "Opportunities" },
    { href: "/organizations", label: "Organizations" },
    { href: "/projects", label: "Projects" },
    { href: "/project-ideas", label: "Project ideas" },
  ];
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <MaintenanceBanner />
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-6 px-4">
        <Logo href={me ? homeFor(me) : "/"} />
        <nav className="hidden gap-2 text-sm font-medium text-slate-600 md:flex" aria-label="Site">
          {navLinks.map((n) => {
            const active = pathname === n.href || pathname.startsWith(n.href + "/");
            return (
              <Link
                key={n.href}
                href={n.href}
                className={`rounded-md px-2.5 py-1.5 transition ${active ? "bg-brand-50 text-brand-700" : "hover:bg-slate-50 hover:text-slate-900"}`}
              >
                {n.label}
              </Link>
            );
          })}
        </nav>
        <div className="flex-1" />
        {me ? (
          <Button asChild size="sm"><Link href={homeFor(me)}>My dashboard</Link></Button>
        ) : (
          <div className="flex gap-2">
            <Button asChild size="sm" variant="ghost"><Link href="/login">Log in</Link></Button>
            <Button asChild size="sm"><Link href="/register">Sign up</Link></Button>
          </div>
        )}
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm text-slate-500">
        <span>© {new Date().getFullYear()} SkillBridge. Match scores are advisory, not hiring decisions.</span>
        <div className="flex gap-4">
          <Link href="/privacy" className="hover:text-slate-800">Privacy</Link>
          <Link href="/terms" className="hover:text-slate-800">Terms</Link>
          <SupportEmail />
        </div>
      </div>
    </footer>
  );
}
