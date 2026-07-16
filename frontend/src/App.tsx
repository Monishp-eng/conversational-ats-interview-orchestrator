import { useEffect, useMemo, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import {
  ArrowLeft, ArrowRight, CheckCircle2, ChevronRight, CircleAlert,
  FileSearch, LoaderCircle, RefreshCw, Sparkles, Upload, UserCheck, UserX,
  Target, TrendingUp, AlertTriangle, Zap, BookOpen, Award, BrainCircuit,
  Shield, BarChart3,
} from "lucide-react";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";
const DEFAULT_JOB_DESCRIPTION = "Python FastAPI Backend Developer with microservices, Docker, Kubernetes, PostgreSQL, and system design experience.";

type Page = "welcome" | "upload" | "review" | "plan";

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
    return localStorage.getItem("ats_email") || "recruiter@antigravity.ai";
  });
  const [isSignUp, setIsSignUp] = useState(false);
  const [signUpName, setSignUpName] = useState("");

  const [page, setPage] = useState<Page>(currentPage);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(null);
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [jobDescription, setJobDescription] = useState(DEFAULT_JOB_DESCRIPTION);
  const [isLoadingCandidates, setIsLoadingCandidates] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isDeciding, setIsDeciding] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [plan, setPlan] = useState<InterviewPlan | null>(null);
  const [planSessionId, setPlanSessionId] = useState<string | null>(null);
  const [planAttempts, setPlanAttempts] = useState(0);

  const pendingCandidates = useMemo(
    () => candidates.filter((candidate) => candidate.status.toLowerCase().includes("pending")),
    [candidates],
  );

  const navigate = (next: Page) => {
    window.history.pushState({}, "", `#${next}`);
    setPage(next);
    setError("");
    setNotice("");
  };

  const fetchCandidates = async () => {
    setIsLoadingCandidates(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/candidates`);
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
        const response = await fetch(`${API_BASE}/api/v1/planner/session/${planSessionId}`);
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
      const response = await fetch(`${API_BASE}/api/v1/resume/screen`, { method: "POST", body });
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

  const decide = async (action: "Accept" | "Reject") => {
    if (!selectedCandidate) return;
    setIsDeciding(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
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

  const activeIndex = pages.findIndex((item) => item.id === page);

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-[#060916] text-slate-100 flex items-center justify-center p-6 selection:bg-sky-400/30">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,rgba(59,130,246,0.08),transparent_50%)] pointer-events-none" />
        <div className="w-full max-w-md rounded-3xl border border-slate-800 bg-[#0b1022] p-8 shadow-2xl shadow-black/40 relative overflow-hidden">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-sky-400 via-indigo-500 to-emerald-400" />
          
          <div className="text-center mb-8">
            <span className="inline-grid h-12 w-12 place-items-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-500 text-xl shadow-lg shadow-sky-500/20 mb-4">❄</span>
            <h1 className="text-2xl font-bold text-white tracking-tight">Antigravity ATS</h1>
            <p className="mt-2 text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Recruiter Portal Access</p>
          </div>

          {error && <Message kind="error" text={error} />}

          <form onSubmit={async (e) => {
            e.preventDefault();
            setError("");
            setNotice("");
            setIsLoggingIn(true);

            try {
              if (isSignUp) {
                // Sign Up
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
                // Sign In
                const response = await fetch(`${API_BASE}/api/v1/auth/login`, {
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
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Full Name</label>
                <input
                  type="text"
                  required
                  value={signUpName}
                  onChange={(e) => setSignUpName(e.target.value)}
                  className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-sky-400"
                  placeholder="Monish P"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Email Address</label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none transition focus:border-sky-400"
                placeholder="recruiter@antigravity.ai"
              />
            </div>

            <div>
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

          <div className="mt-6 text-center text-xs">
            <button
              onClick={() => {
                setIsSignUp(!isSignUp);
                setError("");
                setNotice("");
              }}
              className="text-sky-400 hover:text-sky-300 font-bold transition"
            >
              {isSignUp ? "Already have an account? Sign In" : "Don't have an account? Sign Up"}
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#060916] text-slate-100 selection:bg-sky-400/30">
      <header className="border-b border-slate-800/80 bg-[#090d1c]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <button onClick={() => navigate("welcome")} className="flex items-center gap-3 text-left">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-500 text-lg shadow-lg shadow-sky-500/20">❄</span>
            <span>
              <strong className="block text-sm tracking-tight">Antigravity ATS</strong>
              <small className="text-[10px] font-bold uppercase tracking-[0.18em] text-sky-400">Recruitment workflow</small>
            </span>
          </button>
          <div className="flex items-center gap-4">
            <span className="hidden text-xs text-slate-500 sm:block">recruiter@antigravity.ai</span>
            <button
              onClick={() => {
                setIsAuthenticated(false);
                localStorage.removeItem("ats_auth");
              }}
              className="text-xs font-bold text-slate-400 hover:text-slate-200 border border-slate-700 px-3 py-1.5 rounded-lg transition"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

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

      <main className="mx-auto flex min-h-[calc(100vh-162px)] max-w-6xl items-center px-6 py-12">
        <section className="w-full">
          {error && <Message kind="error" text={error} />}
          {notice && <Message kind="notice" text={notice} />}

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
              {!plan && <div className="mt-8 flex min-h-56 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700 bg-[#080c19] text-center"><LoaderCircle className="animate-spin text-sky-300" size={28} /><h2 className="mt-4 text-sm font-bold text-white">Preparing the interview plan</h2><p className="mt-2 max-w-md text-xs leading-5 text-slate-500">The accepted profile is being grounded with resume context and converted into interview objectives. Check {planAttempts + 1}.</p></div>}
              {plan && <><p className="mt-4 text-sm leading-6 text-slate-400">{plan.candidate_summary || "The planner created a structured interview sequence for this candidate."}</p><div className="mt-5 flex flex-wrap gap-2">{(plan.technical_domains || []).map((domain) => <span key={domain} className="rounded-full border border-sky-400/20 bg-sky-400/10 px-3 py-1 text-xs font-bold text-sky-300">{domain}</span>)}</div><div className="mt-8 space-y-4">{plan.steps.map((step, index) => { const detail = typeof step === "string" ? { objective: step } : step; return <article key={index} className="rounded-2xl border border-slate-800 bg-[#080c19] p-5"><div className="flex gap-4"><span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-sky-400/10 text-xs font-bold text-sky-300">{detail.step_number || index + 1}</span><div><h2 className="text-base font-bold text-white">{detail.objective || detail.focus_area || `Interview stage ${index + 1}`}</h2>{detail.focus_area && detail.focus_area !== detail.objective && <p className="mt-1 text-sm text-slate-400">{detail.focus_area}</p>}{detail.skills_probed?.length ? <p className="mt-3 text-xs text-slate-500">Skills to assess: {detail.skills_probed.join(", ")}</p> : null}</div></div></article>; })}</div></>}
              <div className="mt-8 flex flex-wrap gap-3"><button onClick={() => navigate("review")} className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2.5 text-sm font-bold text-slate-300 transition hover:border-slate-500 hover:text-white"><ArrowLeft size={16} /> Back to applications</button>{plan && <button onClick={() => { setPlan(null); setPlanAttempts(0); }} className="inline-flex items-center gap-2 rounded-xl border border-sky-400/30 px-4 py-2.5 text-sm font-bold text-sky-300 transition hover:bg-sky-400/10"><RefreshCw size={16} /> Refresh plan</button>}</div>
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
        <span className="text-slate-300">{label} <span className="text-[10px] text-slate-500 font-normal">({weight} weight)</span></span>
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
