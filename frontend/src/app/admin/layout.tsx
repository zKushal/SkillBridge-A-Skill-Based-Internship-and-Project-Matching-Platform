"use client";
import { BarChart3, Bell, Briefcase, Building2, FileSearch, Flag, LayoutDashboard, Lightbulb, Mail, Settings, ShieldCheck, SlidersHorizontal, Users, Wrench } from "lucide-react";
import { AppShell, type NavItem } from "@/components/layout/app-shell";

const nav: NavItem[] = [
  { href: "/admin", label: "Dashboard", icon: LayoutDashboard },
  { href: "/admin/verification", label: "Verification queue", icon: ShieldCheck },
  { href: "/admin/organizations", label: "Organizations", icon: Building2 },
  { href: "/admin/users", label: "Users", icon: Users },
  { href: "/admin/opportunities", label: "Opportunities", icon: Briefcase },
  { href: "/admin/applications", label: "Applications", icon: BarChart3 },
  { href: "/admin/reports", label: "Reports & moderation", icon: Flag },
  { href: "/admin/skills", label: "Skills taxonomy", icon: Wrench },
  { href: "/admin/project-ideas", label: "Project ideas", icon: Lightbulb },
  { href: "/admin/matching", label: "Matching & AI", icon: SlidersHorizontal },
  { href: "/admin/emails", label: "Email logs", icon: Mail },
  { href: "/admin/audit", label: "Audit logs", icon: FileSearch },
  { href: "/admin/notifications", label: "Notifications", icon: Bell },
  { href: "/admin/settings", label: "Settings", icon: Settings },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="admin" nav={nav} notificationsHref="/admin/notifications">{children}</AppShell>;
}
