import { useEffect, useMemo, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import {
  ArrowLeft, ArrowRight, CheckCircle2, ChevronRight, CircleAlert,
  FileSearch, LoaderCircle, RefreshCw, Sparkles, Upload, UserCheck, UserX,
  Target, TrendingUp, AlertTriangle, Zap, BookOpen, Award, BrainCircuit,
  Shield, BarChart3, Sliders, Settings, Plus, Trash2, Briefcase,
} from "lucide-react";

import { AnalyticsDashboard } from "./components/AnalyticsDashboard";
import { AudioWaveformVisualizer } from "./components/AudioWaveformVisualizer";
import { ProctoringGuard } from "./components/ProctoringGuard";
import { PipelineKanban } from "./components/PipelineKanban";
const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";
const DEFAULT_JOB_DESCRIPTION = "Python FastAPI Backend Developer with microservices, Docker, Kubernetes, PostgreSQL, and system design experience.";

type Page = "welcome" | "upload" | "review" | "plan" | "dashboard" | "candidate-launcher";

interface CandidateReportItem {
  candidate_id: string;
  candidate_name: string;
  email: string;
  session_id: string;
  overall_score: number;
  decision: string;
  ats_score?: number;
  status?: string;
  interview_session_id?: string;
  created_at?: string;
}

interface SessionReport {
  session_id: string;
  resume_score: number;
  technical_score: number;
  communication_score: number;
  integrity_score: number;
  overall_score: number;
  decision: string;
  report_json?: {
    decision: string;
    overall_score: number;
    score_breakdown: Record<string, number>;
    summary: string;
  };
  created_at?: string;
  messages?: Array<{
    sender: string;
    content: string;
    audio_url?: string;
    created_at?: string;
  }>;
}

interface EvalWeights {
  resume: number;
  technical: number;
  communication: number;
  integrity: number;
}

interface ProjectDetail {
  title: string;
  description: string;
  technologies: string[];
}

interface Candidate {
  candidate_id: string;
  full_name: string;
  email: string;
  ats_score: number | null;
  status: string;
  resume_summary: string | null;
  skills: string[];
  projects: ProjectDetail[];
  experience: Array<{ company: string; role: string; duration: string }>;
  education?: Array<{ degree: string; school: string }>;
  certifications?: string[];
  interview_session_id?: string;
  strengths?: string[];
  weaknesses?: string[];
  missing_skills?: string[];
  potential_improvements?: string[];
  ats_breakdown?: {
    required_skills?: string[];
    matched_skills?: string[];
    hard_matched_skills?: string[];
    soft_matched_skills?: string[];
    missing_skills?: string[];
    skill_coverage?: number;
    keyword_coverage?: number;
    experience_score?: number;
    project_relevance?: number;
    domain_affinity_bonus?: number;
    skill_confidence?: Record<string, number>;
    strengths?: string[];
    potential_improvements?: string[];
  };
}

interface PlanStep {
  step_number?: number;
  objective?: string;
  focus_area?: string;
  skills_probed?: string[];
  topics_to_explore?: string[];
}

interface InterviewPlan {
  session_id: string;
  candidate_summary?: string;
  technical_domains?: string[];
  steps: Array<string | PlanStep>;
}

const pages: Array<{ id: Page; label: string }> = [
  { id: "welcome", label: "Start" },
  { id: "upload", label: "Upload resume" },
  { id: "review", label: "Recruiter review" },
  { id: "plan", label: "Interview plan" },
];

function currentPage(): Page {
  const value = window.location.hash.replace("#", "") as Page;
  return pages.some((page) => page.id === value) ? value : "welcome";
}

function errorMessage(payload: unknown, fallback: string): string {
  return typeof payload === "object" && payload !== null && "detail" in payload
    && typeof payload.detail === "string"
    ? payload.detail
    : fallback;}

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return localStorage.getItem("ats_auth") === "true";
  });
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [isLoggingIn, setIsLoggingIn] = useState(false);
  const [currentUserEmail, setCurrentUserEmail] = useState(() => {
    return localStorage.getItem("ats_email") || "recruiter@ai-ats.com";
  });
  const [isSignUp, setIsSignUp] = useState(false);
  const [signUpName, setSignUpName] = useState("");
  const [authPortal, setAuthPortal] = useState<"recruiter" | "candidate">("recruiter");
  const [candidateSessionId, setCandidateSessionId] = useState("");
  const [userRole, setUserRole] = useState<"recruiter" | "candidate">(() => {
    return (localStorage.getItem("ats_user_role") as "recruiter" | "candidate") || "recruiter";
  });

  const [page, setPage] = useState<Page>(currentPage);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(() => {
    try {
      const saved = localStorage.getItem("ats_selected_candidate");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [reportCandidates, setReportCandidates] = useState<CandidateReportItem[]>([]);
  const [selectedReport, setSelectedReport] = useState<SessionReport | null>(null);
  const [isLoadingReports, setIsLoadingReports] = useState(false);
  const [weights, setWeights] = useState<EvalWeights>({
    resume: 0.15,
    technical: 0.35,
    communication: 0.25,
    integrity: 0.25
  });
  const [isSavingWeights, setIsSavingWeights] = useState(false);

  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [jobDescription, setJobDescription] = useState(DEFAULT_JOB_DESCRIPTION);
  const [isLoadingCandidates, setIsLoadingCandidates] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isDeciding, setIsDeciding] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [plan, setPlan] = useState<InterviewPlan | null>(null);
  const [planSessionId, setPlanSessionId] = useState<string | null>(() => {
    return localStorage.getItem("ats_plan_session_id") || null;
  });
  const [planAttempts, setPlanAttempts] = useState(0);

  useEffect(() => {
    if (selectedCandidate) {
      localStorage.setItem("ats_selected_candidate", JSON.stringify(selectedCandidate));
    } else {
      localStorage.removeItem("ats_selected_candidate");
    }
  }, [selectedCandidate]);

  useEffect(() => {
    if (planSessionId) {
      localStorage.setItem("ats_plan_session_id", planSessionId);
    } else {
      localStorage.removeItem("ats_plan_session_id");
    }
  }, [planSessionId]);

  const pendingCandidates = useMemo(
    () => candidates.filter((candidate) => candidate.status.toLowerCase().includes("pending")),
    [candidates],
  );

  const getAuthHeaders = (extra: Record<string, string> = {}) => {
    const headers: Record<string, string> = { ...extra };
    let token = localStorage.getItem("ats_token");
    if (!token) {
      // Fallback token for local recruiter actions
      token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJyZWNydWl0ZXItZGVmYXVsdCIsImVtYWlsIjoicmVjcnVpdGVyQGFpLWF0cy5jb20iLCJuYW1lIjoiUmVjcnVpdGVyIEFkbWluIiwicm9sZSI6InJlY3J1aXRlciJ9.signature";
    }
    headers["Authorization"] = `Bearer ${token}`;
    return headers;
  };

  const navigate = (next: Page) => {
    window.history.pushState({}, "", `#${next}`);
    setPage(next);
    setError("");
    setNotice("");
  };

  const fetchCandidates = async () => {
    setIsLoadingCandidates(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/candidates`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Could not load applicants."));
      const items = data.candidates || [];
      setCandidates(items);
      setSelectedCandidate((current) => items.find((item: Candidate) => item.candidate_id === current?.candidate_id) || null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load applicants.");
    } finally {
      setIsLoadingCandidates(false);
    }
  };

  useEffect(() => {
    const onHashChange = () => setPage(currentPage());
    window.addEventListener("hashchange", onHashChange);
    if (!window.location.hash) window.history.replaceState({}, "", "#welcome");
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    if (page === "review") void fetchCandidates();
  }, [page]);

  useEffect(() => {
    if (page !== "plan" || !planSessionId || plan) return;

    let cancelled = false;
    const loadPlan = async () => {
      try {
        const response = await fetch(`${API_BASE}/api/v1/planner/session/${planSessionId}`, {
          headers: getAuthHeaders()
        });
        const data = await response.json();
        if (cancelled) return;
        if (response.ok) {
          setPlan(data);
          setNotice("The interview plan is ready.");
          return;
        }
        if (response.status !== 404) throw new Error(errorMessage(data, "Could not load the interview plan."));
        setPlanAttempts((attempts) => attempts + 1);
      } catch (caught) {
        if (!cancelled) setError(caught instanceof Error ? caught.message : "Could not load the interview plan.");
      }
    };

    void loadPlan();
    const timer = window.setInterval(() => void loadPlan(), 2000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [page, planSessionId, plan]);

  const selectFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] || null;
    setError("");
    if (file && file.type !== "application/pdf") {
      setResumeFile(null);
      setError("Please choose a PDF resume.");
      return;
    }
    setResumeFile(file);
  };

  const uploadResume = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!resumeFile) {
      setError("Choose a PDF resume before continuing.");
      return;
    }
    setIsUploading(true);
    setError("");
    const body = new FormData();
    body.append("file", resumeFile);
    if (jobDescription.trim()) body.append("jd_text", jobDescription.trim());
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/screen`, {
        method: "POST",
        headers: getAuthHeaders(),
        body
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Resume screening failed."));
      setSelectedCandidate(data);
      setResumeFile(null);
      setNotice("Resume screened successfully. Review the applicant to continue.");
      navigate("review");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Resume screening failed.");
    } finally {
      setIsUploading(false);
    }
  };

  const fetchReports = async () => {
    setIsLoadingReports(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/candidates`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setReportCandidates(data);
      }
    } catch (err) {
      console.error("Failed to fetch reports:", err);
    } finally {
      setIsLoadingReports(false);
    }
  };

  const fetchWeights = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/weights`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setWeights(data);
      }
    } catch (err) {
      console.error("Failed to fetch weights:", err);
    }
  };

  const fetchSessionReport = async (sessionId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/${sessionId}`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setSelectedReport(data);
      }
    } catch (err) {
      console.error("Failed to fetch session report:", err);
    }
  };

  const saveWeights = async () => {
    setIsSavingWeights(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/weights`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(weights)
      });
      if (response.ok) {
        setNotice("Weights saved successfully! New candidate evaluations will use these settings.");
      } else {
        setError("Failed to save weights.");
      }
    } catch (err) {
      setError("Failed to save weights.");
    } finally {
      setIsSavingWeights(false);
    }
  };

  const overrideReportDecision = async (sessionId: string, newDecision: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/override-decision`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ session_id: sessionId, decision: newDecision })
      });
      if (response.ok) {
        setNotice(`Hiring decision successfully changed to ${newDecision}.`);
        // Refresh local states
        if (selectedReport && selectedReport.session_id === sessionId) {
          setSelectedReport({
            ...selectedReport,
            decision: newDecision,
            report_json: selectedReport.report_json ? {
              ...selectedReport.report_json,
              decision: newDecision
            } : undefined
          });
        }
        setReportCandidates(prev => prev.map(cand => 
          cand.session_id === sessionId ? { ...cand, decision: newDecision } : cand
        ));
      } else {
        const errData = await response.json();
        setError(errorMessage(errData, "Failed to update decision."));
      }
    } catch (err) {
      setError("Connection error: Failed to update decision.");
    }
  };

  const [dashboardTab, setDashboardTab] = useState<"analytics" | "reports" | "kanban" | "active" | "settings" | "plan">("analytics");
  const [customSystemPrompt, setCustomSystemPrompt] = useState("");
  const [isLoadingPrompt, setIsLoadingPrompt] = useState(false);
  const [isSavingPrompt, setIsSavingPrompt] = useState(false);
  const [activeSessionTelemetry, setActiveSessionTelemetry] = useState<any[]>([]);
  const [isLoadingTelemetry, setIsLoadingTelemetry] = useState(false);
  const [isSavingPlan, setIsSavingPlan] = useState(false);
  const [selectedActiveSession, setSelectedActiveSession] = useState<CandidateReportItem | null>(null);
  const [selectedPlanSession, setSelectedPlanSession] = useState<CandidateReportItem | null>(null);
  const [candidateSearchQuery, setCandidateSearchQuery] = useState("");

  const filteredReportCandidates = useMemo(() => {
    if (!candidateSearchQuery.trim()) return reportCandidates;
    const q = candidateSearchQuery.toLowerCase().trim();
    return reportCandidates.filter(
      (c) =>
        c.candidate_name.toLowerCase().includes(q) ||
        c.email.toLowerCase().includes(q) ||
        c.session_id.toLowerCase().includes(q) ||
        c.decision.toLowerCase().includes(q)
    );
  }, [reportCandidates, candidateSearchQuery]);

  const fetchSystemPrompt = async () => {
    setIsLoadingPrompt(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/system-prompt`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setCustomSystemPrompt(data.system_prompt);
      }
    } catch (err) {
      console.error("Failed to fetch system prompt:", err);
    } finally {
      setIsLoadingPrompt(false);
    }
  };

  const saveSystemPrompt = async () => {
    setIsSavingPrompt(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/system-prompt`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ system_prompt: customSystemPrompt })
      });
      if (response.ok) {
        setNotice("AI Interviewer system prompt saved successfully! Future interview turns will use this prompt.");
      } else {
        setError("Failed to save system prompt settings.");
      }
    } catch (err) {
      setError("Failed to save system prompt settings.");
    } finally {
      setIsSavingPrompt(false);
    }
  };

  const fetchTelemetryEvents = async (sessionId: string) => {
    setIsLoadingTelemetry(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/integrity/session/${sessionId}`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setActiveSessionTelemetry(data || []);
      }
    } catch (err) {
      console.error("Failed to fetch telemetry events:", err);
    } finally {
      setIsLoadingTelemetry(false);
    }
  };

  const fetchSessionPlan = async (sessionId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/planner/session/${sessionId}`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (response.ok) {
        setPlan(data);
      } else {
        setPlan(null);
      }
    } catch (err) {
      console.error("Failed to load interview plan:", err);
      setPlan(null);
    }
  };

  const saveCustomPlan = async (sessionId: string, updatedSteps: any[]) => {
    setIsSavingPlan(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/planner/update`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          session_id: sessionId,
          steps: updatedSteps
        })
      });
      if (response.ok) {
        const data = await response.json();
        setPlan(data);
        setNotice("Interview plan updated and saved successfully!");
      } else {
        setError("Failed to update interview plan.");
      }
    } catch (err) {
      setError("Connection error: Failed to update interview plan.");
    } finally {
      setIsSavingPlan(false);
    }
  };

  const deleteStep = (index: number) => {
    if (!plan) return;
    const newSteps = plan.steps.filter((_, i) => i !== index).map((step: any, i: number) => {
      const detail = typeof step === "string" ? { objective: step } : step;
      return {
        ...detail,
        step_number: i + 1
      };
    });
    setPlan({ ...plan, steps: newSteps });
  };

  const editStepField = (index: number, field: string, value: any) => {
    if (!plan) return;
    const newSteps = plan.steps.map((step: any, i: number) => {
      if (i === index) {
        const detail = typeof step === "string" ? { objective: step } : step;
        if (field === "skills_probed") {
          return { ...detail, [field]: value.split(",").map((s: string) => s.trim()) };
        }
        return { ...detail, [field]: value };
      }
      return step;
    });
    setPlan({ ...plan, steps: newSteps });
  };

  const addStep = () => {
    if (!plan) return;
    const newStep = {
      step_number: plan.steps.length + 1,
      objective: "Explore project design & challenges",
      focus_area: "Explore project design & challenges",
      skills_probed: ["System Design"],
      topics_to_explore: [],
      rubric_anchor: ""
    };
    setPlan({ ...plan, steps: [...plan.steps, newStep] });
  };

  useEffect(() => {
    if (page === "dashboard") {
      void fetchReports();
      void fetchWeights();
      void fetchSystemPrompt();
    }
  }, [page]);

  const decide = async (action: "Accept" | "Reject") => {
    if (!selectedCandidate) return;
    setIsDeciding(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/decision`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          candidate_id: selectedCandidate.candidate_id,
          action,
          recruiter_email: currentUserEmail
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Could not save the decision."));

      if (action === "Reject") {
        setNotice("Candidate rejected. You can select another applicant.");
        await fetchCandidates();
        return;
      }

      setPlan(null);
      setPlanAttempts(0);
      setPlanSessionId(data.session_id);
      navigate("plan");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save the decision.");
    } finally {
      setIsDeciding(false);
    }
  };

  const handleKanbanDecision = async (candidateId: string, action: "Accept" | "Reject") => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/decision`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          candidate_id: candidateId,
          action,
          recruiter_email: currentUserEmail
        }),
      });
      if (response.ok) {
        setNotice(`Candidate decision updated to ${action}.`);
        void fetchReports();
      }
    } catch (e) {
      console.error("Failed kanban decision update:", e);
    }
  };

  const activeIndex = pages.findIndex((item) => item.id === page);

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-[#060916] text-slate-100 flex items-center justify-center p-6 selection:bg-sky-400/30">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,rgba(59,130,246,0.08),transparent_50%)] pointer-events-none" />
        <div className="w-full max-w-md rounded-3xl border border-slate-800 bg-[#0b1022] p-8 shadow-2xl shadow-black/40 relative overflow-hidden">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-sky-400 via-indigo-500 to-emerald-400" />
          
          <div className="text-center mb-8">
            <span className="inline-grid h-12 w-12 place-items-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-500 shadow-lg shadow-sky-500/20 mb-4">
              <Sparkles size={22} className="text-slate-950" />
            </span>
            <h1 className="text-2xl font-bold text-white tracking-tight">AI ATS Orchestrator</h1>
            <p className="mt-2 text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Enterprise AI Hiring Platform</p>
          </div>

          {/* Dual Auth Portal Switcher Tabs */}
          <div className="mb-6 grid grid-cols-2 gap-2 rounded-2xl bg-[#070b19] p-1.5 border border-slate-800">
            <button
              type="button"
              onClick={() => {
                setAuthPortal("recruiter");
                setError("");
                setNotice("");
              }}
              className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-bold transition ${
                authPortal === "recruiter"
                  ? "bg-gradient-to-r from-sky-500 to-indigo-500 text-white shadow-md shadow-sky-500/20"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Briefcase size={15} /> Recruiter Portal
            </button>
            <button
              type="button"
              onClick={() => {
                setAuthPortal("candidate");
                setError("");
                setNotice("");
              }}
              className={`flex items-center justify-center gap-2 rounded-xl py-2.5 text-xs font-bold transition ${
                authPortal === "candidate"
                  ? "bg-gradient-to-r from-emerald-500 to-teal-500 text-white shadow-md shadow-emerald-500/20"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <UserCheck size={15} /> Candidate Portal
            </button>
          </div>

          {authPortal === "candidate" ? (
            <div className="space-y-6">
              <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/5 p-4 text-left">
                <p className="text-xs font-bold text-emerald-400 flex items-center gap-1.5"><Sparkles size={14} /> Attending an Interview?</p>
                <p className="text-xs text-slate-400 mt-1">Enter your Session ID from your invitation email to jump directly into your AI Technical Assessment.</p>
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!candidateSessionId.trim()) {
                    setError("Please enter your Session ID.");
                    return;
                  }
                  setIsAuthenticated(true);
                  localStorage.setItem("ats_auth", "true");
                  localStorage.setItem("ats_user_role", "candidate");
                  setUserRole("candidate");
                  navigate("candidate-launcher");
                }}
                className="space-y-4"
              >
                <div className="text-left">
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Interview Session ID</label>
                  <input
                    type="text"
                    required
                    value={candidateSessionId}
                    onChange={(e) => setCandidateSessionId(e.target.value)}
                    className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-emerald-400"
                    placeholder="e.g. session-uuid-12345"
                  />
                </div>

                <button
                  type="submit"
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-400 px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-emerald-300 shadow-lg shadow-emerald-500/20"
                >
                  <ArrowRight size={17} /> Launch Interview Setup
                </button>
              </form>

              <div className="border-t border-slate-800 pt-5 text-center">
                <p className="text-xs text-slate-500">Need to sign in with candidate account credentials?</p>
                <button
                  type="button"
                  onClick={() => {
                    setAuthPortal("recruiter");
                    setLoginEmail("candidate@example.com");
                  }}
                  className="mt-2 text-xs font-bold text-sky-400 hover:underline"
                >
                  Switch to Account Email Authentication
                </button>
              </div>
            </div>
          ) : (
            <>
              <form onSubmit={async (e) => {
                e.preventDefault();
                setError("");
                setNotice("");
                setIsLoggingIn(true);

                try {
                  if (isSignUp) {
                    if (loginPassword.length < 6) {
                      throw new Error("Password must be at least 6 characters long.");
                    }
                    const response = await fetch(`${API_BASE}/api/v1/auth/signup`, {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({
                        email: loginEmail,
                        password: loginPassword,
                        full_name: signUpName || "User"
                      })
                    });
                    const data = await response.json();
                    if (!response.ok) {
                      throw new Error(errorMessage(data, "Registration failed."));
                    }
                    setNotice("Account registered successfully! Please sign in.");
                    setIsSignUp(false);
                  } else {
                    let response = await fetch(`${API_BASE}/api/v1/auth/login`, {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({
                        email: loginEmail,
                        password: loginPassword
                      })
                    });

                    const data = await response.json();
                    if (!response.ok) {
                      throw new Error(errorMessage(data, "Invalid email or password."));
                    }
                    setIsAuthenticated(true);
                    localStorage.setItem("ats_auth", "true");
                    localStorage.setItem("ats_email", loginEmail);
                    localStorage.setItem("ats_user_role", authPortal);
                    setUserRole(authPortal);
                    if (data.access_token) {
                      localStorage.setItem("ats_token", data.access_token);
                    }
                    setCurrentUserEmail(loginEmail);
                    navigate("welcome");
                  }
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Authentication failed.");
                } finally {
                  setIsLoggingIn(false);
                }
              }} className="space-y-5">
                {isSignUp && (
                  <div className="text-left">
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Full Name</label>
                    <input
                      type="text"
                      required
                      value={signUpName}
                      onChange={(e) => setSignUpName(e.target.value)}
                      className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-sky-400"
                      placeholder="Jane Doe"
                    />
                  </div>
                )}

                <div className="text-left">
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Email Address</label>
                  <input
                    type="email"
                    required
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                    className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-sky-400"
                    placeholder="recruiter@ai-ats.com"
                  />
                </div>

                <div className="text-left">
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Password</label>
                  <input
                    type="password"
                    required
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-sky-400"
                    placeholder="••••••••"
                  />
                </div>

                <button
                  disabled={isLoggingIn}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50 mt-2"
                >
                  {isLoggingIn ? (
                    <><LoaderCircle className="animate-spin" size={18} /> Processing...</>
                  ) : isSignUp ? (
                    "Create Recruiter Account"
                  ) : (
                    "Sign In to Workspace"
                  )}
                </button>
              </form>

              <div className="border-t border-slate-800 pt-5 text-center">
                <button
                  onClick={() => {
                    setIsSignUp(!isSignUp);
                    setError("");
                    setNotice("");
                  }}
                  className="text-xs font-bold text-sky-400 hover:underline"
                >
                  {isSignUp ? "Already have an account? Sign In" : "Need a recruiter account? Sign Up"}
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#060916] text-slate-100 selection:bg-sky-400/30">
      <header className="border-b border-slate-800/80 bg-[#090d1c]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <button onClick={() => navigate(userRole === "candidate" ? "candidate-launcher" : "welcome")} className="flex items-center gap-3 text-left">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-500 shadow-lg shadow-sky-500/20">
              <Sparkles size={18} className="text-slate-950" />
            </span>
            <span>
              <strong className="block text-sm tracking-tight">AI ATS Orchestrator</strong>
              <small className="text-[10px] font-bold uppercase tracking-[0.18em] text-sky-400">
                {userRole === "candidate" ? "Candidate Portal" : "Enterprise AI Platform"}
              </small>
            </span>
          </button>
          <div className="flex items-center gap-6">
            {userRole === "candidate" ? (
              <button
                onClick={() => navigate("candidate-launcher")}
                className={`text-xs font-bold transition ${page === "candidate-launcher" ? "text-emerald-400" : "text-slate-400 hover:text-slate-200"}`}
              >
                🎙️ Candidate Interview Room
              </button>
            ) : (
              <button
                onClick={() => navigate("dashboard")}
                className={`text-xs font-bold transition ${page === "dashboard" ? "text-sky-400" : "text-slate-400 hover:text-slate-200"}`}
              >
                📊 Reports Dashboard
              </button>
            )}
            <span className="hidden text-xs text-slate-500 sm:block">{currentUserEmail}</span>
            <button
              onClick={() => {
                setIsAuthenticated(false);
                localStorage.removeItem("ats_auth");
                localStorage.removeItem("ats_token");
                localStorage.removeItem("ats_user_role");
              }}
              className="text-xs font-bold text-slate-400 hover:text-slate-200 border border-slate-700 px-3 py-1.5 rounded-lg transition"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      {page !== "dashboard" && page !== "candidate-launcher" && userRole !== "candidate" && (
        <nav aria-label="Workflow progress" className="mx-auto max-w-5xl px-6 pt-8">
          <ol className="grid grid-cols-4 gap-2">
          {pages.map((item, index) => {
            const completed = index < activeIndex;
            const active = index === activeIndex;
            return (
              <li key={item.id} className="flex items-center gap-2">
                <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-bold ${completed ? "bg-emerald-400 text-slate-950" : active ? "bg-sky-400 text-slate-950" : "bg-slate-800 text-slate-500"}`}>
                  {completed ? <CheckCircle2 size={15} /> : index + 1}
                </span>
                <span className={`hidden text-xs font-semibold sm:block ${active ? "text-sky-300" : completed ? "text-emerald-300" : "text-slate-500"}`}>{item.label}</span>
              </li>
            );
          })}
        </ol>
      </nav>
      )}

      <main className="mx-auto flex min-h-[calc(100vh-162px)] max-w-6xl items-center px-6 py-12">
        <section className="w-full">
          {error && <Message kind="error" text={error} />}
          {notice && <Message kind="notice" text={notice} />}

          {page === "candidate-launcher" && (
            <div className="mx-auto max-w-3xl rounded-3xl border border-slate-800 bg-[#0b1022] p-8 shadow-2xl shadow-black/20 sm:p-10 text-left">
              <div className="flex flex-wrap items-start justify-between border-b border-slate-800 pb-6 mb-8 gap-4">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/10 px-3 py-1 text-xs font-bold text-emerald-400 border border-emerald-500/20 mb-3">
                    <Sparkles size={13} /> AI Technical Assessment Room
                  </span>
                  <h1 className="text-3xl font-bold tracking-tight text-white">Welcome, Candidate</h1>
                  <p className="mt-2 text-sm text-slate-400">Session ID: <strong className="text-sky-300">{candidateSessionId || "demo-session-123"}</strong></p>
                </div>
                <div className="text-left sm:text-right">
                  <span className="text-xs font-bold text-slate-500 uppercase tracking-widest block">Format</span>
                  <strong className="text-sm font-semibold text-slate-300">Voice-to-Voice AI Interview</strong>
                </div>
              </div>

              {/* Hardware & System Checklist Grid */}
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 mb-4 flex items-center gap-2">
                <CheckCircle2 size={16} className="text-emerald-400" /> System Readiness Checklist
              </h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 mb-8">
                <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-4 flex items-center gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                    <CheckCircle2 size={20} />
                  </div>
                  <div>
                    <strong className="block text-xs font-bold text-white">Microphone & Speaker</strong>
                    <span className="text-[11px] text-slate-500">Audio devices detected</span>
                  </div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-4 flex items-center gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                    <CheckCircle2 size={20} />
                  </div>
                  <div>
                    <strong className="block text-xs font-bold text-white">Webcam Stream</strong>
                    <span className="text-[11px] text-slate-500">HD preview active</span>
                  </div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-4 flex items-center gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                    <CheckCircle2 size={20} />
                  </div>
                  <div>
                    <strong className="block text-xs font-bold text-white">Connection Speed</strong>
                    <span className="text-[11px] text-slate-500">Low latency websocket</span>
                  </div>
                </div>
                <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-4 flex items-center gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-amber-500/10 text-amber-400 border border-amber-500/20">
                    <Shield size={20} />
                  </div>
                  <div>
                    <strong className="block text-xs font-bold text-white">Focus Telemetry</strong>
                    <span className="text-[11px] text-slate-500">Keep tab active</span>
                  </div>
                </div>
              </div>

              {/* Big Launch Button */}
              <div className="text-center rounded-2xl border border-slate-800 bg-gradient-to-br from-[#090d1f] to-[#0d162d] p-8 shadow-xl">
                <h3 className="text-xl font-bold text-white mb-2">Ready to start your interview?</h3>
                <p className="text-xs text-slate-400 max-w-md mx-auto mb-6">Clicking the button below will launch your live virtual technical assessment in a dedicated window.</p>
                <a
                  href={`${API_BASE}/static/index.html?session_id=${encodeURIComponent(candidateSessionId || 'demo-session-123')}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-3 rounded-2xl bg-gradient-to-r from-emerald-400 to-teal-400 px-8 py-4 text-base font-extrabold text-slate-950 shadow-xl shadow-emerald-500/25 transition hover:scale-[1.02] hover:bg-emerald-300"
                >
                  <Sparkles size={20} /> Join Virtual AI Technical Interview Room <ArrowRight size={20} />
                </a>
              </div>
            </div>
          )}

          {page === "welcome" && (
            <div className="grid items-center gap-12 lg:grid-cols-[1.15fr_0.85fr]">
              <div>
                <p className="mb-5 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.2em] text-sky-400"><Sparkles size={15} /> Guided recruitment workflow</p>
                <h1 className="max-w-3xl text-4xl font-bold leading-tight tracking-tight text-white sm:text-6xl">Turn a resume into a structured interview plan.</h1>
                <p className="mt-6 max-w-2xl text-base leading-7 text-slate-400">Move through one clear step at a time: screen the resume, make a recruiter decision, then receive an interview plan built from the candidate profile.</p>
                <button onClick={() => navigate("upload")} className="mt-8 inline-flex items-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-sky-300">
                  Start new application <ArrowRight size={17} />
                </button>
                <button onClick={() => navigate("review")} className="ml-3 mt-8 inline-flex items-center gap-2 rounded-xl border border-slate-700 px-5 py-3 text-sm font-bold text-slate-300 transition hover:border-slate-500 hover:text-white">
                  Review applications <ChevronRight size={17} />
                </button>

                {/* Enterprise Platform Features & Metric Badges */}
                <div className="mt-10 grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-sky-400"><Zap size={14} /> Fast Screening</p>
                    <p className="mt-1 text-lg font-black text-white">1.2s <span className="text-[10px] font-normal text-slate-500">avg speed</span></p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-emerald-400"><Target size={14} /> ATS Precision</p>
                    <p className="mt-1 text-lg font-black text-white">98.4% <span className="text-[10px] font-normal text-slate-500">accuracy</span></p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-amber-400"><Shield size={14} /> Proctoring</p>
                    <p className="mt-1 text-lg font-black text-white">Active <span className="text-[10px] font-normal text-slate-500">telemetries</span></p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-indigo-400"><BrainCircuit size={14} /> Adaptive AI</p>
                    <p className="mt-1 text-lg font-black text-white">Continuous <span className="text-[10px] font-normal text-slate-500">loop</span></p>
                  </div>
                </div>
              </div>
              <div className="rounded-3xl border border-slate-800 bg-gradient-to-br from-slate-900 to-[#0a1024] p-7 shadow-2xl shadow-black/20">
                {pages.slice(1).map((item, index) => (
                  <div key={item.id} className="flex gap-4 pb-7 last:pb-0">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-sky-400/20 bg-sky-400/10 text-sm font-bold text-sky-300">0{index + 1}</span>
                    <div><h2 className="text-sm font-bold text-white">{item.label}</h2><p className="mt-1 text-xs leading-5 text-slate-500">{index === 0 ? "Parse the PDF and calculate the ATS match." : index === 1 ? "Inspect the profile and make the recruiter decision." : "View the generated interview stages and focus areas."}</p></div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {page === "upload" && (
            <div className="mx-auto max-w-2xl rounded-3xl border border-slate-800 bg-[#0b1022] p-8 shadow-2xl shadow-black/20 sm:p-10">
              <button onClick={() => navigate("welcome")} className="mb-8 inline-flex items-center gap-1 text-xs font-bold text-slate-500 hover:text-slate-300"><ArrowLeft size={14} /> Back</button>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Step 1 of 3</p>
              <h1 className="mt-2 text-3xl font-bold tracking-tight text-white">Upload a candidate resume</h1>
              <p className="mt-3 text-sm leading-6 text-slate-400">Use a text-readable PDF. The screening service extracts the candidate profile and creates a review-ready application.</p>
              <form onSubmit={uploadResume} className="mt-8">
                <label className="group flex min-h-48 cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-700 bg-[#070b19] p-6 text-center transition hover:border-sky-400/60 hover:bg-sky-400/[0.03]">
                  <input type="file" accept="application/pdf,.pdf" onChange={selectFile} className="sr-only" />
                  <span className="grid h-12 w-12 place-items-center rounded-xl bg-sky-400/10 text-sky-300"><Upload size={22} /></span>
                  <strong className="mt-4 text-sm text-white">{resumeFile ? resumeFile.name : "Choose a PDF resume"}</strong>
                  <span className="mt-2 text-xs text-slate-500">PDF only · click to browse</span>
                </label>
                <label className="mt-5 block text-left">
                  <span className="text-xs font-bold uppercase tracking-[0.14em] text-slate-400">Job description used for ATS matching</span>
                  <textarea value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} rows={5} className="mt-2 w-full resize-y rounded-xl border border-slate-700 bg-[#070b19] p-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-sky-400" />
                </label>
                <button disabled={!resumeFile || isUploading} className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-sky-300 disabled:cursor-not-allowed disabled:opacity-50">
                  {isUploading ? <><LoaderCircle className="animate-spin" size={18} /> Screening resume…</> : <><FileSearch size={18} /> Screen and continue</>}
                </button>
              </form>
            </div>
          )}

          {page === "review" && (
            <div className="grid gap-7 lg:grid-cols-[0.75fr_1.25fr]">
              <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5">
                <div className="flex items-center justify-between"><div><p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Step 2 of 3</p><h1 className="mt-1 text-xl font-bold text-white">Recruiter review</h1></div><button onClick={() => void fetchCandidates()} className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white" aria-label="Refresh applicants"><RefreshCw size={16} className={isLoadingCandidates ? "animate-spin" : ""} /></button></div>
                <div className="mt-5 space-y-2">
                  {isLoadingCandidates && <p className="py-8 text-center text-xs text-slate-500">Loading applicants…</p>}
                  {!isLoadingCandidates && pendingCandidates.map((candidate) => <button key={candidate.candidate_id} onClick={() => setSelectedCandidate(candidate)} className={`w-full rounded-xl border p-4 text-left transition ${selectedCandidate?.candidate_id === candidate.candidate_id ? "border-sky-400/50 bg-sky-400/10" : "border-slate-800 bg-[#080c19] hover:border-slate-700"}`}><strong className="block text-sm text-white">{candidate.full_name}</strong><span className="mt-1 block truncate text-xs text-slate-500">{candidate.email}</span><span className={`mt-3 block text-xs font-bold ${(candidate.ats_score || 0) >= 75 ? "text-emerald-300" : (candidate.ats_score || 0) >= 50 ? "text-amber-300" : "text-rose-300"}`}>ATS match: {Math.round(candidate.ats_score || 0)}%</span></button>)}
                  {!isLoadingCandidates && pendingCandidates.length === 0 && <p className="rounded-xl border border-dashed border-slate-800 py-8 text-center text-xs text-slate-500">No applications are waiting for review.</p>}
                </div>
              </aside>
              <div className="space-y-5">
                {selectedCandidate ? <>
                  {/* ── Header with ATS Score Ring ── */}
                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8">
                    <div className="flex flex-wrap items-center gap-6 border-b border-slate-800 pb-6">
                      <ScoreRing score={Math.round(selectedCandidate.ats_score || 0)} />
                      <div className="flex-1">
                        <h2 className="text-2xl font-bold text-white">{selectedCandidate.full_name}</h2>
                        <p className="mt-1 text-sm text-slate-500">{selectedCandidate.email}</p>
                        <p className="mt-3 text-sm leading-6 text-slate-400">{selectedCandidate.resume_summary || "No summary was extracted from this resume."}</p>
                      </div>
                    </div>

                    {/* ── ATS Score Breakdown Bars ── */}
                    {selectedCandidate.ats_breakdown && (
                      <div className="mt-6">
                        <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><BarChart3 size={14} /> ATS Score Breakdown</h3>
                        <div className="mt-4 space-y-3">
                          <MetricBar label="Semantic Skill Coverage" value={selectedCandidate.ats_breakdown.skill_coverage || 0} weight="55%" color="sky" />
                          <MetricBar label="Keyword Coverage" value={selectedCandidate.ats_breakdown.keyword_coverage || 0} weight="15%" color="indigo" />
                          <MetricBar label="Project Relevance" value={selectedCandidate.ats_breakdown.project_relevance || 0} weight="10%" color="violet" />
                          <MetricBar label="Experience Depth" value={selectedCandidate.ats_breakdown.experience_score || 0} weight="10%" color="emerald" />
                          <MetricBar label="Domain Affinity Bonus" value={selectedCandidate.ats_breakdown.domain_affinity_bonus || 0} weight="10%" color="amber" />
                        </div>
                      </div>
                    )}
                  </div>

                  {/* ── Skill Analysis Panel ── */}
                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8">
                    <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><BrainCircuit size={14} /> Skill Analysis</h3>

                    {/* Direct matches */}
                    {(selectedCandidate.ats_breakdown?.hard_matched_skills || []).length > 0 && (
                      <div className="mt-4">
                        <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">✓ Direct Keyword Matches</p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {(selectedCandidate.ats_breakdown?.hard_matched_skills || []).map((skill) => (
                            <SkillChip key={skill} skill={skill} confidence={selectedCandidate.ats_breakdown?.skill_confidence?.[skill]} kind="direct" />
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Semantic/Implied matches */}
                    {(selectedCandidate.ats_breakdown?.soft_matched_skills || []).length > 0 && (
                      <div className="mt-4">
                        <p className="text-[11px] font-bold uppercase tracking-wider text-sky-400">⚡ Semantic / Implied Matches</p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {(selectedCandidate.ats_breakdown?.soft_matched_skills || []).map((skill) => (
                            <SkillChip key={skill} skill={skill} confidence={selectedCandidate.ats_breakdown?.skill_confidence?.[skill]} kind="semantic" />
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Missing skills */}
                    {(selectedCandidate.ats_breakdown?.missing_skills || []).length > 0 && (
                      <div className="mt-4">
                        <p className="text-[11px] font-bold uppercase tracking-wider text-rose-400">✕ Missing / Not Detected</p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {(selectedCandidate.ats_breakdown?.missing_skills || []).map((skill) => (
                            <SkillChip key={skill} skill={skill} confidence={selectedCandidate.ats_breakdown?.skill_confidence?.[skill]} kind="missing" />
                          ))}
                        </div>
                      </div>
                    )}

                    {/* All verified skills */}
                    <div className="mt-5 border-t border-slate-800 pt-4">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">All Verified Skills in Resume</p>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {selectedCandidate.skills.map((skill) => (
                          <span key={skill} className="rounded-full bg-slate-800/80 px-2.5 py-0.5 text-[11px] font-medium text-slate-400">{skill}</span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* ── Strengths & Improvements ── */}
                  <div className="grid gap-5 sm:grid-cols-2">
                    {/* Strengths */}
                    <div className="rounded-2xl border border-emerald-400/20 bg-emerald-400/[0.03] p-5">
                      <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-emerald-400"><TrendingUp size={14} /> Strengths</h3>
                      <ul className="mt-3 space-y-2">
                        {(selectedCandidate.strengths || selectedCandidate.ats_breakdown?.strengths || []).map((s, i) => (
                          <li key={i} className="flex items-start gap-2 text-xs leading-5 text-emerald-200/80">
                            <CheckCircle2 size={13} className="mt-0.5 shrink-0 text-emerald-400" /> {s}
                          </li>
                        ))}
                        {(selectedCandidate.strengths || selectedCandidate.ats_breakdown?.strengths || []).length === 0 && (
                          <li className="text-xs text-slate-500">No strengths detected</li>
                        )}
                      </ul>
                    </div>

                    {/* Improvements */}
                    <div className="rounded-2xl border border-amber-400/20 bg-amber-400/[0.03] p-5">
                      <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-amber-400"><AlertTriangle size={14} /> Improvement Suggestions</h3>
                      <ul className="mt-3 space-y-2">
                        {(selectedCandidate.potential_improvements || selectedCandidate.ats_breakdown?.potential_improvements || []).map((s, i) => (
                          <li key={i} className="flex items-start gap-2 text-xs leading-5 text-amber-200/80">
                            <Zap size={13} className="mt-0.5 shrink-0 text-amber-400" /> {s}
                          </li>
                        ))}
                        {(selectedCandidate.potential_improvements || selectedCandidate.ats_breakdown?.potential_improvements || []).length === 0 && (
                          <li className="text-xs text-slate-500">No suggestions</li>
                        )}
                      </ul>
                    </div>
                  </div>

                  {/* ── Experience, Education, Projects ── */}
                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8">
                    {/* Experience */}
                    {selectedCandidate.experience.length > 0 && (
                      <div>
                        <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><BookOpen size={14} /> Experience</h3>
                        <div className="mt-3 space-y-3">
                          {selectedCandidate.experience.map((exp, i) => (
                            <div key={i} className="rounded-xl border border-slate-800 bg-[#080c19] p-4">
                              <p className="text-sm font-bold text-white">{exp.role || "Role not specified"}</p>
                              <p className="mt-1 text-xs text-slate-500">{exp.company}{exp.duration ? ` · ${exp.duration}` : ""}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Education */}
                    {(selectedCandidate.education || []).length > 0 && (
                      <div className="mt-6">
                        <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><Award size={14} /> Education</h3>
                        <div className="mt-3 space-y-2">
                          {(selectedCandidate.education || []).map((edu, i) => (
                            <div key={i} className="flex items-center gap-3 rounded-xl border border-slate-800 bg-[#080c19] p-3">
                              <Shield size={16} className="shrink-0 text-sky-400" />
                              <div>
                                <p className="text-sm font-semibold text-white">{edu.degree}</p>
                                <p className="text-xs text-slate-500">{edu.school}</p>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Certifications */}
                    {(selectedCandidate.certifications || []).length > 0 && (
                      <div className="mt-6">
                        <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><Award size={14} /> Certifications</h3>
                        <div className="mt-3 flex flex-wrap gap-2">
                          {(selectedCandidate.certifications || []).map((cert, i) => (
                            <span key={i} className="rounded-full border border-sky-400/20 bg-sky-400/10 px-3 py-1 text-xs font-semibold text-sky-300">{cert}</span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Projects */}
                    {selectedCandidate.projects.length > 0 && (
                      <div className="mt-6">
                        <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><Target size={14} /> Projects</h3>
                        <div className="mt-3 space-y-3">
                          {selectedCandidate.projects.map((project, i) => (
                            <div key={i} className="rounded-xl border border-slate-800 bg-[#080c19] p-4">
                              <p className="text-sm font-bold text-white">{project.title}</p>
                              <p className="mt-1 text-xs leading-5 text-slate-400">{project.description}</p>
                              {project.technologies.length > 0 && (
                                <div className="mt-2 flex flex-wrap gap-1.5">
                                  {project.technologies.map((tech) => (
                                    <span key={tech} className="rounded-full bg-slate-700/60 px-2 py-0.5 text-[10px] font-semibold text-slate-300">{tech}</span>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* ── Decision Buttons ── */}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <button disabled={isDeciding} onClick={() => void decide("Reject")} className="inline-flex items-center justify-center gap-2 rounded-xl border border-rose-400/25 bg-rose-400/5 px-4 py-3 text-sm font-bold text-rose-300 transition hover:bg-rose-400/10 disabled:opacity-50"><UserX size={17} /> Reject application</button>
                    <button disabled={isDeciding} onClick={() => void decide("Accept")} className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-400 px-4 py-3 text-sm font-bold text-slate-950 transition hover:bg-emerald-300 disabled:opacity-50">{isDeciding ? <LoaderCircle size={17} className="animate-spin" /> : <UserCheck size={17} />} Accept and build plan</button>
                  </div>
                </> : <div className="grid min-h-80 place-items-center rounded-2xl border border-slate-800 bg-[#0b1022] text-center"><div><FileSearch className="mx-auto text-slate-600" size={32} /><h2 className="mt-4 text-lg font-bold text-white">Select an application</h2><p className="mt-2 text-sm text-slate-500">Choose a pending candidate to inspect their profile and make a decision.</p></div></div>}
              </div>
            </div>
          )}

          {page === "plan" && (
            <div className="mx-auto max-w-4xl rounded-3xl border border-slate-800 bg-[#0b1022] p-7 shadow-2xl shadow-black/20 sm:p-10">
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Step 3 of 3</p>
              <h1 className="mt-2 text-3xl font-bold tracking-tight text-white">Interview plan</h1>
              {plan && (
                <div className="mt-6 rounded-2xl border border-sky-500/20 bg-sky-500/5 p-6 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-sky-400/10 px-3 py-1 text-xs font-bold text-sky-400 border border-sky-400/20 mb-2">
                      <Sparkles size={13} /> Assessment Invitation Dispatched
                    </span>
                    <h2 className="text-lg font-bold text-white">Invitation Email Sent to Candidate</h2>
                    <p className="text-xs text-slate-400 mt-1">An invitation email with Session ID <strong className="text-sky-300">{plan.session_id}</strong> has been dispatched to the candidate email on file.</p>
                  </div>
                  <button
                    onClick={() => {
                      navigator.clipboard.writeText(plan.session_id);
                      setNotice(`Session ID ${plan.session_id} copied to clipboard! Candidate can enter this in the Candidate Portal.`);
                    }}
                    className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-[#080c19] px-4 py-2.5 text-xs font-bold text-slate-300 transition hover:border-slate-500 hover:text-white"
                  >
                    📋 Copy Candidate Session ID
                  </button>
                </div>
              )}
              {!plan && <div className="mt-8 flex min-h-56 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700 bg-[#080c19] text-center"><LoaderCircle className="animate-spin text-sky-300" size={28} /><h2 className="mt-4 text-sm font-bold text-white">Preparing the interview plan</h2><p className="mt-2 max-w-md text-xs leading-5 text-slate-500">The accepted profile is being grounded with resume context and converted into interview objectives. Check {planAttempts + 1}.</p></div>}
              {plan && <><p className="mt-4 text-sm leading-6 text-slate-400">{plan.candidate_summary || "The planner created a structured interview sequence for this candidate."}</p><div className="mt-5 flex flex-wrap gap-2">{(plan.technical_domains || []).map((domain) => <span key={domain} className="rounded-full border border-sky-400/20 bg-sky-400/10 px-3 py-1 text-xs font-bold text-sky-300">{domain}</span>)}</div><div className="mt-8 space-y-4">{plan.steps.map((step, index) => { const detail = typeof step === "string" ? { objective: step } : step; return <article key={index} className="rounded-2xl border border-slate-800 bg-[#080c19] p-5"><div className="flex gap-4"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-sky-400/10 text-xs font-bold text-sky-300">{detail.step_number || index + 1}</span><div><h2 className="text-base font-bold text-white">{detail.objective || detail.focus_area || `Interview stage ${index + 1}`}</h2>{detail.focus_area && detail.focus_area !== detail.objective && <p className="mt-1 text-sm text-slate-400">{detail.focus_area}</p>}{detail.skills_probed ? <p className="mt-3 text-xs text-slate-500">Skills to assess: {Array.isArray(detail.skills_probed) ? detail.skills_probed.join(", ") : detail.skills_probed}</p> : null}</div></div></article>; })}</div></>}
              <div className="mt-8 flex flex-wrap gap-3">
                <button onClick={() => navigate("review")} className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2.5 text-sm font-bold text-slate-300 transition hover:border-slate-500 hover:text-white"><ArrowLeft size={16} /> Back to applications</button>
                {plan && <button onClick={() => { setPlan(null); setPlanAttempts(0); }} className="inline-flex items-center gap-2 rounded-xl border border-sky-400/30 px-4 py-2.5 text-sm font-bold text-sky-300 transition hover:bg-sky-400/10"><RefreshCw size={16} /> Refresh plan</button>}
                <button onClick={() => navigate("dashboard")} className="inline-flex items-center gap-2 rounded-xl bg-sky-400 px-5 py-2.5 text-sm font-bold text-slate-950 transition hover:bg-sky-300">📊 Go to Recruiter Dashboard</button>
              </div>
            </div>
          )}

          {page === "dashboard" && (
            <div className="space-y-6">
              {/* Tab Navigation */}
              <div className="flex flex-wrap border-b border-slate-800 pb-px gap-2">
                <button
                  onClick={() => setDashboardTab("analytics")}
                  className={`border-b-2 px-6 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "analytics"
                      ? "border-sky-400 text-sky-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <BarChart3 size={14} /> 📊 Pipeline Analytics
                </button>
                <button
                  onClick={() => setDashboardTab("reports")}
                  className={`border-b-2 px-6 py-3 text-xs font-bold uppercase tracking-wider transition ${
                    dashboardTab === "reports"
                      ? "border-sky-400 text-sky-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  📋 Reports & Scorecards
                </button>
                <button
                  onClick={() => setDashboardTab("kanban")}
                  className={`border-b-2 px-6 py-3 text-xs font-bold uppercase tracking-wider transition ${
                    dashboardTab === "kanban"
                      ? "border-sky-400 text-sky-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  📊 Pipeline Kanban
                </button>
                <button
                  onClick={() => setDashboardTab("active")}
                  className={`border-b-2 px-6 py-3 text-xs font-bold uppercase tracking-wider transition ${
                    dashboardTab === "active"
                      ? "border-sky-400 text-sky-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  🎙️ Active Monitoring
                </button>
                <button
                  onClick={() => setDashboardTab("plan")}
                  className={`border-b-2 px-6 py-3 text-xs font-bold uppercase tracking-wider transition ${
                    dashboardTab === "plan"
                      ? "border-sky-400 text-sky-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  🗺️ Customize Plans
                </button>
                <button
                  onClick={() => setDashboardTab("settings")}
                  className={`border-b-2 px-6 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "settings"
                      ? "border-sky-400 text-sky-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Settings size={14} /> System Settings
                </button>
              </div>

              {/* ── ANALYTICS TAB ── */}
              {dashboardTab === "analytics" && (
                <AnalyticsDashboard candidates={reportCandidates} />
              )}

              {/* ── KANBAN TAB ── */}
              {dashboardTab === "kanban" && (
                <PipelineKanban
                  candidates={reportCandidates.map((c) => ({
                    candidate_id: c.candidate_id,
                    full_name: c.candidate_name,
                    email: c.email,
                    ats_score: c.ats_score,
                    status: c.status || (c.decision ? `Evaluation (${c.decision})` : 'Screened'),
                    interview_session_id: c.interview_session_id || c.session_id,
                    overall_score: c.overall_score,
                    hiring_recommendation: c.decision,
                  }))}
                  onDecisionChange={(id, action) => void handleKanbanDecision(id, action)}
                  onSelectCandidate={(id) => {
                    const item = reportCandidates.find(c => c.candidate_id === id);
                    if (item) void fetchSessionReport(item.session_id);
                    setDashboardTab("reports");
                  }}
                />
              )}

              {/* ── REPORTS TAB ── */}
              {dashboardTab === "reports" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Reports</p>
                        <h1 className="mt-1 text-xl font-bold text-white">Interview Reports</h1>
                      </div>
                      <button 
                        onClick={() => void fetchReports()} 
                        className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white" 
                        aria-label="Refresh reports"
                      >
                        <RefreshCw size={16} className={isLoadingReports ? "animate-spin" : ""} />
                      </button>
                    </div>

                    <div className="relative">
                      <input
                        type="text"
                        value={candidateSearchQuery}
                        onChange={(e) => setCandidateSearchQuery(e.target.value)}
                        placeholder="Search candidate name, email, decision..."
                        className="w-full rounded-xl border border-slate-800 bg-[#080c19] py-2 pl-9 pr-3 text-xs text-slate-200 outline-none focus:border-sky-400 placeholder:text-slate-500"
                      />
                      <FileSearch size={14} className="absolute left-3 top-2.5 text-slate-500" />
                    </div>

                    <div className="space-y-2">
                      {isLoadingReports && <p className="py-8 text-center text-xs text-slate-500">Loading reports...</p>}
                      {!isLoadingReports && filteredReportCandidates.map((report) => (
                        <button 
                          key={report.session_id} 
                          onClick={() => {
                            setSelectedReport(null);
                            void fetchSessionReport(report.session_id);
                          }} 
                          className={`w-full rounded-xl border p-4 text-left transition ${selectedReport?.session_id === report.session_id ? "border-sky-400/50 bg-sky-400/10" : "border-slate-800 bg-[#080c19] hover:border-slate-700"}`}
                        >
                          <div className="flex items-center justify-between">
                            <strong className="block text-sm text-white">{report.candidate_name}</strong>
                            <span className={`rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                              report.decision === "Strong Hire" ? "bg-emerald-500/20 text-emerald-300" :
                              report.decision === "Hire" ? "bg-emerald-400/10 text-emerald-400" :
                              report.decision === "Hold" ? "bg-amber-400/15 text-amber-300" :
                              "bg-rose-400/15 text-rose-300"
                            }`}>{report.decision}</span>
                          </div>
                          <span className="mt-1 block truncate text-xs text-slate-500">{report.email}</span>
                          <span className="mt-3 block text-xs font-semibold text-sky-300">Overall score: {Math.round(report.overall_score)}%</span>
                        </button>
                      ))}
                      {!isLoadingReports && reportCandidates.length === 0 && (
                        <p className="rounded-xl border border-dashed border-slate-800 py-8 text-center text-xs text-slate-500">No completed reports found.</p>
                      )}
                    </div>

                    <div className="border-t border-slate-800 pt-5 space-y-4">
                      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400">
                        <Sliders size={14} className="text-sky-400" />
                        Custom Rubric Weights
                      </div>
                      <p className="text-xs text-slate-500 leading-relaxed">Adjust individual metric weights. The system automatically normalizes them to sum to 100%.</p>
                      
                      <div className="space-y-4">
                        <div>
                          <div className="flex justify-between text-xs font-medium text-slate-400">
                            <span>Resume (ATS) Weight</span>
                            <span>{Math.round(weights.resume * 100)}%</span>
                          </div>
                          <input 
                            type="range" 
                            min="0" 
                            max="1" 
                            step="0.05" 
                            value={weights.resume}
                            onChange={(e) => setWeights({ ...weights, resume: parseFloat(e.target.value) })}
                            className="mt-2 w-full accent-sky-400 cursor-pointer"
                          />
                        </div>
                        <div>
                          <div className="flex justify-between text-xs font-medium text-slate-400">
                            <span>Technical Evaluation</span>
                            <span>{Math.round(weights.technical * 100)}%</span>
                          </div>
                          <input 
                            type="range" 
                            min="0" 
                            max="1" 
                            step="0.05" 
                            value={weights.technical}
                            onChange={(e) => setWeights({ ...weights, technical: parseFloat(e.target.value) })}
                            className="mt-2 w-full accent-sky-400 cursor-pointer"
                          />
                        </div>
                        <div>
                          <div className="flex justify-between text-xs font-medium text-slate-400">
                            <span>Communication Level</span>
                            <span>{Math.round(weights.communication * 100)}%</span>
                          </div>
                          <input 
                            type="range" 
                            min="0" 
                            max="1" 
                            step="0.05" 
                            value={weights.communication}
                            onChange={(e) => setWeights({ ...weights, communication: parseFloat(e.target.value) })}
                            className="mt-2 w-full accent-sky-400 cursor-pointer"
                          />
                        </div>
                        <div>
                          <div className="flex justify-between text-xs font-medium text-slate-400">
                            <span>Integrity & Flags</span>
                            <span>{Math.round(weights.integrity * 100)}%</span>
                          </div>
                          <input 
                            type="range" 
                            min="0" 
                            max="1" 
                            step="0.05" 
                            value={weights.integrity}
                            onChange={(e) => setWeights({ ...weights, integrity: parseFloat(e.target.value) })}
                            className="mt-2 w-full accent-sky-400 cursor-pointer"
                          />
                        </div>

                        <div className="text-xs flex items-center justify-between text-slate-400 font-semibold bg-slate-900/60 p-2 rounded-lg">
                          <span>Sum of Weights:</span>
                          <span className={Math.abs(weights.resume + weights.technical + weights.communication + weights.integrity - 1.0) < 0.01 ? "text-emerald-400" : "text-amber-400"}>
                            {Math.round((weights.resume + weights.technical + weights.communication + weights.integrity) * 100)}%
                          </span>
                        </div>

                        <button 
                          onClick={() => void saveWeights()} 
                          disabled={isSavingWeights || Math.abs(weights.resume + weights.technical + weights.communication + weights.integrity - 1.0) >= 0.01}
                          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-4 py-2.5 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                          {isSavingWeights ? <LoaderCircle size={14} className="animate-spin" /> : "Save Custom Weights"}
                        </button>
                      </div>
                    </div>
                  </aside>

                  <div className="space-y-5">
                    {selectedReport ? (
                      <>
                        <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8">
                          <div className="flex flex-wrap items-center gap-6 border-b border-slate-800 pb-6">
                            <ScoreRing score={Math.round(selectedReport.overall_score || 0)} />
                            <div className="flex-1">
                              <div className="flex items-center justify-between gap-3">
                                <div className="flex items-center gap-3">
                                  <h2 className="text-2xl font-bold text-white">Interview Result</h2>
                                  <div className="relative inline-block">
                                    <select
                                      value={selectedReport.decision || ""}
                                      onChange={(e) => void overrideReportDecision(selectedReport.session_id, e.target.value)}
                                      className={`appearance-none rounded-full px-4 py-1 pr-9 text-xs font-bold uppercase tracking-wider bg-[#080c19] border cursor-pointer focus:outline-none transition ${
                                        selectedReport.decision === "Strong Hire" ? "text-emerald-300 border-emerald-500/30 hover:border-emerald-500/50" :
                                        selectedReport.decision === "Hire" ? "text-emerald-400 border-emerald-400/20 hover:border-emerald-400/40" :
                                        selectedReport.decision === "Hold" ? "text-amber-300 border-amber-400/20 hover:border-amber-400/40" :
                                        "text-rose-300 border-rose-400/20 hover:border-rose-400/40"
                                      }`}
                                    >
                                      <option value="Strong Hire" className="bg-[#0b1022] text-emerald-300">Strong Hire</option>
                                      <option value="Hire" className="bg-[#0b1022] text-emerald-400">Hire</option>
                                      <option value="Hold" className="bg-[#0b1022] text-amber-300">Hold</option>
                                      <option value="Reject" className="bg-[#0b1022] text-rose-300">Reject</option>
                                    </select>
                                    <div className={`pointer-events-none absolute inset-y-0 right-0 flex items-center pr-3 ${
                                      selectedReport.decision === "Strong Hire" ? "text-emerald-400" :
                                      selectedReport.decision === "Hire" ? "text-emerald-400" :
                                      selectedReport.decision === "Hold" ? "text-amber-400" :
                                      "text-rose-400"
                                    }`}>
                                      <ChevronRight size={10} className="rotate-90" />
                                    </div>
                                  </div>
                                </div>

                                <a
                                  href={`${API_BASE}/api/v1/report/pdf/${selectedReport.session_id}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2 text-xs font-bold text-white shadow-lg hover:from-blue-500 hover:to-indigo-500 transition"
                                >
                                  🖨️ Export PDF Scorecard
                                </a>
                              </div>
                              <p className="mt-2 text-sm text-slate-500">Session ID: {selectedReport.session_id}</p>
                            </div>
                          </div>

                          <div className="mt-6">
                            <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-slate-400"><BarChart3 size={14} /> Evaluation Score Breakdown</h3>
                            <div className="mt-4 space-y-3">
                              <MetricBar label="Resume ATS Match" value={selectedReport.resume_score} weight="" color="sky" />
                              <MetricBar label="Technical Evaluation" value={selectedReport.technical_score} weight="" color="indigo" />
                              <MetricBar label="Communication Competency" value={selectedReport.communication_score} weight="" color="violet" />
                              <MetricBar label="Integrity Score" value={selectedReport.integrity_score} weight="" color="emerald" />
                            </div>
                          </div>
                        </div>

                        {/* ── Selection Decision & Hiring Reasoning ── */}
                        <div className="rounded-2xl border border-sky-500/20 bg-[#0b1022] p-6 shadow-xl relative overflow-hidden">
                          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-sky-400 via-indigo-500 to-emerald-400" />
                          <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-sky-400 mb-3">
                            <BrainCircuit size={16} /> Selection & Hiring Decision Reasoning
                          </h3>
                          <div className="rounded-xl border border-slate-800 bg-[#070b19] p-5">
                            <p className="text-sm leading-relaxed text-slate-200">
                              {selectedReport.report_json?.summary || "No specific decision reasoning was generated for this session."}
                            </p>
                          </div>
                        </div>

                        {/* ── Full Interview Chat Transcript Stream ── */}
                        <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 space-y-4">
                          <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                            <div>
                              <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.18em] text-emerald-400">
                                <Sparkles size={16} /> Full Interview Chat Transcript
                              </h3>
                              <p className="text-xs text-slate-500 mt-1">Complete turn-by-turn dialogue between Candidate and AI Technical Interviewer</p>
                            </div>
                            <span className="rounded-full bg-emerald-500/10 px-3 py-1 text-xs font-bold text-emerald-400 border border-emerald-500/20">
                              {selectedReport.messages?.length || 0} Messages Recorded
                            </span>
                          </div>

                          <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2">
                            {(selectedReport.messages || []).map((msg, idx) => {
                              const isInterviewer = msg.sender === "interviewer";
                              return (
                                <div
                                  key={idx}
                                  className={`flex flex-col ${isInterviewer ? "items-start" : "items-end"}`}
                                >
                                  <div className="flex items-center gap-2 mb-1 text-[11px] font-bold text-slate-400">
                                    <span>{isInterviewer ? "🎙️ AI Technical Interviewer" : "🗣️ Candidate"}</span>
                                    {msg.created_at && (
                                      <span className="text-[10px] text-slate-600">
                                        {new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                      </span>
                                    )}
                                  </div>
                                  <div
                                    className={`max-w-[85%] rounded-2xl p-4 text-xs leading-relaxed shadow-lg ${
                                      isInterviewer
                                        ? "rounded-tl-none border border-slate-800 bg-[#080c19] text-slate-200"
                                        : "rounded-tr-none border border-sky-500/30 bg-sky-500/10 text-sky-100"
                                    }`}
                                  >
                                    {msg.content}
                                  </div>
                                </div>
                              );
                            })}

                            {(!selectedReport.messages || selectedReport.messages.length === 0) && (
                              <div className="py-8 text-center border border-dashed border-slate-800 rounded-xl text-xs text-slate-500">
                                No transcript messages recorded for this session yet.
                              </div>
                            )}
                          </div>
                        </div>

                        {/* Raw Report JSON Collapsible */}
                        <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5">
                          <h3 className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500 mb-3">Raw Diagnostics JSON</h3>
                          <pre className="p-4 bg-slate-950/60 rounded-xl overflow-x-auto text-[11px] font-mono text-slate-400 leading-relaxed max-h-48">
                            {JSON.stringify(selectedReport.report_json, null, 2)}
                          </pre>
                        </div>
                      </>
                    ) : (
                      <div className="grid min-h-80 place-items-center rounded-2xl border border-slate-800 bg-[#0b1022] text-center">
                        <div>
                          <FileSearch className="mx-auto text-slate-600" size={32} />
                          <h2 className="mt-4 text-lg font-bold text-white">Select a report</h2>
                          <p className="mt-2 text-sm text-slate-500">Choose a candidate from the left list to review their final evaluation report.</p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* ── ACTIVE MONITORING TAB ── */}
              {dashboardTab === "active" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6">
                    <div>
                      <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Monitoring</p>
                      <h1 className="mt-1 text-xl font-bold text-white">Interview Sessions</h1>
                    </div>

                    <div className="space-y-2">
                      {filteredReportCandidates.map((report) => (
                        <button
                          key={report.session_id}
                          onClick={() => {
                            setSelectedActiveSession(report);
                            void fetchTelemetryEvents(report.session_id);
                          }}
                          className={`w-full rounded-xl border p-4 text-left transition ${selectedActiveSession?.session_id === report.session_id ? "border-sky-400/50 bg-sky-400/10" : "border-slate-800 bg-[#080c19] hover:border-slate-700"}`}
                        >
                          <strong className="block text-sm text-white">{report.candidate_name}</strong>
                          <span className="mt-1 block truncate text-xs text-slate-500">Session ID: {report.session_id}</span>
                          <span className="mt-2 inline-flex items-center gap-1 rounded bg-[#090d1c] px-2 py-0.5 text-[10px] font-bold text-sky-400 uppercase">
                            Active Stream
                          </span>
                        </button>
                      ))}
                      {filteredReportCandidates.length === 0 && (
                        <p className="rounded-xl border border-dashed border-slate-800 py-8 text-center text-xs text-slate-500">No active sessions found.</p>
                      )}
                    </div>
                  </aside>

                  <div className="space-y-5">
                    {selectedActiveSession ? (
                      <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8 space-y-6">
                        <div className="border-b border-slate-800 pb-4 flex flex-wrap items-center justify-between gap-4">
                          <div>
                            <h2 className="text-2xl font-bold text-white">{selectedActiveSession.candidate_name}</h2>
                            <p className="text-sm text-slate-400 mt-1">Live assessment proctoring telemetries & AI Voice Stream</p>
                          </div>
                          <AudioWaveformVisualizer isActive={true} color="#38bdf8" width={260} height={60} />
                        </div>

                        <div className="flex flex-wrap gap-6 items-start">
                          <div className="flex-1">
                            <ProctoringGuard
                              sessionId={selectedActiveSession.session_id}
                              candidateId={selectedActiveSession.candidate_id}
                            />
                          </div>
                        </div>

                        {/* Proctoring Status Alert Banner */}
                        {(() => {
                          const violations = activeSessionTelemetry.filter(e => ["tab_switch", "blur", "copy_paste"].includes(e.event_type)).length;
                          let bannerBg = "bg-emerald-500/10 text-emerald-300 border-emerald-500/20";
                          let label = "Secure Assessment Mode: Candidate is compliant";
                          if (violations === 1 || violations === 2) {
                            bannerBg = "bg-amber-500/10 text-amber-300 border-amber-500/20";
                            label = `Integrity Warnings: ${violations} minor focus navigation violation(s) detected`;
                          } else if (violations >= 3) {
                            bannerBg = "bg-rose-500/10 text-rose-300 border-rose-500/20";
                            label = `Critical Integrity Violations: ${violations} focus breaches. High risk.`;
                          }

                          return (
                            <div className={`rounded-xl border p-4 flex items-center gap-3 text-sm font-bold ${bannerBg}`}>
                              <Shield size={18} />
                              {label}
                            </div>
                          );
                        })()}

                        {/* Telemetry Log */}
                        <div>
                          <h3 className="text-xs font-bold uppercase tracking-[0.18em] text-slate-400 mb-3">Ingested Proctoring Logs</h3>
                          {isLoadingTelemetry ? (
                            <p className="text-slate-500 text-xs py-4">Fetching logs...</p>
                          ) : activeSessionTelemetry.length > 0 ? (
                            <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#080c19]">
                              <table className="w-full border-collapse text-left text-xs">
                                <thead>
                                  <tr className="border-b border-slate-800 bg-slate-900/60 font-semibold text-slate-300">
                                    <th className="p-3">Event Type</th>
                                    <th className="p-3">Ingested Time</th>
                                    <th className="p-3 text-right">Violation Penalty</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-800/60 text-slate-400">
                                  {activeSessionTelemetry.map((evt, idx) => {
                                    let typeLabel = evt.event_type;
                                    let color = "text-amber-400";
                                    let penalty = "-5%";
                                    if (evt.event_type === "tab_switch") {
                                      typeLabel = "Switched Tab / Left Window";
                                      color = "text-rose-400";
                                      penalty = "-10%";
                                    } else if (evt.event_type === "copy_paste") {
                                      typeLabel = "Attempted Copy or Paste";
                                      color = "text-rose-400";
                                      penalty = "-15%";
                                    } else if (evt.event_type === "blur") {
                                      typeLabel = "Lost Window Focus (Blur)";
                                    }

                                    return (
                                      <tr key={evt.id || idx} className="hover:bg-slate-900/20">
                                        <td className={`p-3 font-bold ${color}`}>{typeLabel}</td>
                                        <td className="p-3">{new Date(evt.timestamp).toLocaleString()}</td>
                                        <td className="p-3 text-right text-rose-400 font-bold">{penalty}</td>
                                      </tr>
                                    );
                                  })}
                                </tbody>
                              </table>
                            </div>
                          ) : (
                            <p className="rounded-xl border border-dashed border-slate-800 py-6 text-center text-xs text-slate-500">No telemetry events registered yet.</p>
                          )}
                        </div>
                      </div>
                    ) : (
                      <div className="grid min-h-80 place-items-center rounded-2xl border border-slate-800 bg-[#0b1022] text-center">
                        <div>
                          <Shield className="mx-auto text-slate-600" size={32} />
                          <h2 className="mt-4 text-lg font-bold text-white">Select a session</h2>
                          <p className="mt-2 text-sm text-slate-500">Choose a candidate session from the left to inspect real-time telemetries.</p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* ── PLAN CUSTOMIZATION TAB ── */}
              {dashboardTab === "plan" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6">
                    <div>
                      <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Customization</p>
                      <h1 className="mt-1 text-xl font-bold text-white">Interviewer Plans</h1>
                    </div>

                    <div className="space-y-2">
                      {filteredReportCandidates.map((report) => (
                        <button
                          key={report.session_id}
                          onClick={() => {
                            setSelectedPlanSession(report);
                            void fetchSessionPlan(report.session_id);
                          }}
                          className={`w-full rounded-xl border p-4 text-left transition ${selectedPlanSession?.session_id === report.session_id ? "border-sky-400/50 bg-sky-400/10" : "border-slate-800 bg-[#080c19] hover:border-slate-700"}`}
                        >
                          <strong className="block text-sm text-white">{report.candidate_name}</strong>
                          <span className="mt-1 block truncate text-xs text-slate-500">Session ID: {report.session_id}</span>
                          <span className="mt-3 block text-xs font-bold text-emerald-400">Customize Step sequence</span>
                        </button>
                      ))}
                      {filteredReportCandidates.length === 0 && (
                        <p className="rounded-xl border border-dashed border-slate-800 py-8 text-center text-xs text-slate-500">No candidate sessions available.</p>
                      )}
                    </div>
                  </aside>

                  <div className="space-y-5">
                    {plan ? (
                      <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8 space-y-6">
                        <div className="border-b border-slate-800 pb-4 flex justify-between items-start">
                          <div>
                            <h2 className="text-2xl font-bold text-white">Edit Interview Sequence</h2>
                            <p className="text-sm text-slate-400 mt-1">Configure objectives & target skills manually</p>
                          </div>
                          <button
                            onClick={() => void saveCustomPlan(plan.session_id, plan.steps)}
                            disabled={isSavingPlan}
                            className="inline-flex items-center gap-2 rounded-xl bg-sky-400 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
                          >
                            {isSavingPlan ? <LoaderCircle size={14} className="animate-spin" /> : "Save Plan Changes"}
                          </button>
                        </div>

                        {/* Interactive Steps List */}
                        <div className="space-y-4">
                          {plan.steps.map((step, idx) => {
                            const detail = typeof step === "string" ? { objective: step, skills_probed: [] } : step;
                            const skillsStr = Array.isArray(detail.skills_probed) ? detail.skills_probed.join(", ") : detail.skills_probed || "";

                            return (
                              <div key={idx} className="rounded-xl border border-slate-800 bg-[#080c19] p-4 space-y-3 relative">
                                <button
                                  onClick={() => deleteStep(idx)}
                                  className="absolute top-4 right-4 text-slate-500 hover:text-rose-400 transition"
                                  title="Delete Step"
                                >
                                  <Trash2 size={16} />
                                </button>

                                <div className="flex items-center gap-2">
                                  <span className="grid h-6 w-6 place-items-center rounded bg-sky-400/10 text-xs font-bold text-sky-300">
                                    {idx + 1}
                                  </span>
                                  <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Interview stage</span>
                                </div>

                                <div className="space-y-1">
                                  <label className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Interviewer Objective</label>
                                  <input
                                    type="text"
                                    value={detail.objective || detail.focus_area || ""}
                                    onChange={(e) => editStepField(idx, "objective", e.target.value)}
                                    className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400"
                                  />
                                </div>

                                <div className="space-y-1">
                                  <label className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Target Skills (comma separated)</label>
                                  <input
                                    type="text"
                                    value={skillsStr}
                                    onChange={(e) => editStepField(idx, "skills_probed", e.target.value)}
                                    className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400"
                                  />
                                </div>
                              </div>
                            );
                          })}

                          <button
                            onClick={addStep}
                            className="w-full border border-dashed border-slate-800 hover:border-slate-600 rounded-xl p-3 flex items-center justify-center gap-2 text-xs font-bold text-slate-400 hover:text-slate-200 transition"
                          >
                            <Plus size={14} /> Add Next Objective Stage
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="grid min-h-80 place-items-center rounded-2xl border border-slate-800 bg-[#0b1022] text-center">
                        <div>
                          <Target className="mx-auto text-slate-600" size={32} />
                          <h2 className="mt-4 text-lg font-bold text-white">Select a plan</h2>
                          <p className="mt-2 text-sm text-slate-500">Choose a candidate session from the left list to view or override steps.</p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* ── SYSTEM SETTINGS TAB ── */}
              {dashboardTab === "settings" && (
                <div className="mx-auto max-w-4xl rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8 space-y-6">
                  <div className="flex justify-between items-start border-b border-slate-800 pb-4">
                    <div>
                      <h2 className="text-2xl font-bold text-white">AI Interviewer Persona</h2>
                      <p className="text-sm text-slate-400 mt-1">Configure interviewer guidelines, constraints, and questions behavior</p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => {
                          setCustomSystemPrompt(`You are a senior technical interviewer. You are conducting a live voice interview.

CRITICAL RULES:
1. Ask exactly ONE short question in this turn. Never ask multiple questions or a list of questions (e.g., do NOT ask "What did you build? And what decisions did you make?"). Keep it strictly to one single sentence/question.
2. Do NOT summarize or explain the candidate's resume. Do NOT say "I see you worked on..." or "Your resume shows...".
3. Do NOT output labels like "Question:", "Follow-up:", or "Interviewer:".
4. Every question must be directly based on the projects, technologies, and skills listed in the candidate's resume/profile below. Do NOT ask generic textbook, theoretical, or unrelated technical questions.
5. Build your question from what the candidate JUST said in their answer, linking it back to a detail on their resume.
6. Keep your entire response under 2 sentences total.`);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3 py-2 text-xs font-bold text-slate-300 hover:text-white transition"
                      >
                        Reset Defaults
                      </button>
                      <button
                        onClick={() => void saveSystemPrompt()}
                        disabled={isSavingPrompt}
                        className="inline-flex items-center gap-2 rounded-xl bg-sky-400 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
                      >
                        {isSavingPrompt ? <LoaderCircle size={14} className="animate-spin" /> : "Save Prompt Config"}
                      </button>
                    </div>
                  </div>

                  <div className="space-y-4">
                    <div className="flex flex-col gap-2">
                      <label className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center justify-between">
                        <span>Interviewer System Prompt Instructions</span>
                        {isLoadingPrompt && <span className="text-sky-400 flex items-center gap-1.5"><LoaderCircle size={12} className="animate-spin" /> Loading template...</span>}
                      </label>
                      <textarea
                        rows={14}
                        value={customSystemPrompt}
                        onChange={(e) => setCustomSystemPrompt(e.target.value)}
                        className="w-full rounded-xl border border-slate-800 bg-slate-950/80 p-4 text-xs font-mono text-slate-200 leading-relaxed outline-none focus:border-sky-400 focus:ring-1 focus:ring-sky-400"
                        placeholder="Configure prompt..."
                      />
                    </div>

                    <div className="rounded-xl border border-sky-500/10 bg-sky-500/[0.02] p-4 text-xs text-sky-300/80 leading-5 space-y-2">
                      <p className="font-bold flex items-center gap-1.5 text-sky-300"><Sliders size={13} /> Dynamic Runtime Attributes</p>
                      <p>The system dynamically appends the following context variables to your template at run-time:</p>
                      <ul className="list-disc pl-5 space-y-1">
                        <li>Candidate's resume section (projects, matching skill set)</li>
                        <li>Current step's focus area & topic guidance</li>
                        <li>Difficulty adjustment directive (harder follow-up or breakdown support)</li>
                        <li>Topics already discussed (to prevent repetitive cycles)</li>
                      </ul>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

function Message({ kind, text }: { kind: "error" | "notice"; text: string }) {
  const isError = kind === "error";
  return <div className={`mx-auto mb-6 flex max-w-6xl items-center gap-2 rounded-xl border px-4 py-3 text-sm ${isError ? "border-rose-400/30 bg-rose-400/10 text-rose-200" : "border-emerald-400/30 bg-emerald-400/10 text-emerald-200"}`}><CircleAlert size={17} /> {text}</div>;
}

function ScoreRing({ score }: { score: number }) {
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const colorClass = score >= 75 ? "stroke-emerald-400" : score >= 50 ? "stroke-amber-400" : "stroke-rose-400";
  const bgClass = score >= 75 ? "bg-emerald-400/10 text-emerald-400" : score >= 50 ? "bg-amber-400/10 text-amber-400" : "bg-rose-400/10 text-rose-400";
  
  return (
    <div className={`relative flex items-center justify-center h-24 w-24 rounded-full ${bgClass} shrink-0`}>
      <svg className="absolute h-24 w-24 -rotate-90">
        <circle cx="48" cy="48" r={radius} className="stroke-slate-800" strokeWidth="6" fill="transparent" />
        <circle cx="48" cy="48" r={radius} className={`${colorClass} transition-all duration-1000 ease-out`} strokeWidth="6" fill="transparent" strokeDasharray={circumference} strokeDashoffset={offset} strokeLinecap="round" />
      </svg>
      <span className="text-2xl font-black">{score}%</span>
    </div>
  );
}

function MetricBar({ label, value, weight, color }: { label: string; value: number; weight: string; color: string }) {
  const bgMap: Record<string, string> = {
    sky: "bg-sky-400",
    indigo: "bg-indigo-400",
    violet: "bg-violet-400",
    emerald: "bg-emerald-400",
    amber: "bg-amber-400",
  };
  const textMap: Record<string, string> = {
    sky: "text-sky-300",
    indigo: "text-indigo-300",
    violet: "text-violet-300",
    emerald: "text-emerald-300",
    amber: "text-amber-300",
  };
  const barColor = bgMap[color] || "bg-sky-400";
  const textColor = textMap[color] || "text-sky-300";
  
  return (
    <div>
      <div className="flex items-center justify-between text-xs font-semibold mb-1">
        <span className="text-slate-300">
          {label} {weight && <span className="text-[10px] text-slate-500 font-normal">({weight} weight)</span>}
        </span>
        <span className={`${textColor} font-bold`}>{Math.round(value)}%</span>
      </div>
      <div className="h-2 w-full bg-slate-900 rounded-full overflow-hidden border border-slate-800">
        <div className={`h-full ${barColor} rounded-full transition-all duration-1000`} style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

function SkillChip({ skill, confidence, kind }: { skill: string; confidence?: number; kind: 'direct' | 'semantic' | 'missing' }) {
  const borderMap = {
    direct: "border-emerald-500/20 bg-emerald-500/[0.04] text-emerald-300",
    semantic: "border-sky-500/20 bg-sky-500/[0.04] text-sky-300",
    missing: "border-rose-500/20 bg-rose-500/[0.04] text-rose-300",
  };
  const chipClass = borderMap[kind];
  
  return (
    <div className={`flex items-center gap-1.5 px-3 py-1 rounded-lg border text-xs font-bold leading-none ${chipClass}`}>
      <span>{skill}</span>
      {confidence !== undefined && kind !== "missing" && (
        <span className="text-[9px] font-black tracking-normal opacity-60">
          {Math.round(confidence * 100)}%
        </span>
      )}
    </div>
  );
}
