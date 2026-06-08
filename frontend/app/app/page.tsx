"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { createPortal } from "react-dom";
import { useRouter } from "next/navigation";
import { createClient } from "@/app/lib/supabase-browser";

// ── 前端日志上报 ───────────────────────────────────────────────────────────────
async function logEvent(event: string, params: {
  level?: string; email?: string; task_id?: string; message?: string; meta?: Record<string, unknown>;
} = {}) {
  try {
    await fetch("/api/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event, source: "frontend", ...params }),
    });
  } catch { /* 静默 */ }
}

type OfficialAccount = {
  user_id: string;
  nickname: string;
  verified?: boolean;
  score?: number;
  source?: string;
  selected?: boolean;
};

// ── 海浪背景 ──────────────────────────────────────────────────────────────────
function FlowBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d")!;
    let raf: number;

    function resize() {
      canvas!.width = window.innerWidth;
      canvas!.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize);

    // 海浪层配置：振幅、波长、速度（弧度/秒）、垂直偏移比例、颜色
    const waves = [
      { A: 0.045, freq: 1.2,  speed: 0.18, yRatio: 0.62, color: "rgba(186,220,246,0.55)" },
      { A: 0.035, freq: 1.8,  speed: 0.24, yRatio: 0.68, color: "rgba(163,207,241,0.45)" },
      { A: 0.055, freq: 0.9,  speed: 0.14, yRatio: 0.74, color: "rgba(143,195,236,0.50)" },
      { A: 0.028, freq: 2.2,  speed: 0.30, yRatio: 0.80, color: "rgba(120,180,228,0.60)" },
      { A: 0.040, freq: 1.5,  speed: 0.20, yRatio: 0.88, color: "rgba(96,163,220,0.70)" },
    ];

    function draw() {
      const t = performance.now() / 1000; // 秒，与帧率无关
      const W = canvas!.width, H = canvas!.height;
      ctx.clearRect(0, 0, W, H);

      // 天空渐变背景
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0,   "#f0f7ff");
      sky.addColorStop(0.5, "#deeefa");
      sky.addColorStop(1,   "#c8e4f5");
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, W, H);

      // 画每层海浪（从后往前，颜色逐渐加深）
      for (const wave of waves) {
        const baseY = wave.yRatio * H;
        const amp   = wave.A * H;

        ctx.beginPath();
        ctx.moveTo(0, H);

        for (let x = 0; x <= W; x += 3) {
          const y = baseY
            + Math.sin(x * wave.freq * (Math.PI * 2) / W + t * wave.speed) * amp
            + Math.sin(x * wave.freq * 0.6 * (Math.PI * 2) / W - t * wave.speed * 0.7) * amp * 0.4;
          ctx.lineTo(x, y);
        }

        ctx.lineTo(W, H);
        ctx.closePath();
        ctx.fillStyle = wave.color;
        ctx.fill();
      }

      raf = requestAnimationFrame(draw);
    }
    draw();

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, []);

  return (
    <canvas ref={canvasRef} className="fixed inset-0 w-full h-full pointer-events-none" style={{ zIndex: 0 }} />
  );
}

// ── OTP 登录 ──────────────────────────────────────────────────────────────────
interface LicenseInfo { quota: number; used: number; }

function OTPForm({ onLoggedIn }: { onLoggedIn: (email: string, info: LicenseInfo) => void }) {
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [step, setStep] = useState<"email" | "otp">("email");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [countdown, setCountdown] = useState(0);

  useEffect(() => {
    if (countdown <= 0) return;
    const t = setTimeout(() => setCountdown(countdown - 1), 1000);
    return () => clearTimeout(t);
  }, [countdown]);

  async function sendOTP() {
    if (!email) { setError("请输入邮箱"); return; }
    setLoading(true); setError("");
    try {
      const res = await fetch("/api/auth/send-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      setStep("otp");
      setCountdown(60);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "发送失败");
    } finally {
      setLoading(false);
    }
  }

  async function verifyOTP() {
    if (!otp || otp.length < 6) { setError("请输入验证码"); return; }
    setLoading(true); setError("");
    try {
      const supabase = createClient();
      let verifyError = null;
      for (const type of ["email", "signup"] as const) {
        const { error: err } = await supabase.auth.verifyOtp({ email, token: otp, type });
        if (!err) { verifyError = null; break; }
        verifyError = err;
      }
      if (verifyError) throw verifyError;
      const res = await fetch("/api/auth/check-license");
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      onLoggedIn(email, data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "验证失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="w-full">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-[#111] mb-3 tracking-tight">欢迎使用 Redvis</h1>
        <p className="text-[#666]">
          {step === "email" ? "输入邮箱，获取一次性验证码登录" : `验证码已发至 ${email}`}
        </p>
      </div>

      {step === "email" ? (
        <div className="space-y-4">
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); sendOTP(); } }}
            placeholder="your@email.com"
            autoFocus
            className="w-full bg-white/60 border border-white/80 rounded-2xl px-5 py-4 text-base text-[#111] placeholder-[#aaa] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
          />
          {error && <p className="text-sm text-red-500">{error}</p>}
          <button
            onClick={sendOTP}
            disabled={loading || !email}
            className="w-full bg-[#111] text-white rounded-2xl px-6 py-4 text-base font-semibold hover:bg-[#333] disabled:opacity-40 transition-all"
          >
            {loading ? "发送中..." : "获取验证码 →"}
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          <input
            type="text"
            value={otp}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 8))}
            placeholder="输入验证码"
            autoFocus
            className="w-full bg-white/60 border border-white/80 rounded-2xl px-5 py-4 text-2xl text-[#111] placeholder-[#aaa] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm tracking-[0.3em] text-center font-mono"
          />
          {error && <p className="text-sm text-red-500">{error}</p>}
          <button
            onClick={verifyOTP}
            disabled={loading || otp.length < 6}
            className="w-full bg-[#111] text-white rounded-2xl px-6 py-4 text-base font-semibold hover:bg-[#333] disabled:opacity-40 transition-all"
          >
            {loading ? "验证中..." : "登录 →"}
          </button>
          <div className="text-center">
            {countdown > 0 ? (
              <span className="text-sm text-[#aaa]">{countdown}s 后可重新发送</span>
            ) : (
              <button onClick={() => { setStep("email"); setOtp(""); setError(""); }}
                className="text-sm text-[#888] hover:text-[#111] transition-colors">
                重新发送
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ── 深度选项 ──────────────────────────────────────────────────────────────────
const DEPTH_OPTIONS = [
  { value: "test",     label: "测试", sample: 2,   officialSample: 2,   commentLimit: 20,   timeHint: "约 2 分钟",  badge: "DEV", scene: "功能验证" },
  { value: "quick",    label: "快速", sample: 7,   officialSample: 3,   commentLimit: 200,  timeHint: "约 10 分钟",            scene: "快速摸底" },
  { value: "standard", label: "标准", sample: 35,  officialSample: 15,  commentLimit: 500,  timeHint: "约 25 分钟",            scene: "日常分析" },
  { value: "deep",     label: "深度", sample: 140, officialSample: 60,  commentLimit: 2000, timeHint: "约 60 分钟",            scene: "深度研究" },
];

const TIME_RANGE_OPTIONS = [
  { days: 30,  label: "近1个月",  subLabel: "近期热度" },
  { days: 90,  label: "近3个月",  subLabel: "季度趋势" },
  { days: 180, label: "近半年",   subLabel: "中长期积累" },
];

// ── 分析表单 ──────────────────────────────────────────────────────────────────
function AnalysisForm({ email, license, onSignOut, onQuotaChange }: {
  email: string;
  license: LicenseInfo;
  onSignOut: () => void;
  onQuotaChange: (info: LicenseInfo) => void;
}) {
  const router = useRouter();

  const [taskType, setTaskType] = useState<"benchmark" | "insight" | "monitor">("benchmark");
  const [brand, setBrand] = useState("");
  const [competitors, setCompetitors] = useState<string[]>([]);
  const [compInput, setCompInput] = useState("");
  const [industryKeywords, setIndustryKeywords] = useState<string[]>([]);
  const [industryInput, setIndustryInput] = useState("");
  const [depth, setDepth] = useState("standard");
  const [timeRanges, setTimeRanges] = useState<number[]>([30]);
  const [focuses, setFocuses] = useState<string[]>([]);
  const [focusInput, setFocusInput] = useState("");
  const [focusExpanded, setFocusExpanded] = useState(true); // 默认展开

  const DEFAULT_NEG_KEYWORDS = ["差评", "退款", "骗", "坑", "后悔", "不推荐", "避雷", "踩雷", "投诉", "过敏", "烂脸", "变质"];
  const [negKeywords, setNegKeywords] = useState<string[]>([]);
  const [negInput, setNegInput] = useState("");
  const [negExpanded, setNegExpanded] = useState(false);
  const [officialCandidates, setOfficialCandidates] = useState<Record<string, OfficialAccount[]>>({});
  const [officialInputs, setOfficialInputs] = useState<Record<string, string>>({});
  const [loadingOfficialCandidates, setLoadingOfficialCandidates] = useState(false);

  const [suggestedComps, setSuggestedComps] = useState<string[]>([]);
  const [suggestedFocuses, setSuggestedFocuses] = useState<string[]>([]);
  const [suggestingComps, setSuggestingComps] = useState(false);
  const [suggestingFocuses, setSuggestingFocuses] = useState(false);

  const [showConfirm, setShowConfirm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [activateCode, setActivateCode] = useState("");
  const [activating, setActivating] = useState(false);
  const [activateMsg, setActivateMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastBrand = useRef("");

  // 品牌名变化 → 600ms 防抖后按当前报告类型拉建议
  useEffect(() => {
    if (timer.current) clearTimeout(timer.current);
    if (!brand.trim()) {
      setSuggestedComps([]);
      setSuggestedFocuses([]);
      return;
    }
    timer.current = setTimeout(() => {
      if (brand.trim() === lastBrand.current) return;
      lastBrand.current = brand.trim();

      if (taskType === "benchmark") {
        setSuggestingComps(true);
        fetch("/api/suggest", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ brand, type: "competitors" }),
        })
          .then((r) => r.json())
          .then((d) => setSuggestedComps(d.result || []))
          .catch(() => {})
          .finally(() => setSuggestingComps(false));
      } else {
        setSuggestedComps([]);
      }

      if (taskType === "benchmark") {
        setSuggestingFocuses(true);
        fetch("/api/suggest", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ brand, competitors, depth, type: "focuses" }),
        })
          .then((r) => r.json())
          .then((d) => setSuggestedFocuses(d.result || []))
          .catch(() => {})
          .finally(() => setSuggestingFocuses(false));
      } else {
        setSuggestedFocuses([]);
      }
    }, 600);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [brand, taskType]);

  // 竞品/深度变化后重新刷新关注点（仅 benchmark 需要）
  const focusTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    if (!brand.trim() || taskType !== "benchmark") {
      setSuggestedFocuses([]);
      return;
    }
    if (focusTimer.current) clearTimeout(focusTimer.current);
    focusTimer.current = setTimeout(() => {
      setSuggestingFocuses(true);
      fetch("/api/suggest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ brand, competitors, depth, type: "focuses" }),
      })
        .then((r) => r.json())
        .then((d) => setSuggestedFocuses(d.result || []))
        .catch(() => {})
        .finally(() => setSuggestingFocuses(false));
    }, 500);
  }, [competitors, depth, taskType, brand]);

  function toggleTimeRange(days: number) {
    setTimeRanges((prev) =>
      prev.includes(days)
        ? (prev.length === 1 ? prev : prev.filter((d) => d !== days))
        : [...prev, days].sort((a, b) => a - b)
    );
  }

  function addComp(name: string) {
    const t = name.trim();
    if (t && !competitors.includes(t)) setCompetitors([...competitors, t]);
    setCompInput("");
  }

  function addIndustryKeyword(name: string) {
    const t = name.trim();
    if (t && !industryKeywords.includes(t)) setIndustryKeywords([...industryKeywords, t]);
    setIndustryInput("");
  }

  function toggleFocus(f: string) {
    setFocuses((prev) =>
      prev.includes(f) ? prev.filter((x) => x !== f) : [...prev, f]
    );
  }

  function addFocusManual() {
    const t = focusInput.trim();
    if (t && !focuses.includes(t)) setFocuses([...focuses, t]);
    setFocusInput("");
  }

  async function refreshOfficialCandidates() {
    if (taskType === "monitor") return;
    const brands = [brand.trim(), ...(taskType === "benchmark" ? competitors : [])].filter(Boolean);
    if (!brands.length) return;
    setLoadingOfficialCandidates(true);
    try {
      const brandKeywordsMap: Record<string, string[]> = {
        [brand.trim()]: [brand.trim()],
      };
      if (taskType === "benchmark") {
        for (const comp of competitors) brandKeywordsMap[comp] = [comp];
      }
      const res = await fetch("/api/official-accounts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ brands, brand_keywords_map: brandKeywordsMap }),
      });
      const data = await res.json();
      if (data?.result) setOfficialCandidates(data.result);
    } catch {}
    finally { setLoadingOfficialCandidates(false); }
  }

  function toggleOfficialAccount(brandName: string, userId: string) {
    setOfficialCandidates((prev) => ({
      ...prev,
      [brandName]: (prev[brandName] || []).map((acc) => acc.user_id === userId ? { ...acc, selected: !acc.selected } : acc),
    }));
  }

  function addManualOfficialAccount(brandName: string) {
    const val = (officialInputs[brandName] || "").trim();
    if (!val) return;
    const match = val.match(/\/user\/profile\/([^?/]+)/);
    const userId = match ? match[1] : val;
    setOfficialCandidates((prev) => {
      const current = prev[brandName] || [];
      if (current.some((acc) => acc.user_id === userId)) return prev;
      return {
        ...prev,
        [brandName]: [...current, { user_id: userId, nickname: `手动添加 ${userId.slice(0, 6)}`, verified: false, score: 999, source: "manual", selected: true }],
      };
    });
    setOfficialInputs((prev) => ({ ...prev, [brandName]: "" }));
  }

  const chosenDepth = DEPTH_OPTIONS.find((d) => d.value === depth)!;
  const activeOfficialBrands = [brand.trim(), ...(taskType === "benchmark" ? competitors : [])].filter(Boolean);

  async function handleActivate() {
    if (!activateCode.trim()) return;
    setActivating(true); setActivateMsg(null);
    try {
      const res = await fetch("/api/activate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: activateCode.trim() }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      setActivateMsg({ ok: true, text: `激活成功！已增加 ${data.added} 次` });
      setActivateCode("");
      // 刷新次数
      const qRes = await fetch("/api/auth/check-license");
      if (qRes.ok) onQuotaChange(await qRes.json());
    } catch (err: unknown) {
      setActivateMsg({ ok: false, text: err instanceof Error ? err.message : "激活失败" });
    } finally {
      setActivating(false);
    }
  }

  async function handleSubmit() {
    setLoading(true); setError("");
    const effectiveTimeRanges = timeRanges.length ? [...timeRanges].sort((a, b) => a - b) : [30];
    const submitPayload = {
      brand_keywords: [brand],
      competitor_keywords: taskType === "insight" ? [] : competitors,
      industry_keywords: taskType === "insight" ? industryKeywords : [],
      sample_size: chosenDepth.sample,
      official_sample_size: chosenDepth.officialSample,
      comment_limit: chosenDepth.commentLimit,
      depth_key: depth,
      time_range_days: effectiveTimeRanges[effectiveTimeRanges.length - 1],
      time_range_days_list: effectiveTimeRanges,
      custom_requirements: focuses.length ? focuses.join("；") : null,
      negative_keywords: negKeywords.length ? negKeywords : null,
      official_accounts: Object.fromEntries(
        activeOfficialBrands
          .map((brandName) => [brandName, (officialCandidates[brandName] || []).filter((acc) => acc.selected !== false)] as const)
          .filter(([, accounts]) => accounts.length > 0)
      ),
      task_type: taskType,
      ...(depth === "test" && { dev: true }),
    };
    try {
      const res = await fetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(submitPayload),
      });
      let data: Record<string, string> = {};
      try { data = await res.json(); } catch {}
      if (!res.ok) throw new Error(data.error || `请求失败 (${res.status})`);
      await logEvent("task_submit_click", { email, task_id: data.task_id,
        message: `提交成功 brand=${brand} type=${taskType}`,
        meta: { task_type: taskType, brand, depth } });
      // 本地缓存最近任务 id，方便找回
      try {
        const prev = JSON.parse(localStorage.getItem("redvis_recent_tasks") || "[]") as string[];
        const next = [data.task_id, ...prev.filter((id: string) => id !== data.task_id)].slice(0, 20);
        localStorage.setItem("redvis_recent_tasks", JSON.stringify(next));
      } catch {}
      router.push(`/tasks/${data.task_id}`);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "提交失败，请重试";
      setError(msg);
      setShowConfirm(false);
      await logEvent("task_submit_error", { level: "error", email,
        message: msg, meta: { task_type: taskType, brand, depth } });
    } finally {
      setLoading(false);
    }
  }

  const remaining = license.quota - license.used;

  return (
    <>
      {/* 确认弹窗 — portal 到 body，脱离 backdrop-filter stacking context */}
      {showConfirm && typeof document !== "undefined" && createPortal(
        <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setShowConfirm(false)} />
          <div className="relative bg-white rounded-3xl border border-[#e5e5e5] shadow-2xl p-8 w-full max-w-sm">
            <h3 className="text-lg font-bold text-[#111] mb-5">确认提交</h3>
            <div className="space-y-3 mb-6 text-sm">
              {[
                {
                  label: "类型",
                  value:
                    taskType === "benchmark"
                      ? "品牌诊断"
                      : taskType === "insight"
                        ? "行业洞察"
                        : "口碑监控",
                },
                { label: "品牌", value: brand },
                ...(taskType === "insight" ? [{ label: "行业词", value: industryKeywords.length ? industryKeywords.join("、") : "未填写" }] : []),
                { label: "竞品", value: taskType === "benchmark" ? (competitors.length ? competitors.join("、") : "AI 自动匹配") : "不分析竞品" },
                { label: "官号", value: taskType === "monitor" ? "不采官号" : `${activeOfficialBrands.reduce((sum, brandName) => sum + (officialCandidates[brandName] || []).filter((acc) => acc.selected !== false).length, 0)} 个已选` },
                { label: "深度", value: `${chosenDepth.label}（${chosenDepth.sample} 篇笔记 · ${chosenDepth.commentLimit >= 1000 ? chosenDepth.commentLimit / 1000 + "k" : chosenDepth.commentLimit} 条评论）` },
                { label: "时间范围", value: timeRanges.map((days) => TIME_RANGE_OPTIONS.find((opt) => opt.days === days)?.label || `${days}天`).join("、") },
                { label: "消耗次数", value: `1 次（剩余 ${remaining - 1}）` },
              ].map((row) => (
                <div key={row.label} className="flex justify-between gap-4">
                  <span className="text-[#999]">{row.label}</span>
                  <span className="text-[#111] font-medium text-right">{row.value}</span>
                </div>
              ))}
              {focuses.length > 0 && (
                <div className="pt-3 border-t border-[#f0f0f0]">
                  <p className="text-[#999] mb-2">特别需求</p>
                  <div className="flex flex-wrap gap-1.5">
                    {focuses.map((f) => (
                      <span key={f} className="text-xs bg-[#f5f5f4] text-[#555] px-2.5 py-1 rounded-full">{f}</span>
                    ))}
                  </div>
                </div>
              )}
            </div>
            {error && <p className="text-sm text-red-500 mb-3">{error}</p>}
            <div className="flex gap-3">
              <button onClick={() => setShowConfirm(false)}
                className="flex-1 border border-[#e5e5e5] rounded-2xl py-3 text-sm text-[#555] hover:border-[#bbb] transition-all">
                取消
              </button>
              <button onClick={handleSubmit} disabled={loading}
                className="flex-1 bg-[#111] text-white rounded-2xl py-3 text-sm font-semibold hover:bg-[#333] disabled:opacity-40 transition-all">
                {loading ? "提交中..." : "确认开始 →"}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}

      <div className="w-full space-y-6">
        {/* Tab 切换器 */}
        <div>
          <div className="grid grid-cols-3 gap-1 bg-white/40 rounded-2xl p-1 border border-white/60">
            <button
              onClick={() => setTaskType("benchmark")}
              className={`flex-1 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                taskType === "benchmark"
                  ? "bg-[#111] text-white shadow"
                  : "text-[#888] hover:text-[#555]"
              }`}
            >
              品牌诊断
            </button>
            <button
              onClick={() => setTaskType("insight")}
              className={`flex-1 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                taskType === "insight"
                  ? "bg-[#111] text-white shadow"
                  : "text-[#888] hover:text-[#555]"
              }`}
            >
              行业洞察
            </button>
            <button
              onClick={() => setTaskType("monitor")}
              className={`flex-1 py-2.5 rounded-xl text-sm font-semibold transition-all ${
                taskType === "monitor"
                  ? "bg-[#111] text-white shadow"
                  : "text-[#888] hover:text-[#555]"
              }`}
            >
              口碑监控
            </button>
          </div>
          <p className="text-xs text-[#aaa] mt-2 text-center">
            {taskType === "benchmark"
              ? "诊断你的品牌在小红书上的内容表现，找出差距和机会"
              : taskType === "insight"
                ? "看行业里什么内容在起量，哪些需求还没人占位"
                : "只看用户自发 UGC，监控大家在说什么、哪些话题有传播潜力"}
          </p>
        </div>

        {/* Header */}
        <div>
          <h1 className="text-3xl font-bold text-[#111] tracking-tight mb-1">
            {taskType === "benchmark" ? "小红书品牌诊断" : taskType === "insight" ? "小红书行业洞察" : "小红书口碑监控"}
          </h1>
          <p className="text-[#888]">
            {taskType === "benchmark"
              ? "输入品牌和竞品，AI 自动采集并生成对比报告"
              : taskType === "insight"
                ? "输入品牌和行业关键词，AI 自动采集并生成洞察报告"
                : "输入品牌，AI 自动分析用户自发内容和口碑话题"}
          </p>
        </div>

        {/* 品牌输入 */}
        <div>
          <label className="block text-sm font-semibold text-[#111] mb-2">你的品牌是？</label>
          <input
            type="text"
            value={brand}
            onChange={(e) => setBrand(e.target.value)}
            placeholder="例：完美日记、花西子、参半..."
            autoFocus
            className="w-full bg-white/60 border border-white/80 rounded-2xl px-5 py-4 text-base text-[#111] placeholder-[#aaa] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
          />
        </div>

        {/* 竞品 */}
        {taskType === "benchmark" && (
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-sm font-semibold text-[#111]">
              竞品
              {taskType === "benchmark" && <span className="text-xs font-normal text-[#aaa] ml-1"></span>}
            </label>
            <span className="text-xs text-[#aaa]">不选则 AI 自动匹配</span>
          </div>

          {/* AI 建议竞品 */}
          {suggestingComps && (
            <div className="flex items-center gap-2 mb-3 text-xs text-[#aaa]">
              <div className="flex gap-0.5">
                {[0,1,2].map((i) => (
                  <div key={i} className="w-1 h-1 rounded-full bg-[#bbb] animate-bounce" style={{ animationDelay: `${i*0.15}s` }} />
                ))}
              </div>
              AI 推测中...
            </div>
          )}
          {suggestedComps.length > 0 && (
            <div className="mb-3">
              <div className="flex flex-wrap gap-2 mb-2">
                {suggestedComps.map((s) => (
                  <button key={s} onClick={() => addComp(s)}
                    className={`text-sm px-3.5 py-1.5 rounded-full border transition-all ${
                      competitors.includes(s)
                        ? "border-[#111] bg-[#111] text-white"
                        : "border-[#ddd] bg-white/60 text-[#555] hover:border-[#111] backdrop-blur-sm"
                    }`}>
                    {competitors.includes(s) ? "✓ " : ""}{s}
                  </button>
                ))}
              </div>
              <button
                onClick={() => {
                  if (!brand.trim()) return;
                  setSuggestingComps(true);
                  fetch("/api/suggest", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ brand, type: "competitors" }),
                  }).then(r => r.json()).then(d => setSuggestedComps(d.result || [])).catch(() => {}).finally(() => setSuggestingComps(false));
                }}
                className="text-xs text-[#aaa] hover:text-[#555] transition-colors"
              >
                ↻ 换一批
              </button>
            </div>
          )}

          {/* 手动输入 */}
          <div className="flex gap-2">
            <input
              type="text"
              value={compInput}
              onChange={(e) => setCompInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addComp(compInput); } }}
              placeholder="手动添加竞品"
              className="flex-1 bg-white/60 border border-white/80 rounded-2xl px-4 py-3 text-sm text-[#111] placeholder-[#bbb] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
            />
            <button onClick={() => addComp(compInput)}
              className="px-5 bg-white/60 border border-white/80 rounded-2xl text-sm text-[#555] hover:bg-white/90 hover:border-[#111]/20 backdrop-blur-sm transition-all">
              添加
            </button>
          </div>

          {/* 已选竞品 */}
          {competitors.length > 0 && (
            <div className="flex flex-wrap gap-2 mt-3">
              {competitors.map((c) => (
                <span key={c} className="inline-flex items-center gap-1.5 text-sm bg-[#111] text-white px-3.5 py-1.5 rounded-full">
                  {c}
                  <button onClick={() => setCompetitors(competitors.filter((x) => x !== c))} className="opacity-60 hover:opacity-100 text-xs">×</button>
                </span>
              ))}
            </div>
          )}
        </div>
        )}

        {/* 行业关键词 */}
        {taskType === "insight" && (
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-sm font-semibold text-[#111]">行业关键词</label>
              <span className="text-xs text-[#aaa]">用于采集更宽泛的行业趋势内容</span>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={industryInput}
                onChange={(e) => setIndustryInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addIndustryKeyword(industryInput); } }}
                placeholder="例：肯尼亚旅游、非洲旅行、safari..."
                className="flex-1 bg-white/60 border border-white/80 rounded-2xl px-4 py-3 text-sm text-[#111] placeholder-[#bbb] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
              />
              <button onClick={() => addIndustryKeyword(industryInput)}
                className="px-5 bg-white/60 border border-white/80 rounded-2xl text-sm text-[#555] hover:bg-white/90 hover:border-[#111]/20 backdrop-blur-sm transition-all">
                添加
              </button>
            </div>
            {industryKeywords.length > 0 && (
              <div className="flex flex-wrap gap-2 mt-3">
                {industryKeywords.map((kw) => (
                  <span key={kw} className="inline-flex items-center gap-1.5 text-sm bg-[#111] text-white px-3.5 py-1.5 rounded-full">
                    {kw}
                    <button onClick={() => setIndustryKeywords(industryKeywords.filter((x) => x !== kw))} className="opacity-60 hover:opacity-100 text-xs">×</button>
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* 官号候选（benchmark / insight） */}
        {taskType !== "monitor" && (brand.trim() || competitors.length > 0) && (
          <div>
            <div className="flex items-center justify-between mb-2 gap-3">
              <div>
                <label className="block text-sm font-semibold text-[#111] mb-1">官号候选</label>
                <p className="text-xs text-[#bbb]">系统会按品牌词自动搜索多个官号候选，你可以勾选、取消，或手动补充主页链接</p>
              </div>
              <button
                onClick={refreshOfficialCandidates}
                type="button"
                className="px-4 py-2 bg-white/60 border border-white/80 rounded-2xl text-xs text-[#555] hover:bg-white/90 backdrop-blur-sm transition-all"
              >
                {loadingOfficialCandidates ? "识别中..." : "自动识别官号"}
              </button>
            </div>
            <div className="space-y-4">
              {[brand.trim(), ...(taskType === "benchmark" ? competitors : [])].filter(Boolean).map((name) => {
                const accounts = officialCandidates[name] || [];
                return (
                  <div key={name} className="rounded-2xl border border-white/70 bg-white/35 p-3 backdrop-blur-sm">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="text-sm font-semibold text-[#111]">{name}</span>
                      <span className="text-[11px] text-[#aaa]">已选 {accounts.filter((acc) => acc.selected !== false).length} 个</span>
                    </div>

                    {accounts.length > 0 ? (
                      <div className="flex flex-wrap gap-2 mb-3">
                        {accounts.map((acc) => (
                          <button
                            key={`${name}-${acc.user_id}`}
                            type="button"
                            onClick={() => toggleOfficialAccount(name, acc.user_id)}
                            className={`inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full border transition-all ${
                              acc.selected !== false
                                ? "border-[#111] bg-[#111] text-white"
                                : "border-[#ddd] bg-white/70 text-[#666]"
                            }`}
                          >
                            <span>{acc.nickname || acc.user_id}</span>
                            {acc.verified ? <span>蓝V</span> : null}
                            {typeof acc.score === "number" ? <span className="opacity-70">{acc.score}</span> : null}
                            {acc.source === "manual" ? <span className="opacity-70">手动</span> : null}
                          </button>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-[#aaa] mb-3">还没有候选官号，点右上角自动识别，或直接手动补充。</p>
                    )}

                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={officialInputs[name] || ""}
                        onChange={(e) => setOfficialInputs((prev) => ({ ...prev, [name]: e.target.value }))}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") {
                            e.preventDefault();
                            addManualOfficialAccount(name);
                          }
                        }}
                        placeholder="粘贴小红书主页链接或直接填 user_id"
                        className="flex-1 bg-white/60 border border-white/80 rounded-xl px-3 py-2 text-xs text-[#111] placeholder-[#bbb] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
                      />
                      <button
                        type="button"
                        onClick={() => addManualOfficialAccount(name)}
                        className="px-4 bg-white/60 border border-white/80 rounded-xl text-xs text-[#555] hover:bg-white/90 transition-all"
                      >
                        添加
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* 分析深度（monitor 模式隐藏） */}
        {(taskType === "benchmark" || taskType === "insight" || taskType === "monitor") && (
        <div>
          <label className="block text-sm font-semibold text-[#111] mb-3">分析深度</label>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {DEPTH_OPTIONS.map((opt) => (
              <button key={opt.value} onClick={() => setDepth(opt.value)}
                className={`relative flex flex-col items-start px-3 py-3 rounded-2xl border text-left transition-all backdrop-blur-sm ${
                  depth === opt.value
                    ? "border-[#111] bg-[#111] text-white shadow-lg"
                    : "border-white/80 bg-white/60 text-[#555] hover:bg-white/80"
                }`}>
                {opt.badge && (
                  <span className={`absolute -top-2 -right-1 text-[9px] font-bold px-1.5 py-0.5 rounded-full ${
                    depth === opt.value ? "bg-white text-[#111]" : "bg-amber-400 text-white"
                  }`}>
                    {opt.badge}
                  </span>
                )}
                <span className="font-semibold text-sm mb-1.5">{opt.label}</span>
                <span className={`text-[11px] leading-5 ${depth === opt.value ? "text-white/80" : "text-[#777]"}`}>
                  {opt.sample} 篇笔记<br />
                  {opt.commentLimit >= 1000 ? `${opt.commentLimit / 1000}k` : opt.commentLimit} 条评论
                </span>
                <span className={`text-[10px] mt-1.5 ${depth === opt.value ? "text-white/55" : "text-[#bbb]"}`}>
                  {opt.scene} · {opt.timeHint}
                </span>
              </button>
            ))}
          </div>
        </div>
        )}

        {/* 数据时间范围 */}
        <div>
          <label className="block text-sm font-semibold text-[#111] mb-2">数据时间范围</label>
          <p className="text-xs text-[#aaa] mb-3">支持多选。勾选多个时间段后，系统会在各时间段内分别抽样，不会只看最新数据。</p>
          <div className="grid grid-cols-3 gap-2">
            {TIME_RANGE_OPTIONS.map((opt) => {
              const selected = timeRanges.includes(opt.days);
              return (
                <button key={opt.days} type="button" onClick={() => toggleTimeRange(opt.days)}
                  className={`flex flex-col items-center px-2 py-3 rounded-2xl border text-center transition-all backdrop-blur-sm ${
                    selected
                      ? "border-[#111] bg-[#111] text-white shadow-lg"
                      : "border-white/80 bg-white/60 text-[#555] hover:bg-white/80"
                  }`}>
                  <span className="font-semibold text-sm">{opt.label}</span>
                  <span className={`text-[11px] mt-1 ${selected ? "text-white/75" : "text-[#aaa]"}`}>{opt.subLabel}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* 特别需求（仅 benchmark 模式） */}
        {taskType === "benchmark" && (
        <div>
          <button
            onClick={() => setFocusExpanded(!focusExpanded)}
            className="flex items-center justify-between w-full text-sm font-semibold text-[#111] mb-2"
          >
            <span>特别需求 {focuses.length > 0 && <span className="text-xs font-normal text-[#aaa] ml-1">已选 {focuses.length} 项</span>}</span>
            <span className={`text-[#aaa] transition-transform duration-200 ${focusExpanded ? "rotate-180" : ""}`}>▾</span>
          </button>

          {focusExpanded && (
            <div className="space-y-3">
              {suggestingFocuses && (
                <div className="flex items-center gap-2 text-xs text-[#aaa]">
                  <div className="flex gap-0.5">
                    {[0,1,2].map((i) => (
                      <div key={i} className="w-1 h-1 rounded-full bg-[#bbb] animate-bounce" style={{ animationDelay: `${i*0.15}s` }} />
                    ))}
                  </div>
                  AI 生成中...
                </div>
              )}
              {suggestedFocuses.length > 0 && (
                <div>
                  <div className="flex flex-wrap gap-2 mb-2">
                    {suggestedFocuses.map((f) => (
                      <button key={f} onClick={() => toggleFocus(f)}
                        className={`text-sm px-3.5 py-1.5 rounded-full border transition-all ${
                          focuses.includes(f)
                            ? "border-[#111] bg-[#111] text-white"
                            : "border-[#ddd] bg-white/60 text-[#555] hover:border-[#111] backdrop-blur-sm"
                        }`}>
                        {focuses.includes(f) ? "✓ " : ""}{f}
                      </button>
                    ))}
                  </div>
                  <button
                    onClick={() => {
                      if (!brand.trim()) return;
                      setSuggestingFocuses(true);
                      fetch("/api/suggest", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ brand, competitors, depth, type: "focuses" }),
                      }).then(r => r.json()).then(d => setSuggestedFocuses(d.result || [])).catch(() => {}).finally(() => setSuggestingFocuses(false));
                    }}
                    className="text-xs text-[#aaa] hover:text-[#555] transition-colors"
                  >
                    ↻ 换一批
                  </button>
                </div>
              )}
              <div className="flex gap-2">
                <input
                  type="text"
                  value={focusInput}
                  onChange={(e) => setFocusInput(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addFocusManual(); } }}
                  placeholder="自定义关注点，回车添加"
                  className="flex-1 bg-white/60 border border-white/80 rounded-2xl px-4 py-3 text-sm text-[#111] placeholder-[#bbb] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
                />
                <button onClick={addFocusManual}
                  className="px-5 bg-white/60 border border-white/80 rounded-2xl text-sm text-[#555] hover:bg-white/90 backdrop-blur-sm transition-all">
                  添加
                </button>
              </div>
              {focuses.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {focuses.map((f) => (
                    <span key={f} className="inline-flex items-center gap-1.5 text-sm bg-[#111] text-white px-3.5 py-1.5 rounded-full">
                      {f}
                      <button onClick={() => setFocuses(focuses.filter((x) => x !== f))} className="opacity-60 hover:opacity-100 text-xs">×</button>
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
        )}

        {/* 负面监控词 */}
        <div>
          <button
            onClick={() => setNegExpanded(!negExpanded)}
            className="flex items-center justify-between w-full text-sm font-semibold text-[#111] mb-2"
          >
            <span>负面监控词 <span className="text-xs font-normal text-[#aaa] ml-1">{negKeywords.length > 0 ? `已自定义 ${negKeywords.length} 个` : "使用默认词表"}</span></span>
            <span className={`text-[#aaa] transition-transform duration-200 ${negExpanded ? "rotate-180" : ""}`}>▾</span>
          </button>

          {negExpanded && (
            <div className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {DEFAULT_NEG_KEYWORDS.map((w) => (
                  <span key={w} className={`text-xs px-2.5 py-1 rounded-full border transition-all cursor-pointer ${
                    negKeywords.includes(w)
                      ? "border-red-400 bg-red-50 text-red-600"
                      : "border-[#ddd] bg-white/60 text-[#888] hover:border-red-300 backdrop-blur-sm"
                  }`} onClick={() => setNegKeywords(prev => prev.includes(w) ? prev.filter(x => x !== w) : [...prev, w])}>
                    {negKeywords.includes(w) ? "✓ " : ""}{w}
                  </span>
                ))}
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={negInput}
                  onChange={(e) => setNegInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      const t = negInput.trim();
                      if (t && !negKeywords.includes(t)) setNegKeywords([...negKeywords, t]);
                      setNegInput("");
                    }
                  }}
                  placeholder="添加自定义负面词，回车确认"
                  className="flex-1 bg-white/60 border border-white/80 rounded-2xl px-4 py-3 text-sm text-[#111] placeholder-[#bbb] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm"
                />
              </div>
              {negKeywords.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {negKeywords.map((w) => (
                    <span key={w} className="inline-flex items-center gap-1 text-xs bg-red-50 border border-red-200 text-red-600 px-2.5 py-1 rounded-full">
                      {w}
                      <button onClick={() => setNegKeywords(negKeywords.filter(x => x !== w))} className="opacity-60 hover:opacity-100">×</button>
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* 提交 */}
        <button
          onClick={() => brand.trim() && (taskType !== "insight" || industryKeywords.length > 0) && setShowConfirm(true)}
          disabled={!brand.trim() || license.used >= license.quota || (taskType === "insight" && industryKeywords.length === 0)}
          className="w-full bg-[#111] text-white rounded-2xl px-6 py-4 text-base font-semibold hover:bg-[#333] disabled:opacity-30 transition-all mt-2"
        >
          {license.used >= license.quota ? "次数已用完，请激活激活码" : taskType === "insight" && industryKeywords.length === 0 ? "请先添加行业关键词" : "开始分析 →"}
        </button>

        {/* 次数 + 激活码 */}
        <div className="pt-2 border-t border-white/40 space-y-3">
          <div className="flex items-center justify-between text-xs text-[#888]">
            <span>
              剩余次数：<span className={`font-semibold ${license.quota - license.used <= 0 ? "text-red-500" : "text-[#111]"}`}>
                {license.quota - license.used}
              </span> / {license.quota}
            </span>
            <button onClick={onSignOut} className="text-[#bbb] hover:text-[#555] transition-colors">
              退出（{email}）
            </button>
          </div>

          <div className="flex gap-2">
            <input
              type="text"
              value={activateCode}
              onChange={(e) => { setActivateCode(e.target.value.toUpperCase()); setActivateMsg(null); }}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); handleActivate(); } }}
              placeholder="输入激活码增加次数"
              className="flex-1 bg-white/60 border border-white/80 rounded-2xl px-4 py-2.5 text-sm text-[#111] placeholder-[#bbb] focus:outline-none focus:border-[#111]/30 focus:bg-white/80 transition-all backdrop-blur-sm font-mono tracking-wider"
            />
            <button
              onClick={handleActivate}
              disabled={activating || !activateCode.trim()}
              className="px-5 bg-white/60 border border-white/80 rounded-2xl text-sm text-[#555] hover:bg-white/90 backdrop-blur-sm transition-all disabled:opacity-40"
            >
              {activating ? "..." : "激活"}
            </button>
          </div>
          {activateMsg && (
            <p className={`text-xs ${activateMsg.ok ? "text-emerald-600" : "text-red-500"}`}>
              {activateMsg.text}
            </p>
          )}
        </div>
      </div>
    </>
  );
}

// ── 最近任务 ──────────────────────────────────────────────────────────────────
type RecentTask = {
  id: string;
  status: string;
  task_type: string;
  brand_keywords: string[];
  created_at: string;
  progress?: { pct?: number };
};

function RecentTasks() {
  const [tasks, setTasks] = useState<RecentTask[]>([]);

  useEffect(() => {
    fetch("/api/tasks")
      .then((r) => r.ok ? r.json() : [])
      .then((data) => Array.isArray(data) ? setTasks(data) : setTasks([]))
      .catch(() => {});
  }, []);

  if (!tasks.length) return null;

  function reportPath(t: RecentTask) {
    if (t.task_type === "monitor") return `/reports/${t.id}/monitor`;
    if (t.task_type === "growth") return `/reports/${t.id}/growth`;
    if (t.task_type === "insight") return `/reports/${t.id}/insight`;
    return `/reports/${t.id}`;
  }

  const statusLabel: Record<string, string> = {
    pending: "等待中", running: "分析中", completed: "已完成", failed: "失败",
  };
  const typeLabel: Record<string, string> = {
    benchmark: "品牌诊断", insight: "行业洞察", monitor: "口碑监控", growth: "增长分析",
  };

  return (
    <div className="mt-4 w-full max-w-lg mx-auto">
      <p className="text-xs text-[#aaa] mb-2 px-1">最近任务</p>
      <div className="space-y-2">
        {tasks.map((t) => {
          const isRunning = t.status === "pending" || t.status === "running";
          const isDone = t.status === "completed";
          const isFailed = t.status === "failed";
          const href = isDone ? reportPath(t) : `/tasks/${t.id}`;
          const pct = t.progress?.pct ?? 0;
          return (
            <a
              key={t.id}
              href={href}
              className="flex items-center justify-between gap-3 bg-white/40 backdrop-blur-sm border border-white/60 rounded-2xl px-4 py-3 hover:bg-white/60 transition-colors"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                {isRunning && (
                  <div className="relative w-2 h-2 flex-shrink-0">
                    <div className="absolute inset-0 rounded-full bg-blue-500 animate-ping opacity-60" />
                    <div className="relative w-2 h-2 rounded-full bg-blue-500" />
                  </div>
                )}
                {isDone && <div className="w-2 h-2 rounded-full bg-emerald-500 flex-shrink-0" />}
                {isFailed && <div className="w-2 h-2 rounded-full bg-red-400 flex-shrink-0" />}
                {!isRunning && !isDone && !isFailed && <div className="w-2 h-2 rounded-full bg-[#ccc] flex-shrink-0" />}
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="text-sm font-medium text-[#111] truncate">{t.brand_keywords?.[0] || "—"}</span>
                    <span className="text-[10px] text-[#999] bg-[#f0f0f0] rounded px-1.5 py-0.5 flex-shrink-0">{typeLabel[t.task_type] || t.task_type}</span>
                  </div>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className={`text-[11px] ${isDone ? "text-emerald-600" : isFailed ? "text-red-400" : "text-blue-500"}`}>
                      {statusLabel[t.status] || t.status}
                      {isRunning && pct > 0 ? ` ${pct}%` : ""}
                    </span>
                    <span className="text-[11px] text-[#bbb]">{new Date(t.created_at).toLocaleDateString("zh-CN", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" })}</span>
                  </div>
                </div>
              </div>
              <span className="text-xs text-[#999] flex-shrink-0">
                {isDone ? "查看报告 →" : isRunning ? "继续查看 →" : "查看详情 →"}
              </span>
            </a>
          );
        })}
      </div>
    </div>
  );
}

// ── 主页 ──────────────────────────────────────────────────────────────────────
export default function HomePage() {
  const [email, setEmail] = useState<string | null>(null);
  const [license, setLicense] = useState<LicenseInfo | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    async function restoreSession() {
      try {
        const supabase = createClient();
        const { data: { user } } = await supabase.auth.getUser();
        if (user?.email) {
          const res = await fetch("/api/auth/check-license");
          if (res.ok) {
            const data = await res.json();
            setEmail(data.email);
            setLicense(data);
          }
        }
      } catch { /* 未登录 */ }
      finally { setChecking(false); }
    }
    restoreSession();
  }, []);

  const handleLoggedIn = useCallback((e: string, info: LicenseInfo) => {
    setEmail(e);
    setLicense(info);
  }, []);

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    setEmail(null);
    setLicense(null);
  }

  return (
    <div className="min-h-screen relative">
      <FlowBackground />

      {/* Nav */}
      <header className="relative z-10 px-8 py-5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-base font-bold tracking-tight text-[#111]">Redvis</span>
          <span className="text-xs text-[#999] border border-[#ddd] rounded-md px-1.5 py-0.5 bg-white/50 backdrop-blur-sm">Beta</span>
        </div>
        {email && (
          <span className="text-xs text-[#999] bg-white/50 backdrop-blur-sm border border-[#e5e5e5] rounded-full px-3 py-1">{email}</span>
        )}
      </header>

      <div className="relative z-10 flex flex-col items-center justify-center min-h-[calc(100vh-72px)] px-4 py-8">
        {checking ? (
          <div className="text-sm text-[#bbb]">加载中...</div>
        ) : (
          /* 卡片不加 isolation，Modal 用 portal 到 body */
          <>
            <div className="bg-white/40 backdrop-blur-2xl rounded-3xl border border-white/70 shadow-2xl p-10 w-full max-w-lg">
              {!email || !license ? (
                <OTPForm onLoggedIn={handleLoggedIn} />
              ) : (
                <AnalysisForm email={email} license={license} onSignOut={handleSignOut} onQuotaChange={setLicense} />
              )}
            </div>
            {email && <RecentTasks />}
          </>
        )}
      </div>
    </div>
  );
}
