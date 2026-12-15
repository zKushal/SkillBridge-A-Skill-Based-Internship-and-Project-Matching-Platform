"use client";
import { BarChart3, Bell, Briefcase, Building2, CalendarDays, FolderKanban, LayoutDashboard, MessageSquare, Settings, ShieldCheck, UserCog, UserSearch, Users } from "lucide-react";
import { AppShell, type NavItem } from "@/components/layout/app-shell";
import { useOrg } from "@/lib/auth";
import { label } from "@/lib/utils";
import { Select } from "@/components/ui/form";
import { StatusBadge } from "@/components/ui/misc";

const nav: NavItem[] = [
  { href: "/provider", label: "Dashboard", icon: LayoutDashboard },
  { href: "/provider/organization", label: "Organization profile", icon: Building2 },
  { href: "/provider/verification", label: "Verification", icon: ShieldCheck },
  { href: "/provider/opportunities", label: "Opportunities", icon: Briefcase },
  { href: "/provider/applications", label: "Applications", icon: Users },
  { href: "/provider/candidates", label: "Candidate search", icon: UserSearch },
  { href: "/provider/interviews", label: "Interviews", icon: CalendarDays },
  { href: "/provider/projects", label: "Projects", icon: FolderKanban },
  { href: "/provider/messages", label: "Messages", icon: MessageSquare },
  { href: "/provider/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/provider/members", label: "Team members", icon: UserCog },
  { href: "/provider/notifications", label: "Notifications", icon: Bell },
  { href: "/provider/settings", label: "Settings", icon: Settings },
];

function OrgSwitcher() {
  const { org, memberships, choose } = useOrg();
  if (!org) return null;
  return (
    <div className="flex items-center gap-2 text-sm">
      {memberships.length > 1 ? (
        <Select className="h-8 w-56" value={org.organization_id} onChange={(e) => { choose(e.target.value); location.reload(); }} aria-label="Organization">
          {memberships.map((m) => <option key={m.organization_id} value={m.organization_id}>{m.organization_name}</option>)}
        </Select>
      ) : <span className="font-medium text-slate-700">{org.organization_name}</span>}
      <StatusBadge status={org.verification_status} />
      <span className="hidden text-xs text-slate-500 md:inline">{label(org.role)}</span>
    </div>
  );
}

export default function ProviderLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="provider" nav={nav} notificationsHref="/provider/notifications" headerSlot={<OrgSwitcher />}>{children}</AppShell>;
}
