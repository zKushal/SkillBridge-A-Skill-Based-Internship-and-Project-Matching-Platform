"use client";
import { AppShell, type NavItem } from "@/components/layout/app-shell";
import { Bell, Bookmark, Briefcase, CalendarDays, FileText, FolderKanban, LayoutDashboard, Lightbulb, MessageSquare, Search, Settings, Sparkles, Target, User, Wrench } from "lucide-react";

const nav: NavItem[] = [
  { href: "/student", label: "Dashboard", icon: LayoutDashboard },
  { href: "/student/profile", label: "My profile", icon: User },
  { href: "/student/skills", label: "My skills", icon: Wrench },
  { href: "/student/resumes", label: "Resumes", icon: FileText },
  { href: "/student/recommendations", label: "Recommended", icon: Sparkles },
  { href: "/opportunities", label: "Search opportunities", icon: Search },
  { href: "/student/saved", label: "Saved", icon: Bookmark },
  { href: "/student/applications", label: "Applications", icon: Briefcase },
  { href: "/student/interviews", label: "Interviews", icon: CalendarDays },
  { href: "/student/skill-gap", label: "Skill gap & roadmap", icon: Target },
  { href: "/student/project-ideas", label: "Project ideas", icon: Lightbulb },
  { href: "/student/projects", label: "Projects", icon: FolderKanban },
  { href: "/student/messages", label: "Messages", icon: MessageSquare },
  { href: "/student/notifications", label: "Notifications", icon: Bell },
  { href: "/student/settings", label: "Settings", icon: Settings },
];

export default function StudentLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="student" nav={nav} notificationsHref="/student/notifications">{children}</AppShell>;
}
