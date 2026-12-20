"use client";
import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useMutation } from "@tanstack/react-query";
import { Bell, LogOut, Menu, X } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { homeFor, useLogout, useMe } from "@/lib/auth";
import { MaintenanceBanner } from "@/lib/public-settings";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/misc";
import { Logo } from "./site-header";

export type NavItem = { href: string; label: string; icon: React.ComponentType<{ className?: string }> };

export function AppShell({ role, nav, children, notificationsHref, headerSlot }: { role: "student" | "provider" | "admin"; nav: NavItem[]; children: React.ReactNode; notificationsHref: string; headerSlot?: React.ReactNode }) {
  const { data: me, isLoading, isError, refetch } = useMe();
  const router = useRouter();
  const path = usePathname();
  const logout = useLogout();
  const [open, setOpen] = React.useState(false);

  React.useEffect(() => {
    if (isLoading || isError) return;
    if (!me) { router.replace(`/login?next=${encodeURIComponent(path)}`); return; }
    if (me.must_change_password) { router.replace("/change-password"); return; }
    if (!me.roles.includes(role)) router.replace(homeFor(me));
  }, [me, isLoading, isError, role, router, path]);

  const unread = useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: () => api.get<{ count: number }>("/notifications/unread-count"),
    enabled: !!me && me.email_verified,
    refetchInterval: 60_000,
  });
  const resend = useMutation({
    mutationFn: () => api.post("/auth/resend-verification"),
    onSuccess: () => toast.success("Verification email sent. Check your inbox."),
  });

    if (isLoading) return <Spinner label="Loading your workspace..." className="min-h-screen" />;
  if (isError) return <div className="flex min-h-screen items-center justify-center p-6"><div className="space-y-3 text-center"><p className="text-sm text-slate-600">Could not load your workspace.</p><Button onClick={() => refetch()}>Try again</Button></div></div>;
  if (!me) return <div className="flex min-h-screen items-center justify-center p-6"><div className="space-y-3 text-center"><p className="text-sm text-slate-600">Your session could not be confirmed.</p><Button asChild><Link href={`/login?next=${encodeURIComponent(path)}`}>Go to login</Link></Button></div></div>;
  if (!me.roles.includes(role)) return <div className="flex min-h-screen items-center justify-center p-6"><div className="space-y-3 text-center"><p className="text-sm text-slate-600">Redirecting...</p><Button asChild><Link href={homeFor(me)}>Go to dashboard</Link></Button></div></div>;

  const isActive = (href: string) => path === href || (href !== `/${role}` && path.startsWith(href + "/")) || (href !== `/${role}` && path === href);

  return (
    <div className="h-screen overflow-hidden lg:flex">
      <aside className={cn("fixed inset-y-0 left-0 z-30 w-64 shrink-0 transform border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0", open ? "translate-x-0" : "-translate-x-full")}>
        <div className="flex h-14 items-center justify-between border-b border-slate-100 px-4">
          <Logo href={`/${role}`} />
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X /></Button>
        </div>
        <nav className="space-y-0.5 overflow-y-auto p-3" style={{ maxHeight: "calc(100vh - 3.5rem)" }} aria-label="Main">
          {nav.map((n) => (
            <Link key={n.href} href={n.href} onClick={() => setOpen(false)}
              className={cn("flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium", isActive(n.href) ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900")}>
              <n.icon className="h-4 w-4" /> {n.label}
            </Link>
          ))}
        </nav>
      </aside>
      {open && <div className="fixed inset-0 z-20 bg-slate-900/30 lg:hidden" onClick={() => setOpen(false)} />}
      <div className="flex h-screen min-w-0 flex-1 flex-col overflow-y-auto">
        <header className="sticky top-0 z-10 flex h-14 items-center gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
          <Button variant="ghost" size="icon" className="lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu /></Button>
          <div className="flex-1">{headerSlot}</div>
          <Link href={notificationsHref} className="relative rounded-md p-2 text-slate-600 hover:bg-slate-100" aria-label="Notifications">
            <Bell className="h-5 w-5" />
            {!!unread.data?.count && <span className="absolute -right-0.5 -top-0.5 min-w-5 rounded-full bg-red-600 px-1 text-center text-[10px] font-bold leading-5 text-white">{unread.data.count > 99 ? "99+" : unread.data.count}</span>}
          </Link>
          <div className="hidden text-right text-sm sm:block">
            <div className="font-medium text-slate-800">{me.full_name}</div>
            <div className="text-xs capitalize text-slate-500">{role}</div>
          </div>
          <Button variant="ghost" size="icon" onClick={logout} aria-label="Log out" title="Log out"><LogOut /></Button>
        </header>
        {!me.email_verified && (
          <div className="flex flex-wrap items-center gap-3 border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900">
            Please verify your email address ({me.email}) to use all features.
            <Button size="sm" variant="outline" loading={resend.isPending} onClick={() => resend.mutate()}>Resend email</Button>
          </div>
        )}
        <MaintenanceBanner />
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
