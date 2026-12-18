import type { Role } from "./people";

export type GroupId = "learn" | "teach" | "institute";
export interface NavItem {
  to: string;
  labelKey: string;
}
export interface NavGroup {
  id: GroupId;
  labelKey: string;
  items: NavItem[];
}

/** Daily-use destinations shown first in the sidebar and on mobile bottom tabs. */
export const rolePrimaryNav: Record<Role, NavItem[]> = {
  learner: [
    { to: "/home", labelKey: "roleNav.dashboard" },
    { to: "/lessons", labelKey: "roleNav.lessons" },
    { to: "/active-quizzes", labelKey: "roleNav.quizzes" },
    { to: "/learn/gap", labelKey: "roleNav.plan" },
    { to: "/learn/coach", labelKey: "roleNav.askVidura" },
  ],
  instructor: [
    { to: "/teacher/attempts", labelKey: "roleNav.results" },
    { to: "/teacher/content", labelKey: "roleNav.content" },
    { to: "/teacher/analytics", labelKey: "roleNav.analytics" },
    { to: "/teacher/ai", labelKey: "roleNav.aiTools" },
    { to: "/student-directory", labelKey: "roleNav.studentDirectory" },
  ],
  trainingOfficer: [
    { to: "/school-admin", labelKey: "roleNav.home" },
    { to: "/school-admin/teachers", labelKey: "roleNav.teachers" },
    { to: "/school-admin/classes", labelKey: "roleNav.classes" },
    { to: "/school-admin/students", labelKey: "roleNav.students" },
    { to: "/school-admin/analytics", labelKey: "roleNav.analytics" },
  ],
};

/** Secondary destinations under More — all routes preserved. */
export const roleMoreNav: Record<Role, NavItem[]> = {
  learner: [
    { to: "/xr-store", labelKey: "roleNav.xrLabs" },
    { to: "/learn/flashcards", labelKey: "roleNav.flashcards" },
    { to: "/learn/micro", labelKey: "roleNav.reels" },
    { to: "/practice-journey", labelKey: "pages.practiceJourney" },
    { to: "/manuals", labelKey: "roleNav.ebooks" },
    { to: "/learn/analytics", labelKey: "roleNav.analytics" },
    { to: "/learn/activity", labelKey: "roleNav.activity" },
  ],
  instructor: [
    { to: "/practice-journey", labelKey: "pages.practiceJourney" },
    { to: "/xr-store", labelKey: "roleNav.xrLabs" },
    { to: "/teacher/activity", labelKey: "roleNav.activity" },
    { to: "/teacher/manuals", labelKey: "roleNav.ebooks" },
    { to: "/teacher/studio", labelKey: "roleNav.studio" },
    { to: "/teacher/coach/insights", labelKey: "roleNav.coachInsights" },
    { to: "/teacher/coach/shortcuts", labelKey: "roleNav.coachShortcuts" },
    { to: "/teacher/skills", labelKey: "roleNav.skills" },
    { to: "/teacher/sme", labelKey: "roleNav.sources" },
    { to: "/teacher/dct", labelKey: "roleNav.microPlanner" },
    { to: "/blocks", labelKey: "roleNav.blocks" },
  ],
  trainingOfficer: [
    { to: "/school-admin/activity", labelKey: "roleNav.activity" },
    { to: "/institution-detail", labelKey: "roleNav.institutionDetails" },
    { to: "/blocks", labelKey: "roleNav.blocks" },
    { to: "/lti-integration", labelKey: "roleNav.ltiConnection" },
    { to: "/institutions", labelKey: "roleNav.institutions" },
  ],
};

/** Full flat list (primary then more) — used for active-route matching and compatibility. */
export const roleNavItems: Record<Role, NavItem[]> = {
  learner: [...rolePrimaryNav.learner, ...roleMoreNav.learner],
  instructor: [...rolePrimaryNav.instructor, ...roleMoreNav.instructor],
  trainingOfficer: [...rolePrimaryNav.trainingOfficer, ...roleMoreNav.trainingOfficer],
};

export const navGroups: Record<GroupId, NavGroup> = {
  learn: {
    id: "learn",
    labelKey: "nav.learn",
    items: roleNavItems.learner,
  },
  teach: {
    id: "teach",
    labelKey: "nav.teach",
    items: roleNavItems.instructor,
  },
  institute: {
    id: "institute",
    labelKey: "nav.institute",
    items: roleNavItems.trainingOfficer,
  },
};

export const groupsForRole: Record<Role, GroupId[]> = {
  learner: ["learn"],
  instructor: ["teach"],
  trainingOfficer: ["institute"],
};

/** Mobile bottom tabs — keep to 5 daily destinations (Apple-minimal). */
export const learnerTabs = [
  { to: "/home", labelKey: "shared.learnerTabs.dashboard", icon: "LayoutDashboard" },
  { to: "/lessons", labelKey: "shared.learnerTabs.lessons", icon: "BookOpen" },
  { to: "/active-quizzes", labelKey: "shared.learnerTabs.quizzes", icon: "ClipboardList" },
  { to: "/learn/gap", labelKey: "shared.learnerTabs.plan", icon: "Map" },
  { to: "/learn/coach", labelKey: "shared.learnerTabs.coach", icon: "MessageCircle" },
] as const;

export const teacherTabs = [
  { to: "/teacher/attempts", labelKey: "shared.teacherTabs.results", icon: "ClipboardCheck" },
  { to: "/teacher/content", labelKey: "shared.teacherTabs.content", icon: "FileText" },
  { to: "/teacher/analytics", labelKey: "shared.teacherTabs.analytics", icon: "BarChart3" },
  { to: "/teacher/ai", labelKey: "shared.teacherTabs.ai", icon: "Sparkles" },
  { to: "/student-directory", labelKey: "shared.teacherTabs.directory", icon: "Users" },
] as const;

export const adminTabs = [
  { to: "/school-admin", labelKey: "SA-tabs.home", icon: "Building2" },
  { to: "/school-admin/teachers", labelKey: "SA-tabs.instructors", icon: "GraduationCap" },
  { to: "/school-admin/classes", labelKey: "SA-tabs.classes", icon: "Layers" },
  { to: "/school-admin/students", labelKey: "SA-tabs.students", icon: "Users" },
  { to: "/school-admin/analytics", labelKey: "SA-tabs.analytics", icon: "BarChart3" },
] as const;

export const roleHome: Record<Role, string> = {
  learner: "/home",
  instructor: "/teacher/attempts",
  trainingOfficer: "/school-admin",
};

export const accessPage = "/__prototype/access";

const validRoles: Role[] = ["learner", "instructor", "trainingOfficer"];

export function allowedFor(role: Role, path: string): boolean {
  if (!role || !validRoles.includes(role)) return false;
  if (
    path.startsWith("/school-admin") ||
    path.startsWith("/institution-detail") ||
    path.startsWith("/lti-integration") ||
    path.startsWith("/institutions") ||
    path.startsWith("/onboard") ||
    path.startsWith("/lti/register")
  )
    return role === "trainingOfficer";
  if (path.startsWith("/blocks")) return role !== "learner";
  if (path.startsWith("/teacher") || path.startsWith("/student-directory"))
    return role === "instructor";
  if (
    path.startsWith("/learn/") ||
    path.startsWith("/lessons") ||
    path.startsWith("/active-quizzes") ||
    path.startsWith("/quiz") ||
    path.startsWith("/manuals") ||
    path.startsWith("/read/manuals")
  )
    return role === "learner";
  return true;
}

export function isNavItemActive(pathname: string, to: string): boolean {
  if (pathname === to) return true;
  if (to === "/home" || to === "/school-admin") return false;
  return pathname.startsWith(`${to}/`);
}
