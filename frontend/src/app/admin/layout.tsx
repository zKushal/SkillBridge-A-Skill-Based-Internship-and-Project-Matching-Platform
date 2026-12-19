"use client";
import { Bell, Briefcase, Building2, LayoutDashboard, Settings, ShieldCheck, Users } from "lucide-react";
import { AppShell, type NavItem } from "@/components/layout/app-shell";

const nav: NavItem[] = [
  { href: "/admin", label: "Dashboard", icon: LayoutDashboard },
  { href: "/admin/verification", label: "Verification queue", icon: ShieldCheck },
  { href: "/admin/organizations", label: "Organizations", icon: Building2 },
  { href: "/admin/users", label: "Users", icon: Users },
  { href: "/admin/opportunities", label: "Opportunities", icon: Briefcase },
  { href: "/admin/notifications", label: "Notifications", icon: Bell },
  { href: "/admin/settings", label: "Settings", icon: Settings },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="admin" nav={nav} notificationsHref="/admin/notifications">{children}</AppShell>;
}
