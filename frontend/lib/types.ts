/** Types mirroring backend schemas (backend/app/schemas). */

export type Role = "submitter" | "student";

export interface StudentProfile {
  username: string;
  bio: string | null;
  university: string | null;
  degree: string | null;
  skills: string[];
  github_url: string | null;
  portfolio_url: string | null;
}

export interface Me {
  id: string;
  email: string;
  name: string;
  avatar_url: string | null;
  role: Role | null;
  email_notifications: boolean;
  student_profile: StudentProfile | null;
}

export interface ProjectSummary {
  slug: string;
  title: string;
  excerpt: string;
  technologies: string[];
  student: { username: string; name: string; avatar_url: string | null };
  problem: { slug: string; title: string };
  created_at: string;
}

export interface ProjectDetail {
  id: string;
  slug: string;
  title: string;
  description: string;
  technologies: string[];
  github_url: string | null;
  demo_url: string | null;
  other_links: { label: string; url: string }[];
  media_urls: string[];
  created_at: string;
  updated_at: string;
  student: { username: string; name: string; avatar_url: string | null };
  problem: { slug: string; title: string };
  is_owner: boolean;
}

/** GET /students/{username} — public, never contains email. */
export interface PublicStudent {
  username: string;
  name: string;
  avatar_url: string | null;
  bio: string | null;
  university: string | null;
  degree: string | null;
  skills: string[];
  github_url: string | null;
  portfolio_url: string | null;
  member_since: string;
  projects: ProjectSummary[];
}

// ---------------------------------------------------------------- problems

export interface Category {
  slug: string;
  name: string;
}

export type AnalysisStatus = "pending" | "processing" | "completed" | "failed";
export type Complexity = "easy" | "medium" | "hard";

export interface Analysis {
  status: AnalysisStatus;
  summary: string | null;
  possible_solutions: { title: string; description: string }[] | null;
  suggested_tech: { name: string; purpose: string }[] | null;
  implementation_approach: string | null;
  complexity: Complexity | null;
  complexity_reason: string | null;
  existing_solutions: { name: string; url: string; description: string }[] | null;
  resources: { title: string; url: string }[] | null;
  error: string | null;
  updated_at: string;
}

export interface ProblemDetail {
  id: string;
  slug: string;
  title: string;
  description: string;
  category: Category;
  wants_to_buy: boolean;
  estimated_budget: string | null;
  budget_currency: string;
  created_at: string;
  updated_at: string;
  submitter: { display_name: string };
  is_hidden: boolean;
  is_owner: boolean;
  analysis: Analysis | null;
  projects: ProjectSummary[];
  project_count: number;
}

export interface ProblemListItem {
  slug: string;
  title: string;
  excerpt: string;
  category: Category;
  complexity: Complexity | null;
  project_count: number;
  wants_to_buy: boolean;
  created_at: string;
}

export interface MyProblem extends ProblemListItem {
  analysis_status: AnalysisStatus | null;
  is_hidden: boolean;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: Me;
  is_new: boolean;
}
