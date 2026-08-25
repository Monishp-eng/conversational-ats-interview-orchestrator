import { useEffect, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import {
  ArrowRight, CheckCircle2, CircleAlert, FileSearch, LoaderCircle,
  RefreshCw, Sparkles, Upload, Target, Zap, BrainCircuit, Shield,
  BarChart3, Sliders, Settings, Plus, Trash2, Briefcase, Mail, Clock, Eye,
  Cpu, Play, Terminal, Check, Copy, Activity, Server, Video, MessageSquare
} from "lucide-react";

import { AnalyticsDashboard } from "./components/AnalyticsDashboard";
import { AudioWaveformVisualizer } from "./components/AudioWaveformVisualizer";
import { ProctoringGuard } from "./components/ProctoringGuard";
import { PipelineKanban } from "./components/PipelineKanban";

const getApiBase = () => {
  if (typeof window === "undefined") return "http://localhost:8000";
  if (import.meta.env.VITE_API_BASE) return import.meta.env.VITE_API_BASE;
  const hostname = window.location.hostname || "localhost";
  const protocol = window.location.protocol || "http:";
  return `${protocol}//${hostname}:8000`;
};

const API_BASE = getApiBase();

const SRMLogo = ({ scale = 1 }: { scale?: number }) => (
  <svg width={Math.round(220 * scale)} height={Math.round(78 * scale)} viewBox="0 0 450 160" fill="none" xmlns="http://www.w3.org/2000/svg">
    <rect x="0" y="0" width="450" height="35" rx="6" fill="#034DA1" />
    <rect x="3" y="3" width="444" height="29" rx="4" fill="none" stroke="#FFFFFF" strokeWidth="1.5" />
    <text x="225" y="22" textAnchor="middle" fill="#FFFFFF" fontSize="16" fontFamily="'Cambria Math', 'Cambria', Georgia, serif" fontWeight="bold" letterSpacing="3">
      CHENNAI RAMAPURAM
    </text>
    <circle cx="70" cy="102" r="42" fill="#034DA1" />
    <circle cx="70" cy="102" r="42" fill="none" stroke="#D4AF37" strokeWidth="2.5" />
    <circle cx="70" cy="102" r="39.5" fill="none" stroke="#D4AF37" strokeWidth="1.5" strokeDasharray="3 2" />
    <circle cx="70" cy="102" r="32" fill="#FFFFFF" stroke="#D4AF37" strokeWidth="1" />
    <circle cx="70" cy="102" r="23" fill="#034DA1" />
    <path d="M68,118 L68,110 Q68,104 64,102 Q68,104 72,102 Q72,110 72,118 Z" fill="#FFFFFF" />
    <path d="M53,102 C51,99 52,94 56,93 C55,89 59,85 63,87 C66,83 72,83 75,86 C79,84 83,87 83,91 C87,92 88,97 85,100 C87,104 84,108 80,107 C78,111 72,111 70,108 C67,111 62,111 59,108 C55,108 53,105 53,102 Z" fill="#FFFFFF" />
    <path d="M64,118 Q67,117 68,116 M72,116 Q73,117 76,118 M69,117 L69,121 M71,117 L71,121" stroke="#FFFFFF" strokeWidth="1" fill="none" />
    <path id="crestTextPath" d="M 42.5,102 A 27.5,27.5 0 0,1 97.5,102" fill="none" />
    <text fontSize="3.8" fontFamily="'Cambria Math', 'Cambria', Georgia, serif" fontWeight="bold" fill="#034DA1">
      <textPath href="#crestTextPath" startOffset="50%" textAnchor="middle">
        SRM INSTITUTE OF SCIENCE & TECHNOLOGY
      </textPath>
    </text>
    <path d="M 43,124 Q 70,121 97,124 L 95,130 Q 70,127 45,130 Z" fill="#FFFFFF" stroke="#034DA1" strokeWidth="0.8" />
    <path d="M 43,124 L 38,127 L 45,130 M 97,124 L 102,127 L 95,130" fill="none" stroke="#034DA1" strokeWidth="0.8" />
    <text x="70" y="127.5" textAnchor="middle" fill="#034DA1" fontSize="4.2" fontWeight="bold" fontFamily="'Cambria Math', 'Cambria', Georgia, serif">
      LEARN • LEAP • LEAD
    </text>
    <text x="135" y="106" fill="#034DA1" fontSize="72" fontFamily="'Cambria Math', 'Cambria', Georgia, serif" fontWeight="bold" letterSpacing="-1">
      SRM
    </text>
    <text x="135" y="128" fill="#1E293B" fontSize="17.2" fontFamily="'Cambria Math', 'Cambria', Georgia, serif" fontWeight="bold" letterSpacing="0.1">
      INSTITUTE OF SCIENCE & TECHNOLOGY
    </text>
    <text x="135" y="145" fill="#475569" fontSize="13" fontFamily="'Cambria Math', 'Cambria', Georgia, serif" fontStyle="italic" fontWeight="bold">
      (Deemed to be University u/s 3 of UGC Act, 1956)
    </text>
  </svg>
);

type Page = "welcome" | "upload" | "review" | "plan" | "dashboard" | "candidate-launcher" | "invite-landing" | "select-company";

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





interface Job {
  id: string;
  title: string;
  department?: string;
  location?: string;
  description: string;
  status: string;
  creator?: string;
  version: number;
  created_at: string;
  criteria: {
    required_skills: string[];
    preferred_skills: string[];
    min_experience: number;
    requirements: Record<string, any>;
    score_weights: Record<string, number>;
  };
}

interface UploadBatch {
  batch_id: string;
  uploader?: string;
  status: string;
  total_count: number;
  complete_count: number;
  failed_count: number;
  error_list: Array<{ filename: string; error: string; timestamp: string }>;
  created_at: string;
}

interface RankingResult {
  rank: number;
  score: number;
  candidate_name: string;
  candidate_email: string;
  application_id: string;
  candidate_id: string;
  breakdown: Record<string, any>;
  skill_gaps: string[];
  reasons: Record<string, any>;
  evidence: string[];
  invite_token?: string | null;
  ai_content_score?: number;
  ai_content_level?: "Low" | "Med" | "Medium" | "High";
  ai_content_signals?: string[];
}

interface InviteValidationResponse {
  valid: boolean;
  candidate_name: string;
  job_title: string;
  expires_at: string;
  session_id: string;
}

const pages: Array<{ id: Page; label: string }> = [
  { id: "welcome", label: "Start" },
  { id: "upload", label: "Ingestion & Upload" },
  { id: "review", label: "Recruiter Review" },
  { id: "plan", label: "Custom Plans" },
];

function currentPage(): Page {
  const hash = window.location.hash || "";
  const pathname = window.location.pathname || "";
  const search = window.location.search || "";
  if (
    hash.startsWith("#/interview/invite/") ||
    hash.startsWith("#/interview/") ||
    pathname.startsWith("/interview/invite/") ||
    pathname.startsWith("/interview/") ||
    hash.includes("/invite/") ||
    pathname.includes("/invite/") ||
    search.includes("invite=") ||
    search.includes("token=")
  ) {
    return "invite-landing";
  }
  const value = hash.replace("#", "") as Page;
  const validPages: Page[] = ["welcome", "upload", "review", "plan", "dashboard", "candidate-launcher", "invite-landing", "select-company"];
  return validPages.includes(value) ? value : "dashboard";
}

const ENTERPRISE_COMPANIES = [
  {
    id: "motherson",
    name: "Motherson Group",
    industry: "Automotive, Wiring Systems & Precision Technology",
    icon: "🚗",
    color: "from-blue-600 to-indigo-700",
    badgeColor: "bg-blue-500/10 text-blue-400 border-blue-500/30",
    departments: ["Software & Automotive Systems", "Embedded Electronics", "Cloud & IoT", "Quality Assurance", "Manufacturing IT"]
  },
  {
    id: "tcs",
    name: "Tata Consultancy Services (TCS)",
    industry: "IT Services & Global Digital Consulting",
    icon: "💼",
    color: "from-sky-600 to-blue-700",
    badgeColor: "bg-sky-500/10 text-sky-400 border-sky-500/30",
    departments: ["Enterprise Cloud Apps", "Full Stack Development", "Cybersecurity", "Data Analytics", "AI Solutions"]
  },
  {
    id: "infosys",
    name: "Infosys",
    industry: "Digital Services & Enterprise Tech Platforms",
    icon: "🌐",
    color: "from-cyan-600 to-blue-800",
    badgeColor: "bg-cyan-500/10 text-cyan-400 border-cyan-500/30",
    departments: ["Digital Engineering", "Java & Spring Backend", "Cloud Architecture", "DevOps & SRE", "GenAI Practice"]
  },
  {
    id: "zoho",
    name: "Zoho Corporation",
    industry: "Cloud SaaS & Product Engineering",
    icon: "⚡",
    color: "from-amber-600 to-rose-700",
    badgeColor: "bg-amber-500/10 text-amber-400 border-amber-500/30",
    departments: ["SaaS Product Engineering", "Database Systems", "UI/UX & Frontend", "Security Operations", "AI Platforms"]
  },
  {
    id: "srmist",
    name: "SRM Institute of Science & Technology",
    industry: "Higher Education & Academic Research Labs",
    icon: "🎓",
    color: "from-[#034DA1] to-[#0284C7]",
    badgeColor: "bg-indigo-500/10 text-indigo-400 border-indigo-500/30",
    departments: ["Computer Science & Engineering", "Information Technology", "AI & Data Science Labs", "Core Research"]
  },
  {
    id: "wipro",
    name: "Wipro",
    industry: "Technology Services & Digital Innovations",
    icon: "🚀",
    color: "from-purple-600 to-indigo-800",
    badgeColor: "bg-purple-500/10 text-purple-400 border-purple-500/30",
    departments: ["Cloud Infrastructure", "Full Stack Web Apps", "Automation & Testing", "Enterprise SAP"]
  },
  {
    id: "hcl",
    name: "HCLTech",
    industry: "Digital Engineering & Cloud R&D",
    icon: "🔬",
    color: "from-indigo-600 to-violet-800",
    badgeColor: "bg-violet-500/10 text-violet-400 border-violet-500/30",
    departments: ["Product R&D", "Microservices & APIs", "Site Reliability", "Data Engineering"]
  },
  {
    id: "ltts",
    name: "L&T Technology Services",
    industry: "Engineering Research & Manufacturing Operations",
    icon: "⚙️",
    color: "from-slate-700 to-blue-900",
    badgeColor: "bg-slate-500/10 text-slate-300 border-slate-500/30",
    departments: ["Industrial IoT", "Embedded Software", "Mechanical & Robotics", "Power & Energy"]
  },
  {
    id: "accenture",
    name: "Accenture",
    industry: "Global Strategy & Cloud Transformation",
    icon: "🔷",
    color: "from-purple-700 to-pink-700",
    badgeColor: "bg-pink-500/10 text-pink-400 border-pink-500/30",
    departments: ["Cloud Native Solutions", "Security & Compliance", "Data Platforms", "Technology Delivery"]
  }
];

function errorMessage(payload: unknown, fallback: string): string {
  return typeof payload === "object" && payload !== null && "detail" in payload
    && typeof payload.detail === "string"
    ? payload.detail
    : fallback;
}

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return localStorage.getItem("ats_auth") === "true";
  });
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [isLoggingIn, setIsLoggingIn] = useState(false);
  const [currentUserEmail, setCurrentUserEmail] = useState(() => {
    return localStorage.getItem("ats_email") || "monishpandian2006@gmail.com";
  });
  const [isSignUp, setIsSignUp] = useState(false);
  const [signUpName, setSignUpName] = useState("");
  const [authPortal, setAuthPortal] = useState<"recruiter" | "candidate">("recruiter");
  const [candidateSessionId, setCandidateSessionId] = useState("");
  const [userRole, setUserRole] = useState<"recruiter" | "candidate">(FormatRole);

  // Selected Enterprise Organization
  const [selectedCompany, setSelectedCompany] = useState<string>(() => {
    return localStorage.getItem("ats_selected_company") || "Motherson Group";
  });
  const [selectedDepartment, setSelectedDepartment] = useState<string>(() => {
    return localStorage.getItem("ats_selected_department") || "Software & Automotive Systems";
  });
  const [customCompanyInput, setCustomCompanyInput] = useState<string>("");
  const [customDeptInput, setCustomDeptInput] = useState<string>("");

  function FormatRole() {
    return (localStorage.getItem("ats_user_role") as "recruiter" | "candidate") || "recruiter";
  }

  const [page, setPage] = useState<Page>(currentPage);


  const [reportCandidates, setReportCandidates] = useState<CandidateReportItem[]>([]);
  const [selectedReport, setSelectedReport] = useState<SessionReport | null>(null);
  const [isLoadingReports, setIsLoadingReports] = useState(false);

  // Live Monitoring & Video Recordings State
  const [monitoringSessions, setMonitoringSessions] = useState<any[]>([]);
  const [selectedActiveSession, setSelectedActiveSession] = useState<any | null>(null);
  const [sessionDetails, setSessionDetails] = useState<any | null>(null);
  const [isLoadingMonitoring, setIsLoadingMonitoring] = useState(false);

  const [resumeFiles, setResumeFiles] = useState<File[]>([]);
  const [llmProvider] = useState<"local" | "groq" | "gemini">("local");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [plan, setPlan] = useState<any | null>(null);

  // Decoupled Ingestion & Ranking State
  const [dashboardTab, setDashboardTab] = useState<"analytics" | "reports" | "kanban" | "active" | "plan" | "settings" | "batches" | "jobs" | "rankings" | "models">("jobs");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [isCreatingJob, setIsCreatingJob] = useState(false);
  const [isExtractingSkills, setIsExtractingSkills] = useState(false);
  const [isRanking, setIsRanking] = useState(false);
  const [wizardStep, setWizardStep] = useState<number>(1);
  const [maxWizardStepReached, setMaxWizardStepReached] = useState<number>(1);
  
  // Job Description Form fields
  const [jdTitle, setJdTitle] = useState("");
  const [jdDept, setJdDept] = useState("");
  const [jdLoc, setJdLoc] = useState("");
  const [jdText, setJdText] = useState("");
  const [jdReqSkills, setJdReqSkills] = useState<string>("");
  const [jdPrefSkills, setJdPrefSkills] = useState<string>("");
  const [jdMinExp, setJdMinExp] = useState<number>(0);
  const [jdEducation, setJdEducation] = useState<string>("");
  const [jdCerts, setJdCerts] = useState<string>("");
  
  // Batches
  const [selectedBatch, setSelectedBatch] = useState<UploadBatch | null>(null);
  const [activePollBatchId, setActivePollBatchId] = useState<string | null>(null);
  
  // Rankings state
  const [selectedRankJobId, setSelectedRankJobId] = useState("");
  const [selectedRankBatchId, setSelectedRankBatchId] = useState("");
  const [rankingResults, setRankingResults] = useState<RankingResult[]>([]);
  const [selectedCandidatesToInvite, setSelectedCandidatesToInvite] = useState<string[]>([]);
  
  // Plan sequences
  const [selectedPlanSession, setSelectedPlanSession] = useState<any | null>(null);
  const [isSavingPlan, setIsSavingPlan] = useState(false);
  const [customSystemPrompt, setCustomSystemPrompt] = useState("");
  const [isSavingPrompt, setIsSavingPrompt] = useState(false);

  // Model Configuration & Live Testing State (Groq, Gemini, Local Ollama)
  const [modelsData, setModelsData] = useState<{
    active_provider?: string;
    active_model: string;
    model_server_url: string;
    whisper_server_url: string;
    is_server_online: boolean;
    server_version: string;
    groq_api_key_configured?: boolean;
    gemini_api_key_configured?: boolean;
    groq_models?: Array<{ name: string; provider: string; badge: string; desc: string; size: string }>;
    gemini_models?: Array<{ name: string; provider: string; badge: string; desc: string; size: string }>;
    installed_models: Array<{ name: string; size_gb: number; modified_at?: string; details?: any }>;
    recommended_models?: Array<{ name: string; badge: string; desc: string; size: string }>;
  } | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<"local" | "groq" | "gemini">("local");
  const [selectedModelName, setSelectedModelName] = useState<string>("llama3.2:1b");
  const [customModelInput, setCustomModelInput] = useState<string>("");
  const [groqApiKeyInput, setGroqApiKeyInput] = useState<string>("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");
  const [geminiApiKeyInput, setGeminiApiKeyInput] = useState<string>("AIzaSyBPtYF9DjnB9mBKYnGe_iydF5S4kpKfpTY");
  const [showApiKeys, setShowApiKeys] = useState<boolean>(false);
  const [modelServerUrlInput, setModelServerUrlInput] = useState<string>("http://localhost:11434");
  const [whisperServerUrlInput, setWhisperServerUrlInput] = useState<string>("http://10.11.58.35:9000");
  const [isLoadingModels, setIsLoadingModels] = useState<boolean>(false);
  const [isSavingModelConfig, setIsSavingModelConfig] = useState<boolean>(false);
  const [isPingingServer, setIsPingingServer] = useState<boolean>(false);
  const [pingResult, setPingResult] = useState<{ status: string; provider?: string; version?: string; ping_ms: number; error?: string; message?: string } | null>(null);

  // Live Testing Playground State
  const [testProvider, setTestProvider] = useState<"local" | "groq" | "gemini">("local");
  const [testModelName, setTestModelName] = useState<string>("llama3.2:1b");
  const [testPrompt, setTestPrompt] = useState<string>("Ask 1 concise technical question about building distributed systems.");
  const [testSystemPrompt, setTestSystemPrompt] = useState<string>("You are an expert AI technical interviewer. Keep responses under 2 sentences.");
  const [testTemperature, setTestTemperature] = useState<number>(0.2);
  const [testMaxTokens, setTestMaxTokens] = useState<number>(45);
  const [isTestingModel, setIsTestingModel] = useState<boolean>(false);
  const [testResult, setTestResult] = useState<{
    status: string;
    provider?: string;
    model?: string;
    latency_ms: number;
    latency_seconds?: number;
    generated_text?: string;
    tokens_count?: number;
    tokens_per_sec?: number;
    speed_rating?: string;
    error_detail?: string;
  } | null>(null);
  const [copiedOutput, setCopiedOutput] = useState<boolean>(false);

  // Invite validation landing state
  const [inviteToken, setInviteToken] = useState("");
  const [inviteDetails, setInviteDetails] = useState<InviteValidationResponse | null>(null);
  const [inviteError, setInviteError] = useState("");
  const [isValidatingInvite, setIsValidatingInvite] = useState(false);
  const [isLaunchingInvite, setIsLaunchingInvite] = useState(false);
  const [candidateConsent, setCandidateConsent] = useState(false);

  useEffect(() => {
    const handleLocationChange = () => {
      const p = currentPage();
      setPage(p);

      if (p === "invite-landing") {
        let token = "";
        const hash = window.location.hash || "";
        const pathname = window.location.pathname || "";
        const urlParams = new URLSearchParams(window.location.search);

        if (urlParams.get("token")) {
          token = urlParams.get("token") || "";
        } else if (urlParams.get("invite")) {
          token = urlParams.get("invite") || "";
        } else if (hash.includes("/invite/")) {
          token = hash.split("/invite/").pop()?.split("?")[0] || "";
        } else if (pathname.includes("/invite/")) {
          token = pathname.split("/invite/").pop()?.split("?")[0] || "";
        } else if (hash.includes("/interview/")) {
          token = hash.split("/interview/").pop()?.split("?")[0] || "";
        } else if (pathname.includes("/interview/")) {
          token = pathname.split("/interview/").pop()?.split("?")[0] || "";
        }

        if (token) {
          setInviteToken(token);
          void validateInvite(token);
        }
      }
    };

    window.addEventListener("hashchange", handleLocationChange);
    window.addEventListener("popstate", handleLocationChange);
    handleLocationChange();

    return () => {
      window.removeEventListener("hashchange", handleLocationChange);
      window.removeEventListener("popstate", handleLocationChange);
    };
  }, []);

  // Load Ingestion/Jobs/Rankings data when dashboard mounts
  useEffect(() => {
    if (isAuthenticated && page === "dashboard") {
      void fetchJobs();
      void fetchCandidates();
      if (dashboardTab === "models") {
        void fetchModelsList();
      }
    }
  }, [isAuthenticated, page, dashboardTab]);

  // Poll Ingestion batch progress if parsing is active
  useEffect(() => {
    let intervalId: any = null;
    if (activePollBatchId) {
      intervalId = setInterval(() => {
        void checkBatchProgress(activePollBatchId);
      }, 2000);
    }
    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [activePollBatchId]);

  const getAuthHeaders = (extra: Record<string, string> = {}) => {
    const headers: Record<string, string> = { ...extra };
    let token = localStorage.getItem("ats_token");
    if (!token) {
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

  // --- Model Selection & Live Testing Functions (Groq, Gemini, Local Ollama) ---

  const fetchModelsList = async () => {
    setIsLoadingModels(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/models/list`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setModelsData(data);
        if (data.active_provider) {
          setSelectedProvider(data.active_provider as any);
          setTestProvider(data.active_provider as any);
        }
        if (data.active_model) {
          setSelectedModelName(data.active_model);
          setTestModelName(data.active_model);
        }
        if (data.model_server_url) {
          setModelServerUrlInput(data.model_server_url);
        }
        if (data.whisper_server_url) {
          setWhisperServerUrlInput(data.whisper_server_url);
        }
      }
    } catch (err) {
      console.error("Failed to fetch models list:", err);
    } finally {
      setIsLoadingModels(false);
    }
  };

  const saveModelSelection = async (providerOverride?: "local" | "groq" | "gemini", modelToSave?: string) => {
    const prov = providerOverride || selectedProvider;
    const targetModel = modelToSave || customModelInput.trim() || selectedModelName;
    if (!targetModel) {
      setError("Please select or enter a valid model name.");
      return;
    }
    setIsSavingModelConfig(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/models/select`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          provider: prov,
          model_name: targetModel,
          groq_api_key: groqApiKeyInput.trim(),
          gemini_api_key: geminiApiKeyInput.trim(),
          model_server_url: modelServerUrlInput.trim(),
          whisper_server_url: whisperServerUrlInput.trim()
        })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to switch active model."));
      setSelectedProvider(prov);
      setSelectedModelName(targetModel);
      setTestProvider(prov);
      setTestModelName(targetModel);
      setNotice(`✅ Active AI provider set to ${prov.toUpperCase()} (${targetModel}) and applied across all interview agents!`);
      void fetchModelsList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update model settings.");
    } finally {
      setIsSavingModelConfig(false);
    }
  };

  const pingModelServer = async (prov?: "local" | "groq" | "gemini") => {
    const targetProv = prov || selectedProvider;
    setIsPingingServer(true);
    setPingResult(null);
    try {
      const response = await fetch(`${API_BASE}/api/v1/models/ping`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          provider: targetProv,
          groq_api_key: groqApiKeyInput.trim(),
          gemini_api_key: geminiApiKeyInput.trim(),
          model_server_url: modelServerUrlInput.trim()
        })
      });
      const data = await response.json();
      setPingResult(data);
    } catch (err) {
      setPingResult({ status: "offline", provider: targetProv, ping_ms: 0, error: String(err) });
    } finally {
      setIsPingingServer(false);
    }
  };

  const runLiveModelTest = async () => {
    if (!testPrompt.trim()) {
      setError("Please enter a test prompt for the model.");
      return;
    }
    setIsTestingModel(true);
    setTestResult(null);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/models/test`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          provider: testProvider,
          model_name: testModelName || customModelInput.trim() || selectedModelName,
          groq_api_key: groqApiKeyInput.trim(),
          gemini_api_key: geminiApiKeyInput.trim(),
          model_server_url: modelServerUrlInput.trim(),
          prompt: testPrompt.trim(),
          system_prompt: testSystemPrompt.trim(),
          temperature: testTemperature,
          max_tokens: testMaxTokens
        })
      });
      const data = await response.json();
      setTestResult(data);
      if (data.status === "error") {
        setError(`Model test warning: ${data.error_detail || "Execution failed."}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Live model test failed.");
    } finally {
      setIsTestingModel(false);
    }
  };

  // --- Fetch API calls ---

  const fetchCandidates = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/resume/candidates`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Could not load candidates."));

    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load candidates.");
    }
  };

  const fetchJobs = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (response.ok) {
        setJobs(data || []);
      }
    } catch (caught) {
      console.error("Failed to load jobs list", caught);
    }
  };

  // --- Ingestion Batch Action ---
  const handleBatchUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (resumeFiles.length === 0) return;

    setError("");
    setNotice("");
    setIsRanking(true);

    const formData = new FormData();
    resumeFiles.forEach((file) => {
      formData.append("files", file);
    });

    try {
      const response = await fetch(`${API_BASE}/api/v1/upload-batches`, {
        method: "POST",
        headers: getAuthHeaders(),
        body: formData
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to initialize batch upload."));

      setNotice(`Batch upload initialized! Batch ID: ${data.batch_id}. Starting concurrent PDF parsing...`);
      setActivePollBatchId(data.batch_id);
      setResumeFiles([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch upload failed.");
    } finally {
      setIsRanking(false);
    }
  };

  const checkBatchProgress = async (batchId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/upload-batches/${batchId}`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (response.ok) {
        setSelectedBatch(data);
        if (data.status === "Completed" || data.status === "Failed") {
          setActivePollBatchId(null);
          setNotice(`Ingestion batch successfully processed! Total: ${data.total_count}, Completed: ${data.complete_count}, Failed: ${data.failed_count}`);
          void fetchCandidates();
          if (selectedJob) {
            void handleTriggerRanking(selectedJob.id, batchId);
          }
        }
      }
    } catch (err) {
      console.error("Batch progress poll failed", err);
    }
  };

  // --- Job Profiles Action ---
  const handleCreateJob = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setNotice("");

    const payload = {
      title: jdTitle,
      department: jdDept || null,
      location: jdLoc || null,
      description: jdText,
      criteria: {
        required_skills: jdReqSkills.split(",").map(s => s.trim()).filter(Boolean),
        preferred_skills: jdPrefSkills.split(",").map(s => s.trim()).filter(Boolean),
        min_experience: Number(jdMinExp),
        requirements: {
          education: jdEducation.split(",").map(e => e.trim()).filter(Boolean),
          certifications: jdCerts.split(",").map(c => c.trim()).filter(Boolean)
        },
        score_weights: {
          required_skills: 0.45,
          experience: 0.20,
          projects: 0.15,
          preferred_skills: 0.10,
          education: 0.10
        }
      }
    };

    try {
      let response;
      if (selectedJob) {
        response = await fetch(`${API_BASE}/api/v1/jobs/${selectedJob.id}`, {
          method: "PUT",
          headers: getAuthHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify(payload)
        });
      } else {
        response = await fetch(`${API_BASE}/api/v1/jobs`, {
          method: "POST",
          headers: getAuthHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify(payload)
        });
      }

      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to save job."));

      setNotice(selectedJob ? `Job description updated to Version ${data.version}!` : "Job description profile successfully created!");
      setSelectedJob(data);
      setIsCreatingJob(true);
      setWizardStep(2);
      setMaxWizardStepReached(2);
      void fetchJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job.");
    }
  };

  const clearJobForm = () => {
    setJdTitle("");
    setJdDept("");
    setJdLoc("");
    setJdText("");
    setJdReqSkills("");
    setJdPrefSkills("");
    setJdMinExp(0);
    setJdEducation("");
    setJdCerts("");
  };

  const handleAISkillsExtraction = async () => {
    if (!jdText.trim()) {
      setError("Please paste the job description text first to run AI extraction.");
      return;
    }
    setIsExtractingSkills(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs/extract-skills`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ description: jdText, provider: llmProvider })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Extraction failed."));

      setJdReqSkills((data.required_skills || []).join(", "));
      setJdPrefSkills((data.preferred_skills || []).join(", "));
      setJdMinExp(Number(data.min_experience || 0));
      setJdEducation(((data.requirements || {}).education || []).join(", "));
      setJdCerts(((data.requirements || {}).certifications || []).join(", "));
      setNotice("AI successfully extracted required skills, experience parameters, and certifications!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI extraction failed.");
    } finally {
      setIsExtractingSkills(false);
    }
  };

  const handleDeleteJob = async (jobId: string) => {
    if (!confirm("Are you sure you want to delete this job profile?")) return;
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs/${jobId}`, {
        method: "DELETE",
        headers: getAuthHeaders()
      });
      if (response.ok) {
        setNotice("Job profile deleted successfully.");
        void fetchJobs();
      }
    } catch (err) {
      console.error(err);
    }
  };

  // --- Rankings Actions ---
  const handleExecuteRanking = async () => {
    if (!selectedRankJobId || !selectedRankBatchId) {
      setError("Please select both a Job description and an Ingestion batch to rank.");
      return;
    }
    setIsRanking(true);
    setError("");
    setNotice("");
    setRankingResults([]);

    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs/${selectedRankJobId}/ranking-runs`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ batch_id: selectedRankBatchId })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to start ranking run."));

      // Poll ranking results
      setNotice("Ranking run triggered! Processing score calculations...");
      void pollRankingResults(data.ranking_run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ranking run failed.");
      setIsRanking(false);
    }
  };

  const fetchLatestRankingResults = async (jobId: string) => {
    setError("");
    setRankingResults([]);
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs/${jobId}/latest-ranking-results`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (response.ok) {
        setRankingResults(data.results || []);
      }
    } catch (err) {
      console.error("Failed to fetch latest ranking results", err);
    }
  };

  const handleTriggerRanking = async (jobId: string, batchId: string) => {
    setError("");
    setNotice("Parsing complete! Initiating automatic candidate ranking against job profile...");
    setIsRanking(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/jobs/${jobId}/ranking-runs`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ batch_id: batchId })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to start ranking run."));
      void pollRankingResults(data.ranking_run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ranking run failed.");
      setIsRanking(false);
    }
  };

  const pollRankingResults = async (runId: string) => {
    let attempts = 0;
    const interval = setInterval(async () => {
      try {
        const response = await fetch(`${API_BASE}/api/v1/ranking-runs/${runId}/results`, {
          headers: getAuthHeaders()
        });
        const data = await response.json();
        if (response.ok && data.results.length > 0) {
          clearInterval(interval);
          setRankingResults(data.results || []);
          setNotice(`Rankings successfully compiled! ${data.results.length} candidates evaluated against Job Version ${data.job_version}.`);
          setIsRanking(false);
          void fetchCandidates();
          setWizardStep(3);
          setMaxWizardStepReached(3);
        }
      } catch (err) {
        console.error(err);
      }
      attempts += 1;
      if (attempts > 10) {
        clearInterval(interval);
        setError("Ranking calculations timed out.");
        setIsRanking(false);
      }
    }, 2000);
  };

  // --- Secure Invitations Actions ---
  const handleBulkInvite = async () => {
    if (selectedCandidatesToInvite.length === 0) return;
    setError("");
    setNotice("");

    try {
      const response = await fetch(`${API_BASE}/api/v1/applications/bulk-invite`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ application_ids: selectedCandidatesToInvite, expires_in_hours: 48, frontend_origin: window.location.origin })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to send invitations."));

      setNotice(`Secure invitations dispatched! ${data.invited_count} candidate(s) invited with unique, one-time secure tokens.`);
      setSelectedCandidatesToInvite([]);
      void fetchCandidates();
      if (selectedJob) void fetchLatestRankingResults(selectedJob.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to invite candidates.");
    }
  };

  // --- Candidate validation actions ---
  const validateInvite = async (token: string) => {
    setIsValidatingInvite(true);
    setInviteError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/interview/invite/${token}`);
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Invalid invitation link."));
      setInviteDetails(data);
    } catch (err) {
      setInviteError(err instanceof Error ? err.message : "Invalid token.");
    } finally {
      setIsValidatingInvite(false);
    }
  };

  const launchCandidateInterview = async () => {
    if (!candidateConsent) {
      setInviteError("You must read and consent to the privacy notice before launching.");
      return;
    }
    setIsLaunchingInvite(true);
    setInviteError("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/interview/invite/${inviteToken}/start`, {
        method: "POST"
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Failed to start interview."));

      // Redirect candidate window to virtual conductor room
      window.location.href = data.interview_url;
    } catch (err) {
      setInviteError(err instanceof Error ? err.message : "Failed to launch interview.");
      setIsLaunchingInvite(false);
    }
  };



  // --- Recruiter reports/active telemetry actions ---
  const fetchReports = async () => {
    setIsLoadingReports(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/candidates`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (response.ok) {
        setReportCandidates(data || []);
      }
    } catch (caught) {
      console.error(caught);
    } finally {
      setIsLoadingReports(false);
    }
  };

  const fetchSessionReport = async (sessionId: string) => {
    // Immediate optimistic selection
    const candidateItem = reportCandidates.find(c => c.session_id === sessionId);
    if (candidateItem) {
      setSelectedReport(candidateItem as any);
    }
    try {
      const response = await fetch(`${API_BASE}/api/v1/reports/${sessionId}`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setSelectedReport(data);
      }
    } catch (caught) {
      console.error("Failed to fetch detailed report:", caught);
    }
  };

  const fetchTelemetryEvents = async (sessionId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/telemetry/${sessionId}`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        await response.json();
      }
    } catch (caught) {
      console.error("Failed to fetch telemetry events:", caught);
    }
  };

  const fetchMonitoringSessions = async () => {
    setIsLoadingMonitoring(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/interview/sessions`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setMonitoringSessions(data || []);
        if (data.length > 0 && !selectedActiveSession) {
          setSelectedActiveSession(data[0]);
          void fetchSessionMonitoringDetails(data[0].session_id);
        }
      }
    } catch (caught) {
      console.error("Failed to load monitoring sessions:", caught);
    } finally {
      setIsLoadingMonitoring(false);
    }
  };

  const fetchSessionMonitoringDetails = async (sessionId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/interview/session/${sessionId}/details`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setSessionDetails(data);
      }
    } catch (caught) {
      console.error("Failed to load session monitoring details:", caught);
    }
  };

  const fetchSessionPlan = async (sessionId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/planner/${sessionId}`, {
        headers: getAuthHeaders()
      });
      if (response.ok) {
        const data = await response.json();
        setPlan(data);
      }
    } catch (caught) {
      console.error("Failed to fetch session plan:", caught);
    }
  };

  const handleStageChange = async (candidateId: string, newStage: string) => {
    setReportCandidates(prev =>
      prev.map(c => {
        if (c.candidate_id === candidateId) {
          let updatedDecision = c.decision;
          if (newStage === "Accepted") updatedDecision = "Hire";
          else if (newStage === "Rejected") updatedDecision = "Reject";
          else if (newStage === "Evaluation Generated") updatedDecision = "Hold";
          else if (newStage === "Screened") updatedDecision = "Screened";
          return {
            ...c,
            status: newStage,
            decision: updatedDecision,
          };
        }
        return c;
      })
    );

    try {
      await fetch(`${API_BASE}/api/v1/report/update-stage`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          candidate_id: candidateId,
          stage: newStage,
        }),
      });
    } catch (err) {
      console.error("Failed to update candidate stage:", err);
    }
  };

  const editStepField = (stepIdx: number, field: string, value: string) => {
    if (!plan) return;
    const updatedSteps = [...plan.steps];
    const detail = typeof updatedSteps[stepIdx] === "string" ? { objective: updatedSteps[stepIdx] } : { ...updatedSteps[stepIdx] };
    if (field === "skills_probed") {
      detail.skills_probed = value.split(",").map(s => s.trim()).filter(Boolean);
    } else {
      detail[field] = value;
    }
    updatedSteps[stepIdx] = detail;
    setPlan({ ...plan, steps: updatedSteps });
  };

  const addStep = () => {
    if (!plan) return;
    const updatedSteps = [...plan.steps, { objective: "New Objective Stage", skills_probed: [] }];
    setPlan({ ...plan, steps: updatedSteps });
  };

  const deleteStep = (idx: number) => {
    if (!plan) return;
    const updatedSteps = plan.steps.filter((_: any, i: number) => i !== idx);
    setPlan({ ...plan, steps: updatedSteps });
  };

  const saveCustomPlan = async (sessionId: string, steps: any[]) => {
    setIsSavingPlan(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/planner/update`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ session_id: sessionId, steps })
      });
      if (response.ok) {
        setNotice("Custom interviewer plan steps successfully persisted!");
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsSavingPlan(false);
    }
  };

  const fetchSystemPrompt = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/system-prompt`, {
        headers: getAuthHeaders()
      });
      const data = await response.json();
      if (response.ok) {
        setCustomSystemPrompt(data.system_prompt || "");
      }
    } catch (caught) {
      console.error(caught);
    }
  };

  const saveSystemPrompt = async () => {
    setIsSavingPrompt(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/report/system-prompt`, {
        method: "POST",
        headers: getAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ system_prompt: customSystemPrompt })
      });
      if (response.ok) {
        setNotice("Default AI Interviewer persona updated successfully!");
      }
    } catch (caught) {
      console.error(caught);
    } finally {
      setIsSavingPrompt(false);
    }
  };

  useEffect(() => {
    if (!isAuthenticated) return;

    // 1. Always ensure jobs are loaded dynamically
    void fetchJobs();

    // 2. Tab-specific live dynamic queries
    if (dashboardTab === "settings") {
      void fetchSystemPrompt();
    }
    if (dashboardTab === "models") {
      void fetchModelsList();
    }
    if (dashboardTab === "active") {
      void fetchMonitoringSessions();
    }
    if (dashboardTab === "rankings") {
      void fetchJobs();
      if (selectedRankJobId) {
        void fetchLatestRankingResults(selectedRankJobId);
      }
    }
    const reportsTabs = ["reports", "analytics", "kanban", "monitoring", "custom_plans", "active"];
    if (reportsTabs.includes(dashboardTab)) {
      void fetchReports();
      void fetchMonitoringSessions();
    }
  }, [dashboardTab, isAuthenticated, selectedRankJobId]);

  const activeIndex = pages.findIndex((item) => item.id === page);

  const selectFiles = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setResumeFiles(Array.from(e.target.files));
    }
  };

  // Candidate / Invite Landing Pages bypass recruiter authentication
  const isCandidateFacingPage = page === "invite-landing" || (page === "candidate-launcher" && userRole === "candidate");

  // Authentication Layout
  if (!isAuthenticated && !isCandidateFacingPage) {
    return (
      <div className="min-h-screen bg-[#04060f] flex items-center justify-center p-6 text-slate-200">
        <div className="max-w-md w-full rounded-3xl border border-slate-800 bg-[#090d1c] p-8 shadow-2xl space-y-6 text-center">
          <div className="flex items-center justify-center">
            <SRMLogo scale={1.15} />
          </div>

          <div className="flex rounded-xl bg-slate-900/60 p-1 border border-slate-800/80">
            <button
              onClick={() => { setAuthPortal("recruiter"); setIsSignUp(false); setError(""); }}
              className={`flex-1 rounded-lg py-2.5 text-xs font-bold transition ${authPortal === "recruiter" ? "bg-sky-400 text-slate-950" : "text-slate-400 hover:text-slate-200"}`}
            >
              💼 Recruiter Portal
            </button>
            <button
              onClick={() => { setAuthPortal("candidate"); setIsSignUp(false); setError(""); }}
              className={`flex-1 rounded-lg py-2.5 text-xs font-bold transition ${authPortal === "candidate" ? "bg-sky-400 text-slate-950" : "text-slate-400 hover:text-slate-200"}`}
            >
              🎙️ Candidate Portal
            </button>
          </div>

          {error && <Message kind="error" text={error} />}
          {notice && <Message kind="notice" text={notice} />}

          {authPortal === "candidate" ? (
            <div className="space-y-4">
              <p className="text-xs text-slate-400 leading-relaxed text-left">
                If you were invited to take a technical voice interview, enter your unique **Session ID** received via invitation email below.
              </p>
              <div className="text-left">
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Candidate Session ID</label>
                <input
                  type="text"
                  required
                  value={candidateSessionId}
                  onChange={(e) => setCandidateSessionId(e.target.value)}
                  className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none focus:border-sky-400"
                  placeholder="E.g., f8e9a2b1-4c12..."
                />
              </div>
              <button
                onClick={() => {
                  if (!candidateSessionId.trim()) {
                    setError("Please enter a valid session ID.");
                  } else {
                    setUserRole("candidate");
                    navigate("candidate-launcher");
                    setIsAuthenticated(true);
                  }
                }}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-emerald-400 to-teal-400 px-5 py-3 text-sm font-bold text-slate-950 transition"
              >
                Join Assessment Room <ArrowRight size={16} />
              </button>
            </div>
          ) : (
            <>
              <form onSubmit={async (e) => {
                e.preventDefault();
                setError("");
                setIsLoggingIn(true);
                try {
                  if (isSignUp) {
                    let response = await fetch(`${API_BASE}/api/v1/auth/signup`, {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({
                        email: loginEmail,
                        password: loginPassword,
                        full_name: signUpName,
                        role: authPortal
                      })
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(errorMessage(data, "Registration failed."));
                    
                    // Auto login and route to company selection
                    setIsAuthenticated(true);
                    localStorage.setItem("ats_auth", "true");
                    localStorage.setItem("ats_email", loginEmail);
                    localStorage.setItem("ats_user_role", authPortal);
                    setUserRole(authPortal);
                    setCurrentUserEmail(loginEmail);
                    setNotice("Account created! Please select your enterprise organization.");
                    navigate("select-company");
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
                    if (!response.ok) throw new Error(errorMessage(data, "Invalid email or password."));
                    const assignedRole = ((data.candidate?.role || authPortal) as "recruiter" | "candidate");
                    setIsAuthenticated(true);
                    localStorage.setItem("ats_auth", "true");
                    localStorage.setItem("ats_email", loginEmail);
                    localStorage.setItem("ats_user_role", assignedRole);
                    setUserRole(assignedRole);
                    if (data.access_token) {
                      localStorage.setItem("ats_token", data.access_token);
                    }
                    setCurrentUserEmail(loginEmail);
                    navigate("select-company");
                  }
                } catch (err) {
                  const rawMsg = err instanceof Error ? err.message : "Authentication failed.";
                  if (rawMsg.toLowerCase().includes("failed to fetch") || rawMsg.toLowerCase().includes("networkerror")) {
                    setError(`Unable to connect to backend server at ${API_BASE}. Please check your connection or refresh the page.`);
                  } else {
                    setError(rawMsg);
                  }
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
                      className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm leading-6 text-slate-200 outline-none focus:border-sky-400"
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
                    placeholder="monishpandian2006@gmail.com"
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
          <button onClick={() => navigate(userRole === "candidate" ? "candidate-launcher" : "dashboard")} className="flex items-center gap-3 text-left hover:opacity-90 transition">
            <SRMLogo scale={0.75} />
          </button>
          <div className="flex items-center gap-6">
            {page === "invite-landing" ? (
              <div className="flex items-center gap-2 text-xs font-bold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-3 py-1.5 rounded-full">
                <Sparkles size={13} /> Candidate Assessment Portal
              </div>
            ) : userRole === "candidate" ? (
              <button
                onClick={() => navigate("candidate-launcher")}
                className={`text-xs font-bold transition ${page === "candidate-launcher" ? "text-emerald-400" : "text-slate-400 hover:text-slate-200"}`}
              >
                🎙️ Candidate Interview Room
              </button>
            ) : (
              <div className="flex items-center gap-3">
                <button
                  onClick={() => navigate("dashboard")}
                  className={`text-xs font-bold transition ${page === "dashboard" && dashboardTab !== "models" ? "text-sky-400" : "text-slate-400 hover:text-slate-200"}`}
                >
                  📊 Dashboard Panel
                </button>

                {isAuthenticated && (
                  <button
                    onClick={() => {
                      navigate("dashboard");
                      setDashboardTab("models");
                    }}
                    className={`flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-bold transition shadow-sm ${
                      dashboardTab === "models" && page === "dashboard"
                        ? "border-sky-400 bg-sky-500/20 text-sky-300 ring-2 ring-sky-400/30"
                        : "border-indigo-500/40 bg-indigo-500/10 text-indigo-300 hover:bg-indigo-500/20 hover:border-indigo-400"
                    }`}
                    title="Click to configure AI Models, Groq, Gemini & Ollama"
                  >
                    <Cpu size={14} className="text-indigo-400" />
                    <span className="hidden sm:inline">Active Model:</span>
                    <span className="rounded bg-indigo-950/80 px-2 py-0.5 text-[11px] font-mono font-bold uppercase text-indigo-200 border border-indigo-500/30">
                      {selectedProvider === "groq" ? "⚡ Groq" : selectedProvider === "gemini" ? "✨ Gemini" : "💻 Ollama"}: {selectedModelName}
                    </span>
                    <Sliders size={12} className="opacity-70" />
                  </button>
                )}
              </div>
            )}
            {isAuthenticated && (
              <>
                <button
                  onClick={() => navigate("select-company")}
                  className="flex items-center gap-2 rounded-xl border border-slate-700/80 bg-[#080c19] px-3 py-1.5 text-xs font-bold text-slate-200 hover:border-sky-400 hover:bg-sky-500/10 transition shadow-sm"
                  title="Switch Target Enterprise / Organization"
                >
                  <span className="text-sm">🏢</span>
                  <span className="max-w-[130px] truncate text-sky-300 font-semibold">{selectedCompany}</span>
                  <span className="text-[10px] text-slate-500 font-normal">▼</span>
                </button>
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
              </>
            )}
          </div>
        </div>
      </header>

      {page !== "dashboard" && page !== "candidate-launcher" && page !== "invite-landing" && page !== "select-company" && userRole !== "candidate" && (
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

          {/* ── CANDIDATE SECURE TOKEN LANDING ── */}
          {page === "invite-landing" && (
            <div className="mx-auto max-w-2xl rounded-3xl border border-slate-800 bg-[#0b1022] p-8 shadow-2xl sm:p-10 text-left space-y-6">
              <div className="border-b border-slate-800 pb-4">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-500/10 px-3 py-1 text-xs font-bold text-indigo-300 border border-indigo-500/20 mb-2">
                  <Shield size={13} /> Hashed Secure Invite
                </span>
                <h1 className="text-3xl font-bold tracking-tight text-white">AI Interview Invitation</h1>
                <p className="text-sm text-slate-400 mt-1">Verified Assessment Token: <strong className="text-sky-300 font-mono">{inviteToken.substring(0, 10)}...</strong></p>
              </div>

              {isValidatingInvite ? (
                <div className="py-12 text-center text-slate-400 space-y-3">
                  <LoaderCircle className="animate-spin text-sky-400 mx-auto" size={32} />
                  <p className="text-xs">Validating one-time token...</p>
                </div>
              ) : inviteError ? (
                <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-5 text-center space-y-4">
                  <CircleAlert className="text-rose-400 mx-auto" size={32} />
                  <h3 className="text-base font-bold text-white">Invitation Link Blocked</h3>
                  <p className="text-xs text-slate-400">{inviteError}</p>
                </div>
              ) : inviteDetails ? (
                <div className="space-y-6">
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-5 space-y-3">
                    <p className="text-sm text-slate-300">Hello <strong>{inviteDetails.candidate_name}</strong>,</p>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      You are invited to conduct an automated conversational interview for the role of <strong>{inviteDetails.job_title}</strong>.
                    </p>
                    <div className="flex items-center gap-2 text-xs font-bold text-amber-400 bg-amber-400/5 border border-amber-400/20 rounded-lg p-2 mt-2">
                      <Clock size={14} /> Link Expires on: {new Date(inviteDetails.expires_at).toLocaleString()}
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-5 space-y-4">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                      <Shield size={14} className="text-sky-400" /> Consent & Privacy Agreement
                    </h3>
                    <p className="text-xs text-slate-500 leading-relaxed">
                      To ensure security and candidate authentication, focus monitoring logs (blur, tab switches) are captured during the assessment. Webcams and microphone checks are performed to ensure setup readiness.
                    </p>
                    <label className="flex items-center gap-3 cursor-pointer text-xs text-slate-300">
                      <input
                        type="checkbox"
                        checked={candidateConsent}
                        onChange={(e) => setCandidateConsent(e.target.checked)}
                        className="rounded border-slate-700 bg-slate-950 accent-sky-400 h-4 w-4"
                      />
                      I agree to the proctoring guidelines and consent to focus tracking.
                    </label>
                  </div>

                  <button
                    onClick={launchCandidateInterview}
                    disabled={!candidateConsent || isLaunchingInvite}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-emerald-400 to-teal-400 px-5 py-4 text-base font-black text-slate-950 shadow-xl transition disabled:opacity-50"
                  >
                    {isLaunchingInvite ? <><LoaderCircle className="animate-spin" size={18} /> Launching assess room...</> : "Launch Technical Assessment Room"}
                  </button>
                </div>
              ) : null}
            </div>
          )}

          {/* ── CANDIDATE LAUNCHER ── */}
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
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#c27c19]/10 text-amber-500 border border-amber-500/20">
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

          {page === "select-company" && (
            <div className="mx-auto max-w-4xl space-y-8 py-4">
              {/* Header Banner */}
              <div className="rounded-3xl border border-slate-800 bg-gradient-to-br from-[#090d1c] via-[#0d1530] to-[#070b19] p-8 shadow-2xl text-center space-y-3 relative overflow-hidden">
                <div className="absolute top-0 right-0 -mr-16 -mt-16 w-64 h-64 bg-sky-500/10 rounded-full blur-3xl pointer-events-none" />
                <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/30 bg-sky-400/10 px-3.5 py-1 text-xs font-bold uppercase tracking-widest text-sky-300">
                  <Sparkles size={13} /> Enterprise Workspace Selection
                </div>
                <h1 className="text-3xl font-extrabold text-white sm:text-4xl">Select Enterprise Organization</h1>
                <p className="text-sm text-slate-400 max-w-xl mx-auto leading-relaxed">
                  Choose the target company and department to configure custom ATS scoring rubrics, job description benchmarks, and AI interview personas.
                </p>
              </div>

              {/* Form & Selection Card */}
              <div className="grid gap-6 md:grid-cols-2">
                {/* Left Card: Company & Dept Dropdowns */}
                <div className="rounded-3xl border border-slate-800 bg-[#090d1c] p-6 shadow-xl space-y-5">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                    <span>🏢</span> Primary Organization
                  </h2>

                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Company / Enterprise</label>
                    <select
                      value={selectedCompany === "custom" ? "custom" : selectedCompany}
                      onChange={(e) => {
                        const val = e.target.value;
                        if (val === "custom") {
                          setSelectedCompany("custom");
                        } else {
                          setSelectedCompany(val);
                          const comp = ENTERPRISE_COMPANIES.find(c => c.name === val);
                          if (comp && comp.departments.length > 0) {
                            setSelectedDepartment(comp.departments[0]);
                          }
                        }
                      }}
                      className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm font-bold text-white outline-none transition focus:border-sky-400"
                    >
                      {ENTERPRISE_COMPANIES.map((c) => (
                        <option key={c.id} value={c.name} className="bg-[#090d1c] py-1 text-white">
                          {c.icon} {c.name} — {c.industry}
                        </option>
                      ))}
                      <option value="custom" className="bg-[#090d1c] py-1 text-sky-300">➕ Custom Organization / Other Company...</option>
                    </select>
                  </div>

                  {selectedCompany === "custom" && (
                    <div>
                      <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Custom Company Name</label>
                      <input
                        type="text"
                        value={customCompanyInput}
                        onChange={(e) => setCustomCompanyInput(e.target.value)}
                        placeholder="E.g., Acme Robotics Corp"
                        className="w-full rounded-xl border border-sky-500/50 bg-[#070b19] px-4 py-3 text-sm text-white outline-none focus:border-sky-400"
                      />
                    </div>
                  )}

                  <div>
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Target Department / Division</label>
                    <select
                      value={selectedDepartment === "custom_dept" ? "custom_dept" : selectedDepartment}
                      onChange={(e) => {
                        setSelectedDepartment(e.target.value);
                      }}
                      className="w-full rounded-xl border border-slate-700 bg-[#070b19] px-4 py-3 text-sm font-bold text-white outline-none transition focus:border-sky-400"
                    >
                      {ENTERPRISE_COMPANIES.find(c => c.name === selectedCompany)?.departments.map((dept, i) => (
                        <option key={i} value={dept} className="bg-[#090d1c] py-1 text-white">
                          {dept}
                        </option>
                      )) || (
                        <>
                          <option value="Software Engineering" className="bg-[#090d1c]">Software Engineering</option>
                          <option value="Automotive Embedded" className="bg-[#090d1c]">Automotive Embedded</option>
                          <option value="Cloud Operations" className="bg-[#090d1c]">Cloud Operations</option>
                        </>
                      )}
                      <option value="custom_dept" className="bg-[#090d1c] py-1 text-sky-300">➕ Custom Department / Division...</option>
                    </select>
                  </div>

                  {selectedDepartment === "custom_dept" && (
                    <div>
                      <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Custom Department Name</label>
                      <input
                        type="text"
                        value={customDeptInput}
                        onChange={(e) => setCustomDeptInput(e.target.value)}
                        placeholder="E.g., Applied AI & Robotics Lab"
                        className="w-full rounded-xl border border-sky-500/50 bg-[#070b19] px-4 py-3 text-sm text-white outline-none focus:border-sky-400"
                      />
                    </div>
                  )}

                  <div className="pt-2">
                    <button
                      onClick={() => {
                        const finalCompany = selectedCompany === "custom" ? (customCompanyInput.trim() || "Custom Enterprise") : selectedCompany;
                        const finalDept = selectedDepartment === "custom_dept" ? (customDeptInput.trim() || "General Engineering") : selectedDepartment;
                        setSelectedCompany(finalCompany);
                        setSelectedDepartment(finalDept);
                        localStorage.setItem("ats_selected_company", finalCompany);
                        localStorage.setItem("ats_selected_department", finalDept);
                        if (userRole === "candidate") {
                          navigate("candidate-launcher");
                        } else {
                          navigate("dashboard");
                        }
                      }}
                      className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-400 via-blue-500 to-indigo-500 px-6 py-3.5 text-sm font-extrabold text-slate-950 shadow-lg shadow-sky-500/25 transition hover:scale-[1.01] hover:brightness-110"
                    >
                      🚀 Confirm & Enter Workspace <ArrowRight size={16} />
                    </button>
                  </div>
                </div>

                {/* Right Card: Active Enterprise Summary */}
                <div className="rounded-3xl border border-slate-800 bg-[#090d1c] p-6 shadow-xl flex flex-col justify-between space-y-5">
                  <div className="space-y-4">
                    <h2 className="text-sm font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                      <span>📌</span> Active Selection Preview
                    </h2>
                    
                    <div className="rounded-2xl border border-sky-500/30 bg-sky-500/5 p-5 space-y-3">
                      <div className="flex items-center gap-3">
                        <span className="text-3xl">
                          {ENTERPRISE_COMPANIES.find(c => c.name === selectedCompany)?.icon || "🏢"}
                        </span>
                        <div>
                          <p className="text-xs text-sky-400 font-bold uppercase tracking-wider">Configured Company</p>
                          <p className="text-lg font-black text-white">
                            {selectedCompany === "custom" ? (customCompanyInput || "Custom Organization") : selectedCompany}
                          </p>
                        </div>
                      </div>
                      <div className="border-t border-sky-500/20 pt-3">
                        <p className="text-xs text-slate-400">Target Department:</p>
                        <p className="text-sm font-bold text-sky-200">
                          {selectedDepartment === "custom_dept" ? (customDeptInput || "Custom Division") : selectedDepartment}
                        </p>
                      </div>
                    </div>

                    <div className="space-y-2 text-xs text-slate-400 leading-relaxed">
                      <p className="flex items-center gap-2 text-slate-300">
                        <CheckCircle2 size={14} className="text-emerald-400" /> Auto-populated in new Job Descriptions
                      </p>
                      <p className="flex items-center gap-2 text-slate-300">
                        <CheckCircle2 size={14} className="text-emerald-400" /> Customized AI interviewer persona & role criteria
                      </p>
                      <p className="flex items-center gap-2 text-slate-300">
                        <CheckCircle2 size={14} className="text-emerald-400" /> Switch company anytime from the header
                      </p>
                    </div>
                  </div>

                  <button
                    onClick={() => {
                      if (userRole === "candidate") {
                        navigate("candidate-launcher");
                      } else {
                        navigate("dashboard");
                      }
                    }}
                    className="text-xs font-bold text-slate-400 hover:text-slate-200 text-center py-2"
                  >
                    Skip for now &gt;
                  </button>
                </div>
              </div>

              {/* Quick Select Company Grid */}
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-widest text-slate-400">Featured Enterprises & Partner Orgs</h3>
                  <span className="text-xs text-slate-500">Click any card to select</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {ENTERPRISE_COMPANIES.map((c) => {
                    const isSelected = selectedCompany === c.name;
                    return (
                      <div
                        key={c.id}
                        onClick={() => {
                          setSelectedCompany(c.name);
                          if (c.departments.length > 0) {
                            setSelectedDepartment(c.departments[0]);
                          }
                        }}
                        className={`cursor-pointer rounded-2xl border p-4 transition text-left flex flex-col justify-between gap-3 ${
                          isSelected
                            ? "border-sky-400 bg-sky-500/10 shadow-lg shadow-sky-500/10 ring-2 ring-sky-400/40"
                            : "border-slate-800 bg-[#080c19] hover:border-slate-700 hover:bg-slate-900/60"
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-2xl">{c.icon}</span>
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${c.badgeColor}`}>
                            {isSelected ? "Active" : "Select"}
                          </span>
                        </div>
                        <div>
                          <p className="text-sm font-bold text-white">{c.name}</p>
                          <p className="text-[11px] text-slate-400 line-clamp-1 mt-0.5">{c.industry}</p>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {page === "welcome" && (
            <div className="grid items-center gap-12 lg:grid-cols-[1.15fr_0.85fr]">
              <div>
                <p className="mb-5 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.2em] text-sky-400"><Sparkles size={15} /> Guided recruitment workflow</p>
                <h1 className="max-w-3xl text-4xl font-bold leading-tight tracking-tight text-white sm:text-6xl">Decoupled Bulk Resume ATS & Interview</h1>
                <p className="mt-6 max-w-2xl text-base leading-7 text-slate-400">Parse multiple candidate CVs concurrently, define Job Description weights later, compute transparent comparative rankings, and invite candidates securely.</p>
                <button onClick={() => navigate("dashboard")} className="mt-8 inline-flex items-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-sky-300">
                  Enter Recruiter Workspace <ArrowRight size={17} />
                </button>

                {/* Platform metric badges */}
                <div className="mt-10 grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-sky-400"><Zap size={14} /> Parallel Parsing</p>
                    <p className="mt-1 text-lg font-black text-white">Concurrent <span className="text-[10px] font-normal text-slate-500">parsing</span></p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-emerald-400"><Target size={14} /> Transparent ATS</p>
                    <p className="mt-1 text-lg font-black text-white">Audit score <span className="text-[10px] font-normal text-slate-500">criteria</span></p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-amber-400"><Shield size={14} /> Secure Invites</p>
                    <p className="mt-1 text-lg font-black text-white">One-time <span className="text-[10px] font-normal text-slate-500">hashed token</span></p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-indigo-400"><BrainCircuit size={14} /> Decoupled Run</p>
                    <p className="mt-1 text-lg font-black text-white">Ingest first <span className="text-[10px] font-normal text-slate-500">rank later</span></p>
                  </div>
                </div>
              </div>
              <div className="rounded-3xl border border-slate-800 bg-gradient-to-br from-slate-900 to-[#0a1024] p-7 shadow-2xl shadow-black/20">
                <div className="flex gap-4 pb-7">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-sky-400/20 bg-sky-400/10 text-sm font-bold text-sky-300">01</span>
                  <div><h2 className="text-sm font-bold text-white">Bulk Ingestion</h2><p className="mt-1 text-xs leading-5 text-slate-500">Upload resumes in bulk. Original PDFs are stored securely and parsed concurrently without a JD constraint.</p></div>
                </div>
                <div className="flex gap-4 pb-7">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-sky-400/20 bg-sky-400/10 text-sm font-bold text-sky-300">02</span>
                  <div><h2 className="text-sm font-bold text-white">Manage Roles & Weights</h2><p className="mt-1 text-xs leading-5 text-slate-500">Define job criteria, certifications, and score weights dynamically, creating incremental JD versions.</p></div>
                </div>
                <div className="flex gap-4">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-sky-400/20 bg-sky-400/10 text-sm font-bold text-sky-300">03</span>
                  <div><h2 className="text-sm font-bold text-white">Transparent Rankings & Invites</h2><p className="mt-1 text-xs leading-5 text-slate-500">Rank candidates using weight rules. Check score evidence, select candidates to bulk-invite with hashed links.</p></div>
                </div>
              </div>
            </div>
          )}

          {page === "dashboard" && (
            <div className="space-y-6">
              {/* Tab Navigation */}
              <div className="flex flex-wrap border-b border-slate-800 pb-px gap-2">
                <button
                  onClick={() => setDashboardTab("jobs")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "jobs" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Briefcase size={14} /> Job Profiles
                </button>
                <button
                  onClick={() => setDashboardTab("batches")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "batches" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Upload size={14} /> Ingest Batches
                </button>
                <button
                  onClick={() => setDashboardTab("rankings")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "rankings" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Sliders size={14} /> Rank & Invite
                </button>
                <button
                  onClick={() => setDashboardTab("analytics")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "analytics" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <BarChart3 size={14} /> Analytics
                </button>
                <button
                  onClick={() => setDashboardTab("reports")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "reports" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Mail size={14} /> Reports & scorecards
                </button>
                <button
                  onClick={() => setDashboardTab("kanban")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "kanban" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Plus size={14} /> Pipeline Kanban
                </button>
                <button
                  onClick={() => setDashboardTab("active")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "active" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Eye size={14} /> Monitoring
                </button>
                <button
                  onClick={() => setDashboardTab("plan")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "plan" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Settings size={14} /> Custom plans
                </button>
                <button
                  onClick={() => setDashboardTab("settings")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "settings" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Sliders size={14} /> Persona Settings
                </button>
                <button
                  onClick={() => setDashboardTab("models")}
                  className={`border-b-2 px-4 py-3 text-xs font-bold uppercase tracking-wider transition flex items-center gap-2 ${
                    dashboardTab === "models" ? "border-sky-400 text-sky-400" : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Cpu size={14} /> AI Models & Testing
                </button>
              </div>

              {/* ── JOBS CONFIG TAB ── */}
              {dashboardTab === "jobs" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6">
                    <div className="flex justify-between items-center">
                      <h2 className="text-lg font-bold text-white">Active Jobs</h2>
                      <button
                        onClick={() => { setIsCreatingJob(true); setSelectedJob(null); clearJobForm(); setWizardStep(1); setMaxWizardStepReached(1); }}
                        className="rounded-lg bg-sky-400 p-2 text-xs font-bold text-slate-950 transition hover:bg-sky-300 flex items-center gap-1"
                      >
                        <Plus size={14} /> New Job
                      </button>
                    </div>
                    
                    <div className="space-y-2">
                      {jobs.map((job) => (
                        <div
                          key={job.id}
                          className={`rounded-xl border p-4 text-left cursor-pointer transition ${selectedJob?.id === job.id ? "border-sky-400/50 bg-sky-400/10" : "border-slate-800 bg-[#080c19] hover:border-slate-700"}`}
                          onClick={() => {
                            setSelectedJob(job);
                            setIsCreatingJob(true);
                            setJdTitle(job.title);
                            setJdDept(job.department || "");
                            setJdLoc(job.location || "");
                            setJdText(job.description);
                            setJdReqSkills((job.criteria?.required_skills || []).join(", "));
                            setJdPrefSkills((job.criteria?.preferred_skills || []).join(", "));
                            setJdMinExp(job.criteria?.min_experience || 0);
                            setJdEducation(((job.criteria?.requirements || {}).education || []).join(", "));
                            setJdCerts(((job.criteria?.requirements || {}).certifications || []).join(", "));
                            setWizardStep(3);
                            setMaxWizardStepReached(3);
                            void fetchLatestRankingResults(job.id);
                          }}
                        >
                          <div className="flex justify-between items-start">
                            <strong className="block text-sm text-white">{job.title}</strong>
                            <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-bold text-slate-400">v{job.version}</span>
                          </div>
                          <span className="block text-xs text-slate-500 mt-1">{job.department} · {job.location}</span>
                          <button
                            onClick={(e) => { e.stopPropagation(); void handleDeleteJob(job.id); }}
                            className="mt-3 text-[11px] font-bold text-rose-400 hover:underline flex items-center gap-1"
                          >
                            <Trash2 size={12} /> Delete Job Profile
                          </button>
                        </div>
                      ))}
                      {jobs.length === 0 && <p className="text-center py-6 text-xs text-slate-500">No job profiles configured yet.</p>}
                    </div>
                  </aside>

                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 space-y-6">
                    {isCreatingJob || selectedJob ? (
                      <div className="flex flex-col space-y-6">
                        {/* SRM Wizard Progress Bar */}
                        <div className="flex items-center justify-between border-b border-slate-800 pb-4">
                          <div className="flex items-center gap-6 flex-wrap">
                            {[
                              { step: 1, label: "Define the Role" },
                              { step: 2, label: "Add Candidates" },
                              { step: 3, label: "Review Shortlist" }
                            ].map((item, idx) => {
                              const active = wizardStep === item.step;
                              const completed = maxWizardStepReached > item.step;
                              const clickable = maxWizardStepReached >= item.step;
                              return (
                                <button
                                  key={item.step}
                                  type="button"
                                  disabled={!clickable}
                                  onClick={() => setWizardStep(item.step)}
                                  className={`flex items-center gap-2 text-xs font-bold transition ${
                                    active ? "text-sky-400" : clickable ? "text-slate-300 hover:text-white" : "text-slate-600 cursor-not-allowed"
                                  }`}
                                >
                                  <span className={`grid h-6 w-6 place-items-center rounded-full text-[10px] font-bold border ${
                                    active ? "bg-sky-400 text-slate-950 border-sky-400" : completed ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" : "bg-slate-950 text-slate-500 border-slate-800"
                                  }`}>
                                    {completed ? "✓" : item.step}
                                  </span>
                                  {item.label}
                                  {idx < 2 && <span className="text-slate-700 ml-4 font-normal">|</span>}
                                </button>
                              );
                            })}
                          </div>
                          <button
                            type="button"
                            onClick={() => { setIsCreatingJob(false); setSelectedJob(null); clearJobForm(); }}
                            className="text-xs font-bold text-slate-400 hover:text-slate-200 border border-slate-800 px-3 py-1.5 rounded-lg transition"
                          >
                            Cancel
                          </button>
                        </div>

                        {/* Step 1: Define the Role */}
                        {wizardStep === 1 && (
                          <form onSubmit={handleCreateJob} className="space-y-4 text-left">
                            <h2 className="text-xl font-bold text-white">{selectedJob ? `Edit Job Profile (Increments Version)` : "Define New Job Description"}</h2>
                            
                            <div className="grid grid-cols-3 gap-4">
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Job Title</label>
                                <input type="text" required value={jdTitle} onChange={(e) => setJdTitle(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Department</label>
                                <input type="text" value={jdDept} onChange={(e) => setJdDept(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Location</label>
                                <input type="text" value={jdLoc} onChange={(e) => setJdLoc(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                            </div>

                            <div>
                              <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Full Job Description Text</label>
                              <textarea rows={6} required value={jdText} onChange={(e) => setJdText(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400 leading-relaxed" />
                            </div>

                            <div className="flex justify-between items-center border-t border-slate-800 pt-4">
                              <button
                                type="button"
                                onClick={handleAISkillsExtraction}
                                disabled={isExtractingSkills}
                                className="rounded-xl border border-sky-400/30 px-4 py-2 text-xs font-bold text-sky-300 transition hover:bg-sky-400/10 flex items-center gap-1.5"
                              >
                                {isExtractingSkills ? <LoaderCircle size={14} className="animate-spin" /> : <Sparkles size={14} />} Extract Skills and Parameters via AI
                              </button>
                            </div>

                            <div className="grid grid-cols-2 gap-4 border-t border-slate-800 pt-4">
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Required Skills (Comma separated)</label>
                                <input type="text" value={jdReqSkills} onChange={(e) => setJdReqSkills(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Preferred Skills (Nice-to-have)</label>
                                <input type="text" value={jdPrefSkills} onChange={(e) => setJdPrefSkills(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                            </div>

                            <div className="grid grid-cols-3 gap-4">
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Min Experience (Years)</label>
                                <input type="number" value={jdMinExp} onChange={(e) => setJdMinExp(Number(e.target.value))} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Must-Have Education (E.g. MS, BS)</label>
                                <input type="text" value={jdEducation} onChange={(e) => setJdEducation(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                              <div>
                                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Mandatory Certifications</label>
                                <input type="text" value={jdCerts} onChange={(e) => setJdCerts(e.target.value)} className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400" />
                              </div>
                            </div>

                            {/* Normalized Score Weights preview */}
                            <div className="rounded-xl border border-sky-500/10 bg-sky-500/[0.02] p-4 text-xs space-y-2">
                              <p className="font-bold text-sky-400 flex items-center gap-1"><Sliders size={13} /> Configured Match Score Weights (Sum: 100%)</p>
                              <ul className="grid grid-cols-5 gap-2 text-slate-400">
                                <li>Required-skills: <strong>45%</strong></li>
                                <li>Min Experience: <strong>20%</strong></li>
                                <li>Project Relevance: <strong>15%</strong></li>
                                <li>Preferred skills: <strong>10%</strong></li>
                                <li>Education/Certs: <strong>10%</strong></li>
                              </ul>
                            </div>

                            <div className="flex gap-2 justify-end border-t border-slate-800 pt-4">
                              <button type="submit" className="rounded-lg bg-sky-400 px-5 py-2 text-xs font-bold text-slate-950 hover:bg-sky-300 transition flex items-center gap-1">
                                Next: Add Candidates <ArrowRight size={14} />
                              </button>
                            </div>
                          </form>
                        )}

                        {/* Step 2: Add Candidates */}
                        {wizardStep === 2 && (
                          <div className="space-y-6 text-left">
                            <div>
                              <h3 className="text-sm font-bold text-white mb-1">Add Resumes for {selectedJob?.title}</h3>
                              <p className="text-xs text-slate-400 leading-relaxed">Drag & drop or select PDF resumes. Resumes will be parsed concurrently and automatically matched against the job parameters.</p>
                            </div>

                            <form onSubmit={handleBatchUpload} className="space-y-4">
                              <label className="group flex min-h-32 cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-700 bg-slate-950 p-6 text-center transition hover:border-sky-400/60 hover:bg-sky-400/[0.03]">
                                <input type="file" multiple accept="application/pdf,.pdf" onChange={selectFiles} className="sr-only" />
                                <span className="grid h-10 w-10 place-items-center rounded-xl bg-sky-400/10 text-sky-300"><Upload size={18} /></span>
                                <strong className="mt-3 text-xs text-white">
                                  {resumeFiles.length > 0 ? `${resumeFiles.length} resumes selected` : "Drag & drop PDF resumes here"}
                                </strong>
                                <span className="mt-1 text-[10px] text-slate-500">PDF formats only</span>
                              </label>

                              {resumeFiles.length > 0 && (
                                <div className="max-h-32 overflow-y-auto rounded-xl border border-slate-800 bg-[#080c19] p-3">
                                  <ul className="space-y-1">
                                    {resumeFiles.map((f, i) => (
                                      <li key={i} className="text-[10px] text-slate-400 truncate">📄 {f.name}</li>
                                    ))}
                                  </ul>
                                </div>
                              )}

                              <div className="flex justify-between items-center gap-4">
                                {maxWizardStepReached >= 3 && (
                                  <button
                                    type="button"
                                    onClick={() => setWizardStep(3)}
                                    className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-bold text-slate-300 hover:text-white transition"
                                  >
                                    Next: Review Shortlist →
                                  </button>
                                )}
                                <button
                                  type="submit"
                                  disabled={resumeFiles.length === 0 || isRanking}
                                  className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
                                >
                                  {isRanking ? <LoaderCircle className="animate-spin" size={14} /> : <Upload size={14} />} Start Bulk Ingestion
                                </button>
                              </div>
                            </form>

                            {selectedBatch && (
                              <div className="rounded-xl border border-slate-800 bg-[#080c19] p-4 text-left space-y-3">
                                <div className="flex justify-between items-center">
                                  <strong className="block text-xs font-bold text-white">Ingestion Batch Status: {selectedBatch.status}</strong>
                                  <span className="text-[10px] text-slate-500">Parsed: {selectedBatch.complete_count}/{selectedBatch.total_count}</span>
                                </div>
                                <div className="h-1.5 w-full bg-slate-900 rounded-full overflow-hidden">
                                  <div
                                    className="h-full bg-emerald-500 transition-all duration-500"
                                    style={{ width: `${(selectedBatch.complete_count / selectedBatch.total_count) * 100}%` }}
                                  />
                                </div>
                                {selectedBatch.error_list && selectedBatch.error_list.length > 0 && (
                                  <div className="bg-rose-500/10 rounded-lg p-2.5 border border-rose-500/20 text-[10px] text-rose-400">
                                    <strong className="block mb-1">Failed to parse:</strong>
                                    <ul className="list-disc pl-4 space-y-0.5">
                                      {selectedBatch.error_list.map((err, i) => (
                                        <li key={i}>{err.filename}: {err.error}</li>
                                      ))}
                                    </ul>
                                  </div>
                                )}
                              </div>
                            )}
                          </div>
                        )}

                        {/* Step 3: Review Shortlist */}
                        {wizardStep === 3 && (
                          <div className="space-y-4 text-left">
                            <div className="flex justify-between items-center">
                              <div>
                                <h3 className="text-sm font-bold text-white mb-1">Candidates Shortlist for {selectedJob?.title}</h3>
                                <p className="text-xs text-slate-400">Ranks candidates on a strict composite match formula against the current version requirement settings.</p>
                              </div>
                              <button
                                type="button"
                                onClick={() => selectedJob && fetchLatestRankingResults(selectedJob.id)}
                                className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:text-white transition"
                              >
                                Refresh List
                              </button>
                            </div>

                            {rankingResults.length > 0 ? (
                              <div className="space-y-4">
                                <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
                                  <table className="w-full text-xs">
                                    <thead>
                                      <tr className="border-b border-slate-200 bg-slate-50">
                                        <th className="px-4 py-3 text-center text-slate-700 font-bold w-12">
                                          <input
                                            type="checkbox"
                                            checked={selectedCandidatesToInvite.length === rankingResults.length}
                                            onChange={(e) => {
                                              if (e.target.checked) {
                                                setSelectedCandidatesToInvite(rankingResults.map(r => r.application_id));
                                              } else {
                                                setSelectedCandidatesToInvite([]);
                                              }
                                            }}
                                            className="rounded border-slate-300 bg-white accent-[#034DA1] h-3.5 w-3.5"
                                          />
                                        </th>
                                        <th className="px-4 py-3 text-center text-slate-700 font-bold w-12">Rank</th>
                                        <th className="px-4 py-3 text-left text-slate-700 font-bold">Candidate</th>
                                        <th className="px-4 py-3 text-center text-slate-700 font-bold w-20">Match Score</th>
                                        <th className="px-4 py-3 text-center text-slate-700 font-bold w-32">AI Content</th>
                                        <th className="px-4 py-3 text-left text-slate-700 font-bold">Missing Required Skills</th>
                                        <th className="px-4 py-3 text-left text-slate-700 font-bold w-40">Interview Link</th>
                                      </tr>
                                    </thead>
                                    <tbody>
                                      {rankingResults.map((r) => {
                                        const isChecked = selectedCandidatesToInvite.includes(r.application_id);
                                        return (
                                          <tr key={r.application_id} className="border-b border-slate-100 hover:bg-slate-50/80 transition-colors">
                                            <td className="px-4 py-3 text-center">
                                              <input
                                                type="checkbox"
                                                checked={isChecked}
                                                onChange={(e) => {
                                                  if (e.target.checked) {
                                                    setSelectedCandidatesToInvite([...selectedCandidatesToInvite, r.application_id]);
                                                  } else {
                                                    setSelectedCandidatesToInvite(selectedCandidatesToInvite.filter(id => id !== r.application_id));
                                                  }
                                                }}
                                                className="rounded border-slate-300 bg-white accent-[#034DA1] h-3.5 w-3.5"
                                              />
                                            </td>
                                            <td className="px-4 py-3 text-center font-bold text-slate-700">
                                              {r.rank === 1 ? "🥇" : r.rank === 2 ? "🥈" : r.rank === 3 ? "🥉" : r.rank}
                                            </td>
                                            <td className="px-4 py-3">
                                              <strong className="block text-slate-900 text-sm font-bold">{r.candidate_name}</strong>
                                              <span className="block text-[11px] text-slate-500 mt-0.5">{r.candidate_email}</span>
                                            </td>
                                            <td className="px-4 py-3 text-center font-black text-[#034DA1] text-sm">
                                              {Math.round(r.score)}%
                                            </td>
                                            <td className="px-4 py-3 text-center">
                                              {r.ai_content_level === "High" ? (
                                                <span
                                                  className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-[10px] font-bold text-rose-700 shadow-sm"
                                                  title={(r.ai_content_signals || []).join(" • ") || "High AI Generated Likelihood"}
                                                >
                                                  🔴 High ({Math.round(r.ai_content_score || 85)}%)
                                                </span>
                                              ) : r.ai_content_level === "Med" || r.ai_content_level === "Medium" ? (
                                                <span
                                                  className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-bold text-amber-700 shadow-sm"
                                                  title={(r.ai_content_signals || []).join(" • ") || "AI-Assisted Drafting"}
                                                >
                                                  🟡 Med ({Math.round(r.ai_content_score || 42)}%)
                                                </span>
                                              ) : (
                                                <span
                                                  className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700 shadow-sm"
                                                  title={(r.ai_content_signals || []).join(" • ") || "Natural Human Resume"}
                                                >
                                                  🟢 Low ({Math.round(r.ai_content_score || 8)}%)
                                                </span>
                                              )}
                                            </td>
                                            <td className="px-4 py-3">
                                              <div className="flex flex-wrap gap-1">
                                                {r.skill_gaps.slice(0, 3).map(gap => (
                                                  <span key={gap} className="rounded bg-rose-50 border border-rose-200 px-2 py-0.5 text-[10px] font-bold text-rose-700 uppercase">{gap}</span>
                                                ))}
                                                {r.skill_gaps.length === 0 && <span className="text-[11px] text-emerald-700 font-bold">✓ Fully Covered</span>}
                                              </div>
                                            </td>
                                            <td className="px-4 py-3">
                                              {r.invite_token ? (
                                                <div className="flex items-center gap-1.5">
                                                  <button
                                                    type="button"
                                                    onClick={() => {
                                                      const link = `${window.location.origin}/#/interview/invite/${r.invite_token}`;
                                                      navigator.clipboard.writeText(link);
                                                      alert("Copied interview link to clipboard:\n" + link);
                                                    }}
                                                    className="rounded bg-sky-50 border border-sky-200 px-2 py-1 text-[10px] font-bold text-sky-700 hover:bg-sky-100 transition"
                                                  >
                                                    📋 Copy Link
                                                  </button>
                                                  <a
                                                    href={`${window.location.origin}/#/interview/invite/${r.invite_token}`}
                                                    target="_blank"
                                                    rel="noreferrer"
                                                    className="rounded bg-emerald-50 border border-emerald-200 px-2 py-1 text-[10px] font-bold text-emerald-700 hover:bg-emerald-100 transition"
                                                  >
                                                    🚀 Launch
                                                  </a>
                                                </div>
                                              ) : (
                                                <span className="text-[10px] text-slate-400 font-medium">Not Invited</span>
                                              )}
                                            </td>
                                          </tr>
                                        );
                                      })}
                                    </tbody>
                                  </table>
                                </div>

                                {selectedCandidatesToInvite.length > 0 && (
                                  <div className="flex justify-end pt-2">
                                    <button
                                      onClick={handleBulkInvite}
                                      className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-400 to-indigo-500 px-6 py-3 text-xs font-black text-slate-950 shadow-lg shadow-sky-500/25 transition hover:scale-[1.01]"
                                    >
                                      <Mail size={14} /> Continue with Selected: Dispatch ({selectedCandidatesToInvite.length}) Secure Invitations
                                    </button>
                                  </div>
                                )}
                              </div>
                            ) : (
                              <div className="border border-dashed border-slate-800 rounded-xl p-8 text-center bg-slate-950">
                                <Briefcase className="mx-auto text-slate-600 mb-2" size={24} />
                                <strong className="block text-xs text-slate-400">No candidates evaluated yet for this role</strong>
                                <span className="block text-[10px] text-slate-500 mt-1">Go to Step 2: Add Candidates to upload resumes.</span>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="grid min-h-80 place-items-center text-center">
                        <div>
                          <Briefcase className="mx-auto text-slate-600" size={32} />
                          <h2 className="mt-4 text-lg font-bold text-white font-black">Configure Recruited Roles</h2>
                          <p className="mt-2 text-xs text-slate-500 leading-relaxed max-w-sm mx-auto">Click "New Job" or select an active job profile on the left to review criteria weights, version increments, and extract matching parameters.</p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* ── BATCH INGESTION TAB ── */}
              {dashboardTab === "batches" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6">
                    <h2 className="text-lg font-bold text-white">Ingestion Batches</h2>
                    <div className="space-y-2">
                      {selectedBatch && (
                        <div className="rounded-xl border border-sky-400/50 bg-sky-400/10 p-4 text-left">
                          <strong className="block text-xs font-bold text-white">Batch ID: {selectedBatch.batch_id.substring(0, 8)}...</strong>
                          <span className={`mt-2 inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                            selectedBatch.status === "Completed" ? "bg-emerald-500/20 text-emerald-300" :
                            selectedBatch.status === "Parsing" ? "bg-sky-500/20 text-sky-300 animate-pulse" :
                            "bg-rose-500/20 text-rose-300"
                          }`}>{selectedBatch.status}</span>
                          <span className="block text-[10px] text-slate-500 mt-2">Parsed: {selectedBatch.complete_count}/{selectedBatch.total_count} · Failed: {selectedBatch.failed_count}</span>
                        </div>
                      )}
                      {!selectedBatch && <p className="text-center py-6 text-xs text-slate-500">No active batch parsing.</p>}
                    </div>
                  </aside>

                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 space-y-6 text-left">
                    <h2 className="text-xl font-bold text-white">Bulk Ingestion Inbound Resumes</h2>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Upload multiple candidate resume PDFs concurrently. Resumes are parsed instantly using the docling OCR pipeline, saving extraction confidence scores. ATS match scoring is skipped during ingestion and performed separately against selected jobs.
                    </p>

                    <form onSubmit={handleBatchUpload} className="space-y-4">
                      <label className="group flex min-h-36 cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-700 bg-[#070b19] p-6 text-center transition hover:border-sky-400/60 hover:bg-sky-400/[0.03]">
                        <input type="file" multiple accept="application/pdf,.pdf" onChange={selectFiles} className="sr-only" />
                        <span className="grid h-10 w-10 place-items-center rounded-xl bg-sky-400/10 text-sky-300"><Upload size={18} /></span>
                        <strong className="mt-3 text-xs text-white">
                          {resumeFiles.length > 0 ? `${resumeFiles.length} resumes selected` : "Drag & drop PDF resumes here"}
                        </strong>
                        <span className="mt-1 text-[10px] text-slate-500">PDF formats only</span>
                      </label>

                      {resumeFiles.length > 0 && (
                        <div className="max-h-32 overflow-y-auto rounded-xl border border-slate-800 bg-[#080c19] p-3">
                          <ul className="space-y-1">
                            {resumeFiles.map((f, i) => (
                              <li key={i} className="text-[10px] text-slate-400 truncate">📄 {f.name}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      <button
                        type="submit"
                        disabled={resumeFiles.length === 0 || isRanking}
                        className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
                      >
                        {isRanking ? <LoaderCircle className="animate-spin" size={14} /> : <Upload size={14} />} Start Bulk Ingestion
                      </button>
                    </form>

                    {/* Batch Parse Errors details */}
                    {selectedBatch && selectedBatch.error_list && selectedBatch.error_list.length > 0 && (
                      <div className="border-t border-slate-800 pt-4 space-y-3">
                        <h3 className="text-xs font-bold text-rose-400 flex items-center gap-1"><CircleAlert size={12} /> Failed Ingestion files ({selectedBatch.error_list.length})</h3>
                        <div className="max-h-40 overflow-y-auto space-y-2 rounded-xl border border-rose-500/20 bg-rose-500/[0.02] p-3">
                          {selectedBatch.error_list.map((err, idx) => (
                            <div key={idx} className="text-xs">
                              <span className="block font-bold text-white truncate">{err.filename}</span>
                              <span className="block text-[11px] text-rose-300/80 mt-0.5">{err.error}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* ── CANDIDATE COMPARATIVE RANKINGS TAB ── */}
              {dashboardTab === "rankings" && (
                <div className="space-y-6 text-left">
                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 space-y-4">
                    <h2 className="text-xl font-bold text-white flex items-center gap-2"><Sliders size={18} className="text-sky-400" /> Comparative Rankings Engine</h2>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      Select a job profile and an ingested resume batch. The engine will trigger a transparent matching run. Ranks candidates on a strict composite formula (Skills 45%, Experience 20%, Projects 15%, etc.).
                    </p>

                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Target Job description</label>
                        <select
                          value={selectedRankJobId}
                          onChange={(e) => setSelectedRankJobId(e.target.value)}
                          className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400"
                        >
                          <option value="">-- Choose Job Description --</option>
                          {jobs.map(j => (
                            <option key={j.id} value={j.id}>{j.title} (v{j.version})</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">Ingestion Batch</label>
                        <select
                          value={selectedRankBatchId}
                          onChange={(e) => setSelectedRankBatchId(e.target.value)}
                          className="w-full rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-white outline-none focus:border-sky-400"
                        >
                          <option value="">-- Select Ingest Batch --</option>
                          <option value="all">Default Batch (All candidates)</option>
                          {selectedBatch && (
                            <option value={selectedBatch.batch_id}>Ingested Batch ({selectedBatch.batch_id.substring(0, 8)})</option>
                          )}
                        </select>
                      </div>
                    </div>

                    <button
                      onClick={handleExecuteRanking}
                      disabled={isRanking || !selectedRankJobId}
                      className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-5 py-3 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
                    >
                      {isRanking ? <LoaderCircle className="animate-spin" size={14} /> : <Target size={14} />} Execute Comparative Candidate Ranking
                    </button>
                  </div>

                  {rankingResults.length > 0 && (
                    <div className="space-y-4">
                      {/* Transparent Scoring Banner */}
                      <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-4 flex items-center gap-3">
                        <CheckCircle2 className="text-emerald-600 shrink-0" size={20} />
                        <div>
                          <strong className="block text-xs text-emerald-950 font-bold">Skills-First Scored Breakdown</strong>
                          <span className="text-[11px] text-emerald-700 leading-normal block">
                            Scored on direct mandatory skills, years of experience normalized to job specifications, and project relevance. Degrees are excluded.
                          </span>
                        </div>
                      </div>

                      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
                        <table className="w-full text-xs">
                          <thead>
                            <tr className="border-b border-slate-200 bg-slate-50">
                              <th className="px-4 py-3 text-center text-slate-700 font-bold w-12">
                                <input
                                  type="checkbox"
                                  checked={selectedCandidatesToInvite.length === rankingResults.length}
                                  onChange={(e) => {
                                    if (e.target.checked) {
                                      setSelectedCandidatesToInvite(rankingResults.map(r => r.application_id));
                                    } else {
                                      setSelectedCandidatesToInvite([]);
                                    }
                                  }}
                                  className="rounded border-slate-300 bg-white accent-[#034DA1] h-3.5 w-3.5"
                                />
                              </th>
                              <th className="px-4 py-3 text-center text-slate-700 font-bold w-12">Rank</th>
                              <th className="px-4 py-3 text-left text-slate-700 font-bold">Candidate</th>
                              <th className="px-4 py-3 text-center text-slate-700 font-bold w-20">Match Score</th>
                              <th className="px-4 py-3 text-center text-slate-700 font-bold w-32">AI Content</th>
                              <th className="px-4 py-3 text-left text-slate-700 font-bold">Missing Required Skills</th>
                              <th className="px-4 py-3 text-left text-slate-700 font-bold">Matching Evidence</th>
                            </tr>
                          </thead>
                          <tbody>
                            {rankingResults.map((r) => {
                              const isChecked = selectedCandidatesToInvite.includes(r.application_id);
                              return (
                                <tr key={r.application_id} className="border-b border-slate-100 hover:bg-slate-50/80 transition-colors">
                                  <td className="px-4 py-3 text-center">
                                    <input
                                      type="checkbox"
                                      checked={isChecked}
                                      onChange={(e) => {
                                        if (e.target.checked) {
                                          setSelectedCandidatesToInvite([...selectedCandidatesToInvite, r.application_id]);
                                        } else {
                                          setSelectedCandidatesToInvite(selectedCandidatesToInvite.filter(id => id !== r.application_id));
                                        }
                                      }}
                                      className="rounded border-slate-300 bg-white accent-[#034DA1] h-3.5 w-3.5"
                                    />
                                  </td>
                                  <td className="px-4 py-3 text-center font-bold text-slate-700">
                                    {r.rank === 1 ? "🥇" : r.rank === 2 ? "🥈" : r.rank === 3 ? "🥉" : r.rank}
                                  </td>
                                  <td className="px-4 py-3">
                                    <strong className="block text-slate-900 text-sm font-bold">{r.candidate_name}</strong>
                                    <span className="block text-[11px] text-slate-500 mt-0.5">{r.candidate_email}</span>
                                  </td>
                                  <td className="px-4 py-3 text-center font-black text-[#034DA1] text-sm">
                                    {Math.round(r.score)}%
                                  </td>
                                  <td className="px-4 py-3 text-center">
                                    {r.ai_content_level === "High" ? (
                                      <span
                                        className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-[10px] font-bold text-rose-700 shadow-sm"
                                        title={(r.ai_content_signals || []).join(" • ") || "High AI Generated Likelihood"}
                                      >
                                        🔴 High ({Math.round(r.ai_content_score || 85)}%)
                                      </span>
                                    ) : r.ai_content_level === "Med" || r.ai_content_level === "Medium" ? (
                                      <span
                                        className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-bold text-amber-700 shadow-sm"
                                        title={(r.ai_content_signals || []).join(" • ") || "AI-Assisted Drafting"}
                                      >
                                        🟡 Med ({Math.round(r.ai_content_score || 42)}%)
                                      </span>
                                    ) : (
                                      <span
                                        className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700 shadow-sm"
                                        title={(r.ai_content_signals || []).join(" • ") || "Natural Human Resume"}
                                      >
                                        🟢 Low ({Math.round(r.ai_content_score || 8)}%)
                                      </span>
                                    )}
                                  </td>
                                  <td className="px-4 py-3">
                                    <div className="flex flex-wrap gap-1">
                                      {r.skill_gaps.slice(0, 3).map(gap => (
                                        <span key={gap} className="rounded bg-rose-50 border border-rose-200 px-2 py-0.5 text-[10px] font-bold text-rose-700 uppercase">{gap}</span>
                                      ))}
                                      {r.skill_gaps.length === 0 && <span className="text-[11px] text-emerald-700 font-bold">✓ Fully Covered</span>}
                                    </div>
                                  </td>
                                  <td className="px-4 py-3 text-slate-600 leading-normal max-w-xs truncate text-[11px]">
                                    {r.evidence[0] || "No projects listed."}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>

                      {/* Continue Bulk Invitation button */}
                      {selectedCandidatesToInvite.length > 0 && (
                        <div className="flex justify-end pt-2">
                          <button
                            onClick={handleBulkInvite}
                            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-400 to-indigo-500 px-6 py-3 text-xs font-black text-slate-950 shadow-lg shadow-sky-500/25 transition hover:scale-[1.01]"
                          >
                            <Mail size={14} /> Continue with Selected: Dispatch ({selectedCandidatesToInvite.length}) Secure Invitations
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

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
                  onStageChange={handleStageChange}
                  onDecisionChange={(id, action) => {
                    handleStageChange(id, action === "Accept" ? "Accepted" : "Rejected");
                  }}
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
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6 text-left">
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

                    <div className="space-y-2">
                      {isLoadingReports && <p className="py-8 text-center text-xs text-slate-500">Loading reports...</p>}
                      {!isLoadingReports && reportCandidates.map((report) => (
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
                  </aside>

                  <div className="space-y-5 text-left">
                    {selectedReport ? (
                      <>
                        <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8 space-y-6">
                          <div className="border-b border-slate-800 pb-4 flex flex-wrap items-center justify-between gap-4">
                            <div>
                              <h2 className="text-2xl font-bold text-white">Scorecard Report</h2>
                              <p className="text-sm text-slate-400 mt-1">Interviews evaluated from RAG objectives</p>
                            </div>
                            <ScoreRing score={Math.round(selectedReport.overall_score)} />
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

              {/* ── ACTIVE MONITORING & RECORDINGS TAB ── */}
              {dashboardTab === "active" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6 text-left">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Monitoring & Archives</p>
                        <h1 className="mt-1 text-xl font-bold text-white">Candidate Sessions</h1>
                      </div>
                      <button
                        onClick={() => void fetchMonitoringSessions()}
                        className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white transition"
                        title="Refresh monitoring sessions"
                      >
                        <RefreshCw size={16} className={isLoadingMonitoring ? "animate-spin" : ""} />
                      </button>
                    </div>

                    <div className="space-y-2">
                      {isLoadingMonitoring && (
                        <p className="py-8 text-center text-xs text-slate-500">Loading active sessions...</p>
                      )}
                      {!isLoadingMonitoring && (monitoringSessions.length > 0 ? monitoringSessions : reportCandidates).map((item: any) => {
                        const isSelected = selectedActiveSession?.session_id === item.session_id;
                        const isCompleted = item.status === "Completed" || item.decision;
                        return (
                          <button
                            key={item.session_id}
                            onClick={() => {
                              setSelectedActiveSession(item);
                              void fetchSessionMonitoringDetails(item.session_id);
                              void fetchTelemetryEvents(item.session_id);
                            }}
                            className={`w-full rounded-xl border p-4 text-left transition ${
                              isSelected
                                ? "border-sky-400/50 bg-sky-400/10 shadow-lg shadow-sky-500/10"
                                : "border-slate-800 bg-[#080c19] hover:border-slate-700"
                            }`}
                          >
                            <div className="flex items-center justify-between mb-1">
                              <strong className="block text-sm text-white font-bold">{item.candidate_name || "Candidate"}</strong>
                              <span
                                className={`rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                                  isCompleted
                                    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                                    : "bg-rose-500/20 text-rose-300 border border-rose-500/30 animate-pulse"
                                }`}
                              >
                                {isCompleted ? "✅ Completed" : "🔴 Live Assessment"}
                              </span>
                            </div>
                            <span className="block truncate text-xs text-slate-500">{item.email}</span>
                            <span className="mt-1 block truncate text-[11px] font-mono text-slate-600">ID: {item.session_id}</span>
                            
                            <div className="mt-3 flex flex-wrap items-center gap-1.5">
                              {(item.has_recording || item.video_url) && (
                                <span className="inline-flex items-center gap-1 rounded bg-sky-500/15 border border-sky-500/30 px-2 py-0.5 text-[10px] font-bold text-sky-300">
                                  <Video size={10} /> Video Stored
                                </span>
                              )}
                              {item.violations_count > 0 ? (
                                <span className="inline-flex items-center gap-1 rounded bg-amber-500/15 border border-amber-500/30 px-2 py-0.5 text-[10px] font-bold text-amber-300">
                                  <Shield size={10} /> {item.violations_count} Warnings
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 text-[10px] font-bold text-emerald-400">
                                  <CheckCircle2 size={10} /> Clean Focus
                                </span>
                              )}
                              {item.overall_score && (
                                <span className="inline-flex items-center gap-1 rounded bg-indigo-500/15 border border-indigo-500/30 px-2 py-0.5 text-[10px] font-bold text-indigo-300">
                                  ⭐ {Math.round(item.overall_score)}%
                                </span>
                              )}
                            </div>
                          </button>
                        );
                      })}
                      {!isLoadingMonitoring && monitoringSessions.length === 0 && reportCandidates.length === 0 && (
                        <p className="rounded-xl border border-dashed border-slate-800 py-8 text-center text-xs text-slate-500">
                          No interview sessions found.
                        </p>
                      )}
                    </div>
                  </aside>

                  <div className="space-y-5 text-left">
                    {selectedActiveSession ? (
                      <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8 space-y-6">
                        {/* Header */}
                        <div className="border-b border-slate-800 pb-4 flex flex-wrap items-center justify-between gap-4">
                          <div>
                            <div className="flex items-center gap-2">
                              <h2 className="text-2xl font-bold text-white">{selectedActiveSession.candidate_name}</h2>
                              <span className="rounded-full bg-sky-400/10 border border-sky-400/20 px-2.5 py-0.5 text-[10px] font-bold text-sky-300">
                                {sessionDetails?.status || selectedActiveSession.status || "Active"}
                              </span>
                            </div>
                            <p className="text-xs text-slate-400 mt-1 font-mono">
                              Session: {selectedActiveSession.session_id} • {selectedActiveSession.email}
                            </p>
                          </div>
                          <AudioWaveformVisualizer isActive={true} color="#38bdf8" width={240} height={50} />
                        </div>

                        {/* 1. Interview Video & Audio Player Card */}
                        <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-5 space-y-3">
                          <div className="flex items-center justify-between">
                            <h3 className="text-xs font-bold uppercase tracking-wider text-sky-400 flex items-center gap-2">
                              <Video size={16} /> Interview Video & Audio Recording
                            </h3>
                            {sessionDetails?.video_url ? (
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 flex items-center gap-1">
                                <CheckCircle2 size={12} /> HD WebM Available
                              </span>
                            ) : (
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                                ⏳ Recording Processing
                              </span>
                            )}
                          </div>

                          {sessionDetails?.video_url ? (
                            <div className="space-y-2">
                              <video
                                controls
                                className="w-full rounded-xl bg-black max-h-80 object-contain border border-slate-800 shadow-xl"
                                src={`${API_BASE}${sessionDetails.video_url}`}
                              />
                              <div className="flex justify-between items-center text-[11px] text-slate-500 pt-1">
                                <span>URL: {sessionDetails.video_url}</span>
                                <a
                                  href={`${API_BASE}${sessionDetails.video_url}`}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-sky-400 hover:underline font-bold"
                                >
                                  Open in New Tab ↗
                                </a>
                              </div>
                            </div>
                          ) : (
                            <div className="rounded-xl border border-dashed border-slate-800 py-10 text-center text-xs text-slate-500 space-y-2">
                              <Video className="mx-auto text-slate-600" size={32} />
                              <p className="font-semibold text-slate-400">Live Assessment Session in Progress</p>
                              <p className="text-[11px] text-slate-500 max-w-sm mx-auto">
                                The full video stream and audio recording will appear here automatically as soon as the interview is completed.
                              </p>
                            </div>
                          )}
                        </div>

                        {/* 2. Turn-by-Turn Dialogue Transcript */}
                        <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-5 space-y-3">
                          <div className="flex items-center justify-between">
                            <h3 className="text-xs font-bold uppercase tracking-wider text-sky-400 flex items-center gap-2">
                              <MessageSquare size={16} /> Live Dialogue & Transcript ({sessionDetails?.transcript?.length || 0} Messages)
                            </h3>
                            <button
                              onClick={() => void fetchSessionMonitoringDetails(selectedActiveSession.session_id)}
                              className="text-[11px] text-sky-400 hover:text-sky-300 font-bold flex items-center gap-1"
                            >
                              <RefreshCw size={12} /> Refresh Turns
                            </button>
                          </div>

                          {sessionDetails?.transcript && sessionDetails.transcript.length > 0 ? (
                            <div className="max-h-72 overflow-y-auto space-y-3 pr-2">
                              {sessionDetails.transcript.map((m: any, idx: number) => {
                                const isInterviewer = m.sender === "interviewer" || m.sender === "assistant";
                                return (
                                  <div
                                    key={idx}
                                    className={`rounded-xl p-3.5 text-xs transition ${
                                      isInterviewer
                                        ? "bg-[#0b1b36] border border-sky-500/20 mr-4 text-sky-100"
                                        : "bg-slate-900 border border-slate-800 ml-4 text-slate-200"
                                    }`}
                                  >
                                    <div className="flex items-center justify-between mb-1.5">
                                      <span className={`font-bold uppercase text-[10px] tracking-wider ${isInterviewer ? "text-sky-300" : "text-emerald-400"}`}>
                                        {isInterviewer ? "🤖 AI Interviewer" : "👤 Candidate"}
                                      </span>
                                      <span className="text-[9px] text-slate-500 font-mono">
                                        {m.created_at ? m.created_at.substring(11, 19) : `Turn ${idx + 1}`}
                                      </span>
                                    </div>
                                    <p className="leading-relaxed whitespace-pre-wrap">{m.content}</p>
                                  </div>
                                );
                              })}
                            </div>
                          ) : (
                            <p className="rounded-xl border border-dashed border-slate-800 py-6 text-center text-xs text-slate-500">
                              No dialogue messages recorded for this session yet.
                            </p>
                          )}
                        </div>

                        {/* 3. Proctoring & Focus Telemetry */}
                        <div className="rounded-2xl border border-slate-800 bg-[#070b19] p-5 space-y-3">
                          <h3 className="text-xs font-bold uppercase tracking-wider text-sky-400 flex items-center gap-2">
                            <Shield size={16} /> Proctoring & Integrity Telemetry Guard
                          </h3>
                          <ProctoringGuard
                            sessionId={selectedActiveSession.session_id}
                            candidateId={selectedActiveSession.candidate_id}
                          />
                        </div>

                        {/* 4. Final Evaluation & Hiring Decision (if available) */}
                        {sessionDetails?.evaluation && (
                          <div className="rounded-2xl border border-sky-500/20 bg-gradient-to-br from-[#070c1e] to-[#0c1630] p-6 space-y-4 shadow-xl">
                            <div className="flex items-center justify-between">
                              <h3 className="text-xs font-bold uppercase tracking-wider text-sky-400 flex items-center gap-2">
                                <BrainCircuit size={16} /> Structured Evaluation & Recommendation
                              </h3>
                              <span
                                className={`rounded px-2.5 py-1 text-xs font-black uppercase ${
                                  sessionDetails.evaluation.decision === "Strong Hire"
                                    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                                    : sessionDetails.evaluation.decision === "Hire"
                                    ? "bg-emerald-400/10 text-emerald-400 border border-emerald-400/20"
                                    : sessionDetails.evaluation.decision === "Hold"
                                    ? "bg-amber-400/15 text-amber-300 border border-amber-400/30"
                                    : "bg-rose-400/15 text-rose-300 border border-rose-400/30"
                                }`}
                              >
                                {sessionDetails.evaluation.decision || "Pending"}
                              </span>
                            </div>

                            {sessionDetails.evaluation.summary && (
                              <p className="text-xs leading-relaxed text-slate-300 bg-slate-950/60 p-3.5 rounded-xl border border-slate-800">
                                {sessionDetails.evaluation.summary}
                              </p>
                            )}

                            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                              <div className="rounded-xl border border-slate-800 bg-[#080d1e] p-3 text-center">
                                <span className="block text-[10px] font-bold text-slate-500 uppercase">Overall Score</span>
                                <span className="text-base font-black text-sky-400">
                                  {Math.round(sessionDetails.evaluation.overall_score || 0)}%
                                </span>
                              </div>
                              <div className="rounded-xl border border-slate-800 bg-[#080d1e] p-3 text-center">
                                <span className="block text-[10px] font-bold text-slate-500 uppercase">Technical</span>
                                <span className="text-base font-black text-indigo-400">
                                  {Math.round(sessionDetails.evaluation.technical_score || 0)}%
                                </span>
                              </div>
                              <div className="rounded-xl border border-slate-800 bg-[#080d1e] p-3 text-center">
                                <span className="block text-[10px] font-bold text-slate-500 uppercase">Communication</span>
                                <span className="text-base font-black text-violet-400">
                                  {Math.round(sessionDetails.evaluation.communication_score || 0)}%
                                </span>
                              </div>
                              <div className="rounded-xl border border-slate-800 bg-[#080d1e] p-3 text-center">
                                <span className="block text-[10px] font-bold text-slate-500 uppercase">Integrity</span>
                                <span className="text-base font-black text-emerald-400">
                                  {Math.round(sessionDetails.evaluation.integrity_score || 100)}%
                                </span>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="grid min-h-80 place-items-center rounded-2xl border border-slate-800 bg-[#0b1022] text-center p-8">
                        <div>
                          <Shield className="mx-auto text-slate-600 mb-3" size={36} />
                          <h2 className="text-lg font-bold text-white">Select an Assessment Session</h2>
                          <p className="mt-2 text-xs text-slate-400 max-w-sm mx-auto">
                            Choose a candidate from the left list to review their video recording, turn-by-turn dialogue, proctoring warnings, and live evaluation.
                          </p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* ── PLAN CUSTOMIZATION TAB ── */}
              {dashboardTab === "plan" && (
                <div className="grid gap-7 lg:grid-cols-[0.8fr_1.2fr]">
                  <aside className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-6 text-left">
                    <div>
                      <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-400">Customization</p>
                      <h1 className="mt-1 text-xl font-bold text-white">Interviewer Plans</h1>
                    </div>

                    <div className="space-y-2">
                      {reportCandidates.map((report) => (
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
                        </button>
                      ))}
                    </div>
                  </aside>

                  <div className="space-y-5 text-left">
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

                        <div className="space-y-4">
                          {plan.steps.map((step: any, idx: number) => {
                            const detail = typeof step === "string" ? { objective: step, skills_probed: [] } : step;
                            const skillsStr = Array.isArray(detail.skills_probed) ? detail.skills_probed.join(", ") : detail.skills_probed || "";

                            return (
                              <div key={idx} className="rounded-xl border border-slate-800 bg-[#080c19] p-4 space-y-3 relative">
                                <button
                                  type="button"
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
                            type="button"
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

              {/* ── PERSONA SETTINGS TAB ── */}
              {dashboardTab === "settings" && (
                <div className="mx-auto max-w-4xl rounded-2xl border border-slate-800 bg-[#0b1022] p-6 sm:p-8 space-y-6 text-left">
                  <div className="flex justify-between items-start border-b border-slate-800 pb-4">
                    <div>
                      <h2 className="text-2xl font-bold text-white">AI Interviewer Persona</h2>
                      <p className="text-sm text-slate-400 mt-1">Configure interviewer guidelines, constraints, and questions behavior</p>
                    </div>
                    <button
                      onClick={() => void saveSystemPrompt()}
                      disabled={isSavingPrompt}
                      className="inline-flex items-center gap-2 rounded-xl bg-sky-400 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
                    >
                      {isSavingPrompt ? <LoaderCircle size={14} className="animate-spin" /> : "Save Prompt Config"}
                    </button>
                  </div>
                  <textarea
                    rows={12}
                    value={customSystemPrompt}
                    onChange={(e) => setCustomSystemPrompt(e.target.value)}
                    className="w-full rounded-xl border border-slate-800 bg-slate-950/80 p-4 text-xs font-mono text-slate-200 outline-none focus:border-sky-400"
                  />
                </div>
              )}

              {/* ── AI MODELS & LIVE TESTING PLAYGROUND ── */}
              {dashboardTab === "models" && (
                <div className="mx-auto max-w-6xl space-y-8 text-left">
                  {/* Top Header Card */}
                  <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
                    <div>
                      <div className="flex items-center gap-2.5">
                        <span className="grid h-8 w-8 place-items-center rounded-lg bg-sky-500/10 text-sky-400 border border-sky-500/20">
                          <Cpu size={18} />
                        </span>
                        <h2 className="text-xl font-bold text-white">AI Models & Live Testing Playground</h2>
                      </div>
                      <p className="text-xs text-slate-400 mt-1">
                        Select and configure <strong>Groq Cloud</strong>, <strong>Google Gemini</strong>, or <strong>Local Ollama</strong>, and benchmark response latencies live.
                      </p>
                    </div>

                    <div className="flex items-center gap-2.5 flex-wrap">
                      <div className="flex items-center gap-2 rounded-xl border border-indigo-500/30 bg-indigo-500/10 px-3 py-1.5 text-xs">
                        <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
                        <span className="text-indigo-200 font-semibold font-mono">
                          Active: {selectedProvider.toUpperCase()} ({selectedModelName})
                        </span>
                      </div>

                      <button
                        onClick={() => void fetchModelsList()}
                        disabled={isLoadingModels}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-[#080c19] px-3 py-1.5 text-xs font-bold text-slate-300 hover:bg-slate-800 transition disabled:opacity-50"
                      >
                        <RefreshCw size={13} className={isLoadingModels ? "animate-spin" : ""} />
                        Refresh Models
                      </button>
                    </div>
                  </div>

                  {/* Main Grid: Left Provider & Model Config, Right Live Playground */}
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                    
                    {/* LEFT COLUMN: Provider & Model Selector */}
                    <div className="lg:col-span-5 space-y-6">
                      
                      {/* Active Engine Card */}
                      <div className="rounded-2xl border border-sky-500/30 bg-sky-500/5 p-5 space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-[11px] font-bold uppercase tracking-wider text-sky-400 flex items-center gap-1.5">
                            <Sparkles size={13} /> Active Inference Engine
                          </span>
                          <span className="rounded-full bg-sky-500/20 px-2.5 py-0.5 text-[10px] font-bold text-sky-300 border border-sky-500/30">
                            LIVE IN INTERVIEWS
                          </span>
                        </div>
                        <div className="text-xl font-black text-white font-mono flex items-center gap-2">
                          {selectedProvider === "groq" ? "⚡ Groq:" : selectedProvider === "gemini" ? "✨ Gemini:" : "💻 Ollama:"} {selectedModelName}
                        </div>
                        <p className="text-xs text-slate-400">
                          Used across the AI conversational interviewer, turn-by-turn evaluation, and final hiring scorecard synthesis.
                        </p>
                      </div>

                      {/* Provider Selection Tabs */}
                      <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-5 space-y-4">
                        <div className="flex items-center justify-between">
                          <h3 className="text-sm font-bold text-white flex items-center gap-1.5">
                            <Server size={15} className="text-sky-400" /> Choose AI Provider
                          </h3>
                        </div>

                        {/* Provider Tab Pills */}
                        <div className="grid grid-cols-3 gap-2 p-1 rounded-xl bg-[#080c19] border border-slate-800">
                          <button
                            onClick={() => {
                              setSelectedProvider("groq");
                              setSelectedModelName("llama-3.3-70b-versatile");
                              setPingResult(null);
                            }}
                            className={`py-2 px-2 text-xs font-bold rounded-lg transition flex flex-col items-center gap-1 ${
                              selectedProvider === "groq"
                                ? "bg-amber-500/20 text-amber-300 border border-amber-500/40 shadow-sm"
                                : "text-slate-400 hover:text-slate-200"
                            }`}
                          >
                            <span className="text-sm">⚡</span>
                            <span>Groq Cloud</span>
                          </button>

                          <button
                            onClick={() => {
                              setSelectedProvider("gemini");
                              setSelectedModelName("gemini-2.5-flash");
                              setPingResult(null);
                            }}
                            className={`py-2 px-2 text-xs font-bold rounded-lg transition flex flex-col items-center gap-1 ${
                              selectedProvider === "gemini"
                                ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 shadow-sm"
                                : "text-slate-400 hover:text-slate-200"
                            }`}
                          >
                            <span className="text-sm">✨</span>
                            <span>Google Gemini</span>
                          </button>

                          <button
                            onClick={() => {
                              setSelectedProvider("local");
                              setSelectedModelName(modelsData?.installed_models?.[0]?.name || "llama3.2:1b");
                              setPingResult(null);
                            }}
                            className={`py-2 px-2 text-xs font-bold rounded-lg transition flex flex-col items-center gap-1 ${
                              selectedProvider === "local"
                                ? "bg-sky-500/20 text-sky-300 border border-sky-500/40 shadow-sm"
                                : "text-slate-400 hover:text-slate-200"
                            }`}
                          >
                            <span className="text-sm">💻</span>
                            <span>Local Ollama</span>
                          </button>
                        </div>

                        {/* 1. GROQ PROVIDER DETAILS */}
                        {selectedProvider === "groq" && (
                          <div className="space-y-4 pt-2">
                            <div className="space-y-1.5">
                              <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                Select Groq Model
                              </label>
                              <div className="space-y-2">
                                {[
                                  { name: "llama-3.3-70b-versatile", badge: "⚡ Ultra Fast (70B)", desc: "Meta LLaMA 3.3 70B on Groq LPUs" },
                                  { name: "llama-3.1-8b-instant", badge: "🚀 Sub-Second (8B)", desc: "Lightning fast ~800 tokens/sec" },
                                  { name: "mixtral-8x7b-32768", badge: "🧠 MoE (32k Context)", desc: "Mistral Mixtral 8x7B MoE" },
                                  { name: "gemma2-9b-it", badge: "🌟 Gemma 2 9B", desc: "Google Gemma 2 on Groq" },
                                  { name: "deepseek-r1-distill-llama-70b", badge: "🔍 DeepSeek R1 70B", desc: "Reasoning & Chain-of-Thought" }
                                ].map((gm) => (
                                  <div
                                    key={gm.name}
                                    onClick={() => setSelectedModelName(gm.name)}
                                    className={`cursor-pointer rounded-xl border p-3 transition flex items-center justify-between ${
                                      selectedModelName === gm.name
                                        ? "border-amber-500 bg-amber-500/10 shadow-sm"
                                        : "border-slate-800/80 bg-[#080c19] hover:border-slate-700"
                                    }`}
                                  >
                                    <div>
                                      <div className="flex items-center gap-2">
                                        <span className="font-bold text-xs text-white font-mono">{gm.name}</span>
                                        <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[9px] font-bold text-amber-300">
                                          {gm.badge}
                                        </span>
                                      </div>
                                      <p className="text-[10px] text-slate-400">{gm.desc}</p>
                                    </div>
                                    <input
                                      type="radio"
                                      name="groqModelRadio"
                                      checked={selectedModelName === gm.name}
                                      onChange={() => setSelectedModelName(gm.name)}
                                      className="h-4 w-4 accent-amber-400 cursor-pointer"
                                    />
                                  </div>
                                ))}
                              </div>
                            </div>

                            {/* Groq API Key */}
                            <div className="space-y-1.5 pt-2 border-t border-slate-800/80">
                              <div className="flex justify-between items-center">
                                <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Groq API Key
                                </label>
                                <button
                                  type="button"
                                  onClick={() => setShowApiKeys(!showApiKeys)}
                                  className="text-[10px] text-slate-400 hover:text-white"
                                >
                                  {showApiKeys ? "Hide" : "Show"}
                                </button>
                              </div>
                              <input
                                type={showApiKeys ? "text" : "password"}
                                value={groqApiKeyInput}
                                onChange={(e) => setGroqApiKeyInput(e.target.value)}
                                placeholder="gsk_..."
                                className="w-full rounded-xl border border-slate-800 bg-[#080c19] px-3.5 py-2 text-xs font-mono text-white outline-none focus:border-amber-400"
                              />
                            </div>
                          </div>
                        )}

                        {/* 2. GEMINI PROVIDER DETAILS */}
                        {selectedProvider === "gemini" && (
                          <div className="space-y-4 pt-2">
                            <div className="space-y-1.5">
                              <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                Select Google Gemini Model
                              </label>
                              <div className="space-y-2">
                                {[
                                  { name: "gemini-2.5-flash", badge: "✨ Gemini 2.5 Flash", desc: "Next-gen ultra-fast multimodal model" },
                                  { name: "gemini-1.5-flash", badge: "⚡ Gemini 1.5 Flash", desc: "High-speed reasoning & voice support" },
                                  { name: "gemini-1.5-pro", badge: "🧠 Gemini 1.5 Pro", desc: "Complex architecture & deep reasoning" },
                                  { name: "gemini-2.0-flash-exp", badge: "🔬 2.0 Flash Exp", desc: "Experimental multimodal preview" }
                                ].map((gm) => (
                                  <div
                                    key={gm.name}
                                    onClick={() => setSelectedModelName(gm.name)}
                                    className={`cursor-pointer rounded-xl border p-3 transition flex items-center justify-between ${
                                      selectedModelName === gm.name
                                        ? "border-indigo-500 bg-indigo-500/10 shadow-sm"
                                        : "border-slate-800/80 bg-[#080c19] hover:border-slate-700"
                                    }`}
                                  >
                                    <div>
                                      <div className="flex items-center gap-2">
                                        <span className="font-bold text-xs text-white font-mono">{gm.name}</span>
                                        <span className="rounded bg-indigo-500/20 px-1.5 py-0.5 text-[9px] font-bold text-indigo-300">
                                          {gm.badge}
                                        </span>
                                      </div>
                                      <p className="text-[10px] text-slate-400">{gm.desc}</p>
                                    </div>
                                    <input
                                      type="radio"
                                      name="geminiModelRadio"
                                      checked={selectedModelName === gm.name}
                                      onChange={() => setSelectedModelName(gm.name)}
                                      className="h-4 w-4 accent-indigo-400 cursor-pointer"
                                    />
                                  </div>
                                ))}
                              </div>
                            </div>

                            {/* Gemini API Key */}
                            <div className="space-y-1.5 pt-2 border-t border-slate-800/80">
                              <div className="flex justify-between items-center">
                                <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Gemini API Key
                                </label>
                                <button
                                  type="button"
                                  onClick={() => setShowApiKeys(!showApiKeys)}
                                  className="text-[10px] text-slate-400 hover:text-white"
                                >
                                  {showApiKeys ? "Hide" : "Show"}
                                </button>
                              </div>
                              <input
                                type={showApiKeys ? "text" : "password"}
                                value={geminiApiKeyInput}
                                onChange={(e) => setGeminiApiKeyInput(e.target.value)}
                                placeholder="AIzaSy..."
                                className="w-full rounded-xl border border-slate-800 bg-[#080c19] px-3.5 py-2 text-xs font-mono text-white outline-none focus:border-indigo-400"
                              />
                            </div>
                          </div>
                        )}

                        {/* 3. LOCAL OLLAMA PROVIDER DETAILS */}
                        {selectedProvider === "local" && (
                          <div className="space-y-4 pt-2">
                            <div className="space-y-1.5">
                              <div className="flex items-center justify-between">
                                <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Detected Local Models
                                </label>
                                <span className="text-[11px] text-slate-400 font-mono">
                                  {modelsData?.installed_models?.length || 0} installed
                                </span>
                              </div>

                              {isLoadingModels ? (
                                <div className="py-6 text-center text-slate-400 space-y-2">
                                  <LoaderCircle className="animate-spin text-sky-400 mx-auto" size={24} />
                                  <p className="text-xs">Querying local Ollama server tags...</p>
                                </div>
                              ) : modelsData?.installed_models && modelsData.installed_models.length > 0 ? (
                                <div className="space-y-2 max-h-[220px] overflow-y-auto pr-1">
                                  {modelsData.installed_models.map((m) => {
                                    const isCurrent = (selectedModelName === m.name);
                                    return (
                                      <div
                                        key={m.name}
                                        onClick={() => {
                                          setSelectedModelName(m.name);
                                          setCustomModelInput("");
                                        }}
                                        className={`cursor-pointer rounded-xl border p-3 transition flex items-center justify-between ${
                                          isCurrent
                                            ? "border-sky-500 bg-sky-500/10 shadow-sm"
                                            : "border-slate-800/80 bg-[#080c19] hover:border-slate-700"
                                        }`}
                                      >
                                        <div className="space-y-0.5">
                                          <div className="flex items-center gap-2">
                                            <span className="font-bold text-xs text-white font-mono">{m.name}</span>
                                            {m.name.includes("1b") && (
                                              <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[9px] font-bold text-amber-400">
                                                ⚡ FAST
                                              </span>
                                            )}
                                          </div>
                                          <p className="text-[10px] text-slate-400">
                                            Size: <strong className="text-slate-300">{m.size_gb} GB</strong>
                                          </p>
                                        </div>

                                        <input
                                          type="radio"
                                          name="localModelRadio"
                                          checked={isCurrent}
                                          onChange={() => {
                                            setSelectedModelName(m.name);
                                            setCustomModelInput("");
                                          }}
                                          className="h-4 w-4 accent-sky-400 cursor-pointer"
                                        />
                                      </div>
                                    );
                                  })}
                                </div>
                              ) : (
                                <div className="rounded-xl border border-slate-800 bg-[#080c19] p-3 text-center text-xs text-slate-400 space-y-1">
                                  <p>No installed models found at {modelServerUrlInput}.</p>
                                  <p className="text-[10px] text-slate-500">Run <code>ollama pull llama3.2:1b</code> in terminal.</p>
                                </div>
                              )}

                              {/* Custom Model Name Write-In */}
                              <div className="pt-2 space-y-1">
                                <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Or Custom Model Tag
                                </label>
                                <input
                                  type="text"
                                  placeholder="e.g. mistral:latest, deepseek-r1:1.5b"
                                  value={customModelInput}
                                  onChange={(e) => {
                                    setCustomModelInput(e.target.value);
                                    if (e.target.value) setSelectedModelName(e.target.value);
                                  }}
                                  className="w-full rounded-xl border border-slate-800 bg-[#080c19] px-3.5 py-2 text-xs font-mono text-white outline-none focus:border-sky-400"
                                />
                              </div>

                              {/* Ollama Server URL */}
                              <div className="pt-2 space-y-1">
                                <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Ollama Server URL
                                </label>
                                <input
                                  type="text"
                                  value={modelServerUrlInput}
                                  onChange={(e) => setModelServerUrlInput(e.target.value)}
                                  className="w-full rounded-xl border border-slate-800 bg-[#080c19] px-3.5 py-2 text-xs font-mono text-white outline-none focus:border-sky-400"
                                />
                              </div>
                            </div>
                          </div>
                        )}

                        {/* Ping Server Button & Status */}
                        <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between">
                          <button
                            type="button"
                            onClick={() => void pingModelServer(selectedProvider)}
                            disabled={isPingingServer}
                            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-[#080c19] px-3 py-1.5 text-xs font-bold text-sky-400 hover:bg-slate-800 transition disabled:opacity-50"
                          >
                            <Activity size={13} className={isPingingServer ? "animate-spin" : ""} />
                            {isPingingServer ? "Pinging..." : `Ping ${selectedProvider.toUpperCase()} Connection`}
                          </button>

                          {pingResult && (
                            <div className={`text-xs font-bold flex items-center gap-1.5 ${
                              pingResult.status === "online" ? "text-emerald-400" : "text-rose-400"
                            }`}>
                              <span className={`h-1.5 w-1.5 rounded-full ${pingResult.status === "online" ? "bg-emerald-400" : "bg-rose-400"}`} />
                              {pingResult.status === "online"
                                ? `Online (${pingResult.ping_ms} ms)`
                                : (pingResult.error || "Offline")}
                            </div>
                          )}
                        </div>

                        {/* Save & Set Active Model Button */}
                        <button
                          onClick={() => void saveModelSelection(selectedProvider, selectedModelName)}
                          disabled={isSavingModelConfig}
                          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-4 py-3 text-xs font-black text-slate-950 transition hover:bg-sky-300 disabled:opacity-50 shadow-md shadow-sky-500/10"
                        >
                          {isSavingModelConfig ? (
                            <LoaderCircle size={15} className="animate-spin" />
                          ) : (
                            <Check size={15} />
                          )}
                          Save & Set Active Model ({selectedProvider.toUpperCase()}: {selectedModelName})
                        </button>
                      </div>
                    </div>

                    {/* RIGHT COLUMN: Live Testing Playground & Benchmarker */}
                    <div className="lg:col-span-7 space-y-6">
                      
                      <div className="rounded-2xl border border-slate-800 bg-[#0b1022] p-6 space-y-5">
                        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-slate-800 pb-4">
                          <div>
                            <h3 className="text-base font-bold text-white flex items-center gap-2">
                              <Terminal size={17} className="text-sky-400" /> Live Model Testing & Benchmarker
                            </h3>
                            <p className="text-xs text-slate-400 mt-0.5">
                              Execute real-time prompts against Groq, Gemini, or Ollama to benchmark inference latency and throughput.
                            </p>
                          </div>
                          
                          <div className="flex items-center gap-1 bg-[#080c19] border border-slate-800 rounded-xl p-1 text-[11px] font-mono text-slate-300">
                            <span>Test Target:</span>
                            <strong className="text-sky-400 uppercase">{testProvider}: {testModelName || selectedModelName}</strong>
                          </div>
                        </div>

                        {/* Provider Selector for Playground */}
                        <div className="space-y-1.5">
                          <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                            Select Test Provider & Model
                          </label>
                          <div className="grid grid-cols-3 gap-2">
                            <button
                              onClick={() => {
                                setTestProvider("groq");
                                setTestModelName("llama-3.3-70b-versatile");
                              }}
                              className={`py-1.5 px-2 text-xs font-bold rounded-lg border transition ${
                                testProvider === "groq"
                                  ? "border-amber-500 bg-amber-500/20 text-amber-300"
                                  : "border-slate-800 bg-[#080c19] text-slate-400 hover:text-white"
                              }`}
                            >
                              ⚡ Groq
                            </button>

                            <button
                              onClick={() => {
                                setTestProvider("gemini");
                                setTestModelName("gemini-2.5-flash");
                              }}
                              className={`py-1.5 px-2 text-xs font-bold rounded-lg border transition ${
                                testProvider === "gemini"
                                  ? "border-indigo-500 bg-indigo-500/20 text-indigo-300"
                                  : "border-slate-800 bg-[#080c19] text-slate-400 hover:text-white"
                              }`}
                            >
                              ✨ Gemini
                            </button>

                            <button
                              onClick={() => {
                                setTestProvider("local");
                                setTestModelName(modelsData?.installed_models?.[0]?.name || "llama3.2:1b");
                              }}
                              className={`py-1.5 px-2 text-xs font-bold rounded-lg border transition ${
                                testProvider === "local"
                                  ? "border-sky-500 bg-sky-500/20 text-sky-300"
                                  : "border-slate-800 bg-[#080c19] text-slate-400 hover:text-white"
                              }`}
                            >
                              💻 Local Ollama
                            </button>
                          </div>
                        </div>

                        {/* Preset Test Scenarios */}
                        <div className="space-y-2">
                          <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                            Quick Scenario Presets
                          </label>
                          <div className="flex flex-wrap gap-2">
                            <button
                              onClick={() => {
                                setTestPrompt("Candidate said: 'I developed a real-time analytics engine using Apache Kafka and Redis.' Ask 1 sharp follow-up question on concurrency and buffer overflows.");
                                setTestSystemPrompt("You are a principal software engineer conducting a technical interview. Keep questions to 1-2 sentences.");
                                setTestMaxTokens(40);
                              }}
                              className="rounded-lg border border-slate-800 bg-[#080c19] px-2.5 py-1.5 text-[11px] font-semibold text-slate-300 hover:border-sky-500 hover:text-white transition"
                            >
                              🎙️ Technical Follow-Up
                            </button>

                            <button
                              onClick={() => {
                                setTestPrompt("Generate an initial warm greeting and ask the candidate to explain the architectural highlight of their primary project.");
                                setTestSystemPrompt("You are a friendly, rigorous AI technical interviewer.");
                                setTestMaxTokens(45);
                              }}
                              className="rounded-lg border border-slate-800 bg-[#080c19] px-2.5 py-1.5 text-[11px] font-semibold text-slate-300 hover:border-sky-500 hover:text-white transition"
                            >
                              👋 Interview Opening
                            </button>

                            <button
                              onClick={() => {
                                setTestPrompt("Evaluate this response: 'PostgreSQL indexes use B-Trees for fast log(N) lookups, while GIN indexes are better for JSONB array containment.' Return a score from 1-100 and 1 brief sentence of feedback.");
                                setTestSystemPrompt("You are an automated code evaluation scorer. Output structured json with score and rationale.");
                                setTestMaxTokens(60);
                              }}
                              className="rounded-lg border border-slate-800 bg-[#080c19] px-2.5 py-1.5 text-[11px] font-semibold text-slate-300 hover:border-sky-500 hover:text-white transition"
                            >
                              📊 Score Evaluation
                            </button>

                            <button
                              onClick={() => {
                                setTestPrompt("Explain the CAP Theorem and how DynamoDB configures consistency in 1 short sentence.");
                                setTestSystemPrompt("Answer immediately and concisely.");
                                setTestMaxTokens(35);
                              }}
                              className="rounded-lg border border-slate-800 bg-[#080c19] px-2.5 py-1.5 text-[11px] font-semibold text-slate-300 hover:border-sky-500 hover:text-white transition"
                            >
                              ⚡ Latency Benchmark
                            </button>
                          </div>
                        </div>

                        {/* Prompt Inputs */}
                        <div className="space-y-3">
                          <div className="space-y-1">
                            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                              System Prompt
                            </label>
                            <input
                              type="text"
                              value={testSystemPrompt}
                              onChange={(e) => setTestSystemPrompt(e.target.value)}
                              className="w-full rounded-xl border border-slate-800 bg-[#080c19] px-3.5 py-2 text-xs font-mono text-slate-300 outline-none focus:border-sky-400"
                            />
                          </div>

                          <div className="space-y-1">
                            <label className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                              Test Prompt / Candidate Transcript
                            </label>
                            <textarea
                              rows={3}
                              value={testPrompt}
                              onChange={(e) => setTestPrompt(e.target.value)}
                              className="w-full rounded-xl border border-slate-800 bg-[#080c19] p-3 text-xs font-mono text-white outline-none focus:border-sky-400 leading-relaxed"
                              placeholder="Enter prompt to execute on the model..."
                            />
                          </div>
                        </div>

                        {/* Hyperparameters Slider */}
                        <div className="grid grid-cols-2 gap-4 pt-2">
                          <div className="space-y-1">
                            <div className="flex justify-between text-[11px] text-slate-400 font-bold">
                              <span>Temperature:</span>
                              <span className="text-sky-400">{testTemperature}</span>
                            </div>
                            <input
                              type="range"
                              min={0.0}
                              max={1.0}
                              step={0.1}
                              value={testTemperature}
                              onChange={(e) => setTestTemperature(parseFloat(e.target.value))}
                              className="w-full accent-sky-400 cursor-pointer"
                            />
                          </div>

                          <div className="space-y-1">
                            <div className="flex justify-between text-[11px] text-slate-400 font-bold">
                              <span>Max Tokens (num_predict):</span>
                              <span className="text-sky-400">{testMaxTokens}</span>
                            </div>
                            <input
                              type="range"
                              min={15}
                              max={120}
                              step={5}
                              value={testMaxTokens}
                              onChange={(e) => setTestMaxTokens(parseInt(e.target.value))}
                              className="w-full accent-sky-400 cursor-pointer"
                            />
                          </div>
                        </div>

                        {/* Execute Test Button */}
                        <button
                          onClick={() => void runLiveModelTest()}
                          disabled={isTestingModel}
                          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-400 px-4 py-3 text-xs font-black text-slate-950 transition hover:bg-sky-300 disabled:opacity-50 shadow-md shadow-sky-500/10"
                        >
                          {isTestingModel ? (
                            <>
                              <LoaderCircle size={15} className="animate-spin" />
                              Benchmarking {testProvider.toUpperCase()} Inference Latency...
                            </>
                          ) : (
                            <>
                              <Play size={15} />
                              ▶ Run Live Test on {testProvider.toUpperCase()} ({testModelName || selectedModelName})
                            </>
                          )}
                        </button>

                        {/* Live Output & Metrics Inspection */}
                        {testResult && (
                          <div className="rounded-2xl border border-slate-800 bg-[#080c19] p-5 space-y-4 animate-in fade-in duration-300">
                            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
                              <div className="flex items-center gap-2 flex-wrap">
                                {/* Provider Badge */}
                                <div className="px-2.5 py-1 rounded-lg text-xs font-bold font-mono uppercase bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                                  {testResult.provider || testProvider}
                                </div>

                                {/* Latency Pill */}
                                <div className={`px-2.5 py-1 rounded-lg text-xs font-bold font-mono flex items-center gap-1.5 border ${
                                  testResult.latency_ms < 1500
                                    ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                                    : testResult.latency_ms < 3500
                                    ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                                    : "bg-rose-500/10 text-rose-400 border-rose-500/20"
                                }`}>
                                  <Clock size={13} />
                                  Latency: {testResult.latency_ms} ms ({testResult.latency_seconds}s)
                                </div>

                                {/* Speed Rating */}
                                {testResult.speed_rating && (
                                  <div className="px-2.5 py-1 rounded-lg text-xs font-bold bg-sky-500/10 text-sky-400 border border-sky-500/20">
                                    {testResult.speed_rating}
                                  </div>
                                )}

                                {/* Throughput */}
                                {testResult.tokens_per_sec ? (
                                  <div className="px-2.5 py-1 rounded-lg text-xs font-bold font-mono bg-indigo-500/10 text-indigo-300 border border-indigo-500/20">
                                    ⚡ {testResult.tokens_per_sec} tokens/s
                                  </div>
                                ) : null}
                              </div>

                              <button
                                onClick={() => {
                                  if (testResult.generated_text) {
                                    navigator.clipboard.writeText(testResult.generated_text);
                                    setCopiedOutput(true);
                                    setTimeout(() => setCopiedOutput(false), 2000);
                                  }
                                }}
                                className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-400 hover:text-white transition"
                              >
                                {copiedOutput ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                                {copiedOutput ? "Copied!" : "Copy"}
                              </button>
                            </div>

                            {/* Generated Output Box */}
                            {testResult.status === "success" ? (
                              <div className="space-y-2">
                                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                                  Generated Model Output ({testResult.model}):
                                </div>
                                <div className="rounded-xl border border-slate-800/80 bg-slate-950 p-4 text-xs font-mono text-slate-100 leading-relaxed whitespace-pre-wrap">
                                  {testResult.generated_text || "(Empty response returned)"}
                                </div>
                                <p className="text-[11px] text-emerald-400 font-semibold flex items-center gap-1">
                                  <CheckCircle2 size={13} /> Model successfully executed and ready for conversational interview loops.
                                </p>
                              </div>
                            ) : (
                              <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-4 text-xs text-rose-300 space-y-1">
                                <p className="font-bold">❌ Model Execution Warning</p>
                                <p className="font-mono text-[11px]">{testResult.error_detail}</p>
                              </div>
                            )}
                          </div>
                        )}
                      </div>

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
