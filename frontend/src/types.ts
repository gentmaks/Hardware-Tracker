export interface Job {
  id: number;
  company: string;
  title: string;
  team: string | null;
  location: string | null;
  url: string;
  source: string;
  category: string;
  level: string;
  role_score: number;
  posted_at: string | null;
  first_seen_at: string;
  description_snippet: string | null;
  highlights: string[] | null;
  is_prestige: boolean;
  is_active: boolean;
}

export interface JobPage {
  total: number;
  items: Job[];
}

export type Status =
  | "saved"
  | "applied"
  | "in_progress"
  | "oa"
  | "technical_interview"
  | "onsite"
  | "hiring_manager"
  | "offer"
  | "rejected";

export const STATUS_ORDER: Status[] = [
  "saved",
  "applied",
  "in_progress",
  "oa",
  "technical_interview",
  "onsite",
  "hiring_manager",
  "offer",
  "rejected",
];

export const STATUS_LABELS: Record<Status, string> = {
  saved: "Saved",
  applied: "Applied",
  in_progress: "In Progress",
  oa: "OA",
  technical_interview: "Tech Interview",
  onsite: "Onsite",
  hiring_manager: "Hiring Mgr",
  offer: "Offer",
  rejected: "Rejected",
};

export interface StatusEvent {
  id: number;
  status: Status;
  note: string | null;
  occurred_at: string;
}

export interface Application {
  id: number;
  job_id: number | null;
  company: string;
  title: string;
  url: string | null;
  status: Status;
  resume_version: string | null;
  notes: string | null;
  applied_at: string | null;
  created_at: string;
  updated_at: string;
  history: StatusEvent[];
}

export interface SankeyData {
  nodes: { name: string }[];
  links: { source: string; target: string; value: number }[];
}

export interface StatsSummary {
  total_applications: number;
  by_status: Record<string, number>;
  per_week_last_8: { week_start: string; count: number }[];
  response_rate: number;
  active_applications: number;
}

export interface PrepQuestion {
  id: number;
  title: string;
  question_text: string | null;
  answer_notes: string | null;
  concepts: string[] | null;
  cluster: string | null;
  difficulty: string;
  confidence: number;
  times_reviewed: number;
  last_reviewed_at: string | null;
}

export interface DailyQuestion {
  day: string;
  completed: boolean;
  question: PrepQuestion;
}

export interface ConceptGraphNode {
  id: string;
  kind: "question" | "concept";
  name: string;
  cluster: string;
  confidence?: number;
  avg_confidence?: number;
  question_count?: number;
  difficulty?: string;
}

export interface ConceptGraph {
  nodes: ConceptGraphNode[];
  links: { source: string; target: string }[];
}
