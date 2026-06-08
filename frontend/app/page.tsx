"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

function HeroWaves() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d")!;
    let raf: number;
    function resize() {
      canvas!.width = canvas!.offsetWidth;
      canvas!.height = canvas!.offsetHeight;
    }
    resize();
    window.addEventListener("resize", resize);
    const waves = [
      { A: 0.045, freq: 1.2, speed: 0.18, yRatio: 0.62, color: "rgba(186,220,246,0.55)" },
      { A: 0.035, freq: 1.8, speed: 0.24, yRatio: 0.68, color: "rgba(163,207,241,0.45)" },
      { A: 0.055, freq: 0.9, speed: 0.14, yRatio: 0.74, color: "rgba(143,195,236,0.50)" },
      { A: 0.028, freq: 2.2, speed: 0.30, yRatio: 0.80, color: "rgba(120,180,228,0.60)" },
      { A: 0.040, freq: 1.5, speed: 0.20, yRatio: 0.88, color: "rgba(96,163,220,0.70)" },
    ];
    function draw() {
      const t = performance.now() / 1000;
      const W = canvas!.width, H = canvas!.height;
      ctx.clearRect(0, 0, W, H);
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, "#f0f7ff");
      sky.addColorStop(0.5, "#deeefa");
      sky.addColorStop(1, "#c8e4f5");
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, W, H);
      for (const wave of waves) {
        const baseY = wave.yRatio * H;
        const amp = wave.A * H;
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
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", resize); };
  }, []);
  return <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" />;
}

const HERO_EXAMPLES = {
  benchmark: {
    label: "品牌诊断",
    title: "少儿教育品牌 · 品牌诊断",
    summary:
      "你的爆款率 9.1%，竞品 A 是 23.4%。差距不在预算，在内容公式：你的内容集中在产品介绍，竞品用「成分科普图文 + 素人 28 天实测视频」双内容配合，收藏率是你的 2.3 倍。评论区有 29 条用户主动把你当平替——这个认知正在形成。",
    modules: [
      { icon: "▦", label: "品牌内容矩阵", desc: "你的官号/UGC × 图文/视频，每格爆款率" },
      { icon: "⚔", label: "竞品营销点对比", desc: "对方在打什么卖点，你在哪里落后" },
      { icon: "💬", label: "评论区攻防点", desc: "竞品弱点 + 你的切入口" },
      { icon: "★", label: "UGC 达人名单", desc: "各品牌 Top 10，附爆款标题和互动数" },
    ],
  },
  insight: {
    label: "用户洞察",
    title: "防晒品类 · 用户需求洞察",
    summary:
      "「搓泥」出现 214 次，「SPF」只有 93 次。用户已默认防晒力够用，现在用肤感筛选产品。「油皮不搓泥」是 89 次的高频需求，目前没有任何品牌在小红书上强占位。",
    modules: [
      { icon: "◎", label: "行业话题分布", desc: "哪个方向声量高、爆款率高" },
      { icon: "◐", label: "正负面声音拆解", desc: "用户在夸什么、骂什么，分开看" },
      { icon: "◈", label: "未被占位的机会", desc: "需求成熟但还没人占的内容方向" },
      { icon: "→", label: "可执行行动建议", desc: "下一步做什么，附参考笔记" },
    ],
  },
};

const STEPS = [
  {
    num: "01",
    title: "输入品牌和竞品",
    desc: "填写你的品牌名、竞品名，选择分析深度。快速模式最快 10 分钟，标准模式约 25 分钟，深度模式约 60 分钟。",
  },
  {
    num: "02",
    title: "AI 自动采集分析",
    desc: "Redvis 抓取小红书内容，AI 完成统计、聚类、洞察。你去喝杯咖啡。",
  },
  {
    num: "03",
    title: "报告发到你邮箱",
    desc: "包含爆款规律、竞品弱点、评论需求、可执行建议，直接转发给团队或用于下周选题。",
  },
];

const PLANS = [
  {
    name: "分析快照",
    price: "¥29.9 起",
    scope: "20 篇笔记起 · 200 条评论起 · 图文/视频基础分析",
    sub: "快速验证一个方向",
    desc: "适合第一次试用，快速判断一个关键词、品牌或竞品方向值不值得继续深挖",
    highlight: false,
    items: [
      "轻量样本采集",
      "核心趋势判断",
      "竞品营销点初步提炼",
      "初步机会点",
      "邮件报告",
    ],
  },
  {
    name: "标准报告",
    price: "¥69 起",
    scope: "50 篇笔记起 · 500 条评论起 · 图文/视频完整分析",
    sub: "最受欢迎",
    desc: "适合常规竞品分析与行业洞察，拿到一份完整、可执行的报告",
    highlight: true,
    items: [
      "完整内容矩阵（爆款率对比）",
      "竞品营销点 AI 提炼",
      "评论攻防点 + 切入口",
      "UGC 达人名单（各品牌 Top 10）",
      "未被占位的内容机会",
      "邮件报告 · 优先处理",
    ],
  },
  {
    name: "深度研究",
    price: "¥169 起",
    scope: "200 篇笔记起 · 数千条评论起 · 图文/视频深度拆解",
    sub: "重点项目 / 多品牌",
    desc: "适合多品牌对比、更大范围采集，或需要更深结论的关键项目",
    highlight: false,
    items: [
      "更深采集范围",
      "多品牌横向对比",
      "完整评论需求分析",
      "UGC 达人名单（全量）",
      "可执行行动建议（全部）",
      "邮件报告 · 优先处理 · 专属支持",
    ],
  },
];

export default function HomePage() {
  const [activeExample, setActiveExample] = useState<"benchmark" | "insight">("benchmark");
  const ex = HERO_EXAMPLES[activeExample];
  return (
    <div className="min-h-screen bg-white text-[#111]">

      {/* ── Nav ── */}
      <header className="sticky top-0 z-50 border-b border-[#e5e5e5]/80 bg-white/90 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2">
            <span className="text-base font-bold tracking-tight">Redvis</span>
            <span className="rounded-md border border-[#ddd] bg-[#f8f8f8] px-1.5 py-0.5 text-[11px] text-[#888]">Beta</span>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/reports" className="hidden text-sm text-[#777] hover:text-[#111] transition-colors md:block">历史报告</Link>
            <Link href="/app" className="rounded-full bg-[#111] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#333] transition-colors">
              免费试用 →
            </Link>
          </div>
        </div>
      </header>

      {/* ── Hero ── */}
      <section className="relative overflow-hidden" style={{ minHeight: "92vh" }}>
        <div className="absolute inset-0">
          <HeroWaves />
        </div>
        <div className="relative mx-auto max-w-6xl px-6 pt-20 pb-24 md:pt-28 md:pb-32">
          <div className="grid gap-12 lg:grid-cols-[1fr_420px] lg:items-stretch xl:grid-cols-[1fr_460px]">

            {/* Left */}
            <div>
              <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/80 bg-white/60 px-4 py-2 text-sm text-[#555] backdrop-blur-sm">
                小红书内容洞察 · AI 驱动
              </div>
              <h1 className="text-[2.8rem] font-bold leading-[1.1] tracking-tight text-[#111] md:text-[3.8rem] lg:text-[4.2rem]">
                小红书上的答案<br />AI 替你找出来
              </h1>
              <p className="mt-6 max-w-xl text-[1.05rem] leading-[1.85] text-[#555]">
                输入关键词，Redvis 自动分析 50~200 篇笔记、数千条评论。不用翻帖子，不用整理表格，直接拿到可以执行的结论。
              </p>
              <div className="mt-5 grid grid-cols-1 gap-2 max-w-md sm:grid-cols-2">
                <div className="rounded-2xl border border-white/80 bg-white/60 px-4 py-3.5 backdrop-blur-sm">
                  <p className="text-xs font-semibold text-[#888] mb-1">品牌诊断</p>
                  <p className="text-sm text-[#444] leading-snug">我的品牌在小红书上做得怎么样？哪里在掉分？</p>
                </div>
                <div className="rounded-2xl border border-white/80 bg-white/60 px-4 py-3.5 backdrop-blur-sm">
                  <p className="text-xs font-semibold text-[#888] mb-1">用户洞察</p>
                  <p className="text-sm text-[#444] leading-snug">这个赛道用户真正在意什么？哪个需求还没人占？</p>
                </div>
              </div>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link href="/app" className="rounded-full bg-[#111] px-7 py-3.5 text-base font-semibold text-white hover:bg-[#333] transition-colors">
                  免费试用 →
                </Link>
                <Link href="/reports" className="rounded-full border border-[#ccc] bg-white/80 px-7 py-3.5 text-base font-semibold text-[#111] hover:bg-white backdrop-blur-sm transition-colors">
                  查看历史报告
                </Link>
              </div>
              <div className="mt-10 grid grid-cols-3 gap-4 max-w-lg">
                {[
                  { val: "200 篇", label: "单次最多分析笔记" },
                  { val: "数千条", label: "评论聚类分析" },
                  { val: "最快 10 分钟", label: "从提交到拿到报告" },
                ].map((m) => (
                  <div key={m.label} className="rounded-2xl border border-white/80 bg-white/60 px-4 py-4 backdrop-blur-md shadow-sm">
                    <div className="text-2xl font-bold tracking-tight text-[#111]">{m.val}</div>
                    <div className="mt-1.5 text-xs leading-5 text-[#666]">{m.label}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Right — report preview card */}
            <div className="hidden h-full lg:block">
              {/* Tab switcher */}
              <div className="mb-3 flex gap-2">
                {(["benchmark", "insight"] as const).map((k) => (
                  <button
                    key={k}
                    onClick={() => setActiveExample(k)}
                    className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                      activeExample === k
                        ? "bg-[#111] text-white"
                        : "border border-[#ddd] bg-white/80 text-[#666] hover:bg-white backdrop-blur-sm"
                    }`}
                  >
                    {k === "benchmark" ? "品牌诊断" : "用户洞察"}
                  </button>
                ))}
              </div>
              <div className="flex h-[calc(100%-44px)] flex-col rounded-[28px] border border-white/80 bg-white/75 p-5 shadow-2xl backdrop-blur-2xl">
                <div className="flex h-full flex-col rounded-[22px] border border-[#ebebeb] bg-white p-5 shadow-sm">
                  <div className="flex items-center justify-between pb-4 border-b border-[#f2f2f2]">
                    <div>
                      <p className="text-xs text-[#999]">分析报告</p>
                      <p className="mt-0.5 text-sm font-semibold text-[#111]">{ex.title}</p>
                    </div>
                    <span className="rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-medium text-emerald-700">已完成</span>
                  </div>
                  <div className="mt-4 rounded-xl bg-[#111] p-4 text-white">
                    <p className="text-[11px] font-medium text-white/50 mb-2">AI 核心结论</p>
                    <p className="text-sm leading-[1.75] text-white/90 line-clamp-4">{ex.summary}</p>
                  </div>
                  <div className="mt-4 flex flex-1 flex-col gap-2">
                    {ex.modules.map((m) => (
                      <div key={m.label} className="flex flex-1 items-center gap-3 rounded-xl bg-[#f8f8f8] px-4 py-3">
                        <span className="text-base w-5 text-center shrink-0 text-[#999]">{m.icon}</span>
                        <div className="min-w-0">
                          <span className="text-xs font-semibold text-[#111]">{m.label}</span>
                          <span className="text-xs text-[#999] ml-2">{m.desc}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* ── Pain Points ── */}
      <section className="bg-[#111] py-20 md:py-28">
        <div className="mx-auto max-w-6xl px-6">
          <div className="grid gap-12 md:grid-cols-2 mb-14 items-stretch">

            {/* 第一类：增长/运营/市场 */}
            <div className="flex flex-col">
              <p className="text-xs font-semibold tracking-widest text-white/30 mb-5 uppercase">品牌诊断</p>
              <p className="text-lg font-semibold text-white mb-2 leading-snug">
                你的品牌在小红书上做得怎么样，你真的知道吗？
              </p>
              <p className="text-sm text-white/40 mb-6">适合：品牌运营、增长负责人、内容团队</p>
              <div className="flex-1 space-y-3">
                {[
                  "爆款率 9%，竞品是 23%，老板问为什么，你翻了两小时帖子，说不出来",
                  "每月花 3 天做分析报告，80% 时间在复制粘贴数据，结论还是「内容质量有待提升」",
                  "跟风做了竞品同款内容，投了钱没效果，被问「你做这个的依据是什么」",
                ].map((p) => (
                  <div key={p} className="flex items-start gap-3 rounded-2xl border border-white/8 bg-white/5 px-5 py-4 min-h-[96px]">
                    <span className="mt-0.5 text-red-400 text-sm shrink-0">✕</span>
                    <span className="text-sm leading-7 text-white/55 line-through">{p}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* 第二类：品牌主/研究/咨询 */}
            <div className="flex flex-col">
              <p className="text-xs font-semibold tracking-widest text-white/30 mb-5 uppercase">用户洞察</p>
              <p className="text-lg font-semibold text-white mb-2 leading-snug">
                你想用小红书了解用户，但真实声音淹没在噪音里
              </p>
              <p className="text-sm text-white/40 mb-6">适合：品牌主、市场研究、咨询顾问</p>
              <div className="flex-1 space-y-3">
                {[
                  "刷了两天小红书，写出来的洞察报告全是「用户注重性价比」这种废话",
                  "评论区才是金矿，但 3000 条评论根本看不完，只能靠感觉总结",
                  "客户问「消费者到底怎么看我们」，你只能说「口碑还不错」，没有数据支撑",
                ].map((p) => (
                  <div key={p} className="flex items-start gap-3 rounded-2xl border border-white/8 bg-white/5 px-5 py-4 min-h-[96px]">
                    <span className="mt-0.5 text-red-400 text-sm shrink-0">✕</span>
                    <span className="text-sm leading-7 text-white/55 line-through">{p}</span>
                  </div>
                ))}
              </div>
            </div>

          </div>
          <p className="text-3xl font-bold text-white md:text-4xl">
            Redvis 把这些全部自动化。
          </p>
          <p className="mt-4 text-base text-white/50 max-w-xl">
            输入关键词，AI 替你读完所有笔记和评论，直接给结论。
          </p>
        </div>
      </section>

      {/* ── Features ── */}
      <section className="mx-auto max-w-6xl px-6 py-24 md:py-32">
        <div className="mb-14">
          <p className="text-sm font-medium text-[#888]">报告里有什么</p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">
            不只是数据，而是你<br />下周一开会能直接用的结论
          </h2>
        </div>

        {/* 品牌诊断 */}
        <div className="mb-5 flex items-center gap-3">
          <span className="text-xs font-semibold tracking-widest text-[#888] uppercase">品牌诊断报告</span>
          <div className="h-px flex-1 bg-[#ebebeb]" />
        </div>
        <div className="grid gap-5 md:grid-cols-2 mb-14 items-stretch">
          {[
            {
              num: "01",
              title: "三维内容矩阵",
              desc: "品牌 × 官号/UGC × 图文/视频，每一格都有爆款率和 AI 提炼的内容方向。一眼看出你把资源投在了哪里，哪里才是真正跑得起来的格子。",
              quote: "官号图文 11 篇，爆款率 0%。UGC 视频 22 篇，爆款率 22.7%。资源完全投反了方向。",
            },
            {
              num: "02",
              title: "竞品营销点对比",
              desc: "AI 从每个竞品的爆款内容里提炼他们在打什么卖点、用什么叙事结构，直接对比你和对方的内容策略差距。",
              quote: "竞品主打「成分科普 + 素人 28 天实测」双内容组合，你的内容集中在产品介绍，两者叙事逻辑完全不同。",
            },
            {
              num: "03",
              title: "竞品评论区攻防点",
              desc: "AI 从竞品评论区里找出用户的真实抱怨和未被满足的需求，告诉你哪里是对方的弱点，你可以从哪里切入。",
              quote: "竞品评论区高频出现「约不上课」「销售一直骚扰」，这两个痛点竞品内容从未回应，是你的切入口。",
            },
            {
              num: "04",
              title: "值得跟的 UGC 达人名单",
              desc: "按品牌分组，列出各自 Top 10 表现最好的 UGC 账号，附上他们最爆的笔记标题和互动数据，直接可以去联系合作。",
              quote: "竞品 Top UGC 达人：@普娃妈妈日记，最高单篇 2.3w 赞，内容方向「孩子从 80 分到 95 分的真实过程」。",
            },
          ].map((f) => (
            <div key={f.num} className="flex flex-col rounded-[24px] border border-[#e8e8e8] bg-white p-8 hover:shadow-lg hover:-translate-y-0.5 transition-all">
              <span className="text-xs font-semibold text-[#bbb] tracking-widest">{f.num}</span>
              <h3 className="mt-3 text-xl font-semibold text-[#111]">{f.title}</h3>
              <p className="mt-3 flex-1 text-sm leading-7 text-[#666]">{f.desc}</p>
              <div className="mt-5 rounded-xl bg-[#f7f7f7] border border-[#ececec] px-4 py-4">
                <p className="text-xs font-medium text-[#aaa] mb-2">示例输出</p>
                <p className="text-sm leading-7 text-[#444] italic">{f.quote}</p>
              </div>
            </div>
          ))}
        </div>

        {/* 用户洞察 */}
        <div className="mb-5 flex items-center gap-3">
          <span className="text-xs font-semibold tracking-widest text-[#888] uppercase">用户洞察报告</span>
          <div className="h-px flex-1 bg-[#ebebeb]" />
        </div>
        <div className="grid gap-5 md:grid-cols-2 items-stretch">
          {[
            {
              num: "05",
              title: "行业热门话题分布",
              desc: "AI 把所有笔记聚成话题，告诉你哪个方向声量最高、爆款率最高、用户互动最强，找到行业里真正在涨的内容方向。",
              quote: "「搓泥」话题 214 篇，爆款率 38%；「SPF 测评」话题 93 篇，爆款率 9%。用户已经不在卷防晒力了。",
            },
            {
              num: "06",
              title: "用户正负面声音拆解",
              desc: "把评论区的正面夸赞和负面抱怨分开聚类，告诉你用户真正喜欢什么、反复抱怨什么，而不是混在一起说「口碑还不错」。",
              quote: "正面高频词：「不搓泥」「留香持久」「油皮友好」。负面高频词：「假白」「闷痘」「价格太高」。",
            },
            {
              num: "07",
              title: "未被占位的内容机会",
              desc: "AI 主动找出那些用户需求已经成熟、但还没有品牌在小红书上强占位的方向，告诉你下一个值得布局的选题。",
              quote: "「油皮不搓泥」出现 89 次，无品牌占位。「通勤防晒 vs 户外防晒」出现 67 次，用户已开始区分场景，无内容跟进。",
            },
            {
              num: "08",
              title: "可执行的行动建议",
              desc: "不是总结，而是直接告诉你：接下来优先做什么内容、找什么类型的达人、哪些负面需要主动回应，每条建议都附参考笔记。",
              quote: "建议优先产出 3 篇「油皮实测」方向图文，参考达人 @xxx 的叙事结构，预计爆款率可从 9% 提升至 25%+。",
            },
          ].map((f) => (
            <div key={f.num} className="flex flex-col rounded-[24px] border border-[#e8e8e8] bg-white p-8 hover:shadow-lg hover:-translate-y-0.5 transition-all">
              <span className="text-xs font-semibold text-[#bbb] tracking-widest">{f.num}</span>
              <h3 className="mt-3 text-xl font-semibold text-[#111]">{f.title}</h3>
              <p className="mt-3 flex-1 text-sm leading-7 text-[#666]">{f.desc}</p>
              <div className="mt-5 rounded-xl bg-[#f7f7f7] border border-[#ececec] px-4 py-4">
                <p className="text-xs font-medium text-[#aaa] mb-2">示例输出</p>
                <p className="text-sm leading-7 text-[#444] italic">{f.quote}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ── Steps ── */}
      <section className="border-y border-[#ededed] bg-[#fafafa] py-24 md:py-32">
        <div className="mx-auto max-w-6xl px-6">
          <div className="mb-14">
            <p className="text-sm font-medium text-[#888]">使用流程</p>
            <h2 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">
              提交关键词，最快 10 分钟拿到报告
            </h2>
          </div>
          <div className="grid gap-5 md:grid-cols-3">
            {STEPS.map((s) => (
              <div key={s.num} className="rounded-[24px] border border-[#e5e5e5] bg-white p-8 shadow-sm">
                <span className="text-xs font-semibold text-[#bbb] tracking-widest">{s.num}</span>
                <h3 className="mt-4 text-xl font-semibold text-[#111]">{s.title}</h3>
                <p className="mt-3 text-sm leading-7 text-[#666]">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Pricing ── */}
      <section className="mx-auto max-w-6xl px-6 py-24 md:py-32">
        <div className="mb-14">
          <p className="text-sm font-medium text-[#888]">定价</p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">
            按分析深度定价<br />不是按账号或次数收费
          </h2>
          <p className="mt-4 max-w-2xl text-base text-[#666]">
            每份报告的价格取决于分析范围与深度。先从快照开始，再按需升级到完整报告或深度研究。
          </p>
        </div>
        <div className="grid gap-5 lg:grid-cols-3 items-stretch">
          {PLANS.map((plan) => (
            <div
              key={plan.name}
              className={`relative flex flex-col rounded-[28px] border p-8 transition-all hover:-translate-y-0.5 hover:shadow-lg ${
                plan.highlight ? "border-[#111] bg-[#111] text-white" : "border-[#e5e5e5] bg-white"
              }`}
            >
              <div className="flex items-start justify-between">
                <div>
                  <p className={`text-sm font-medium ${plan.highlight ? "text-white/60" : "text-[#888]"}`}>{plan.name}</p>
                  <p className={`text-xs mt-1 ${plan.highlight ? "text-white/40" : "text-[#bbb]"}`}>{plan.sub}</p>
                </div>
                {plan.highlight && (
                  <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-[#111]">推荐</span>
                )}
              </div>
              <div className="mt-6">
                <span className="text-4xl font-bold tracking-tight">{plan.price}</span>
                <p className={`mt-2 text-xs leading-5 ${plan.highlight ? "text-white/50" : "text-[#999]"}`}>{plan.scope}</p>
              </div>
              <p className={`mt-3 text-sm ${plan.highlight ? "text-white/60" : "text-[#777]"}`}>{plan.desc}</p>
              <div className={`my-6 h-px ${plan.highlight ? "bg-white/10" : "bg-[#f0f0f0]"}`} />
              <ul className="flex-1 space-y-3">
                {plan.items.map((item) => (
                  <li key={item} className={`flex items-start gap-3 text-sm ${plan.highlight ? "text-white/80" : "text-[#555]"}`}>
                    <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${plan.highlight ? "bg-white/15 text-white" : "bg-[#f0f0f0] text-[#111]"}`}>✓</span>
                    {item}
                  </li>
                ))}
              </ul>
              <Link
                href="/app"
                className={`mt-8 flex w-full items-center justify-center rounded-full py-3 text-sm font-semibold transition-colors ${
                  plan.highlight ? "bg-white text-[#111] hover:bg-white/90" : "bg-[#111] text-white hover:bg-[#333]"
                }`}
              >
                立即开始 →
              </Link>
            </div>
          ))}
        </div>
        <p className="mt-8 text-center text-sm text-[#999]">
          邀请制内测 · 价格按分析深度与样本范围划分
        </p>
      </section>

      {/* ── Bottom CTA ── */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <div className="rounded-[32px] bg-[#111] px-10 py-14 md:px-16 md:py-20">
          <p className="text-sm font-medium text-white/40">你的品牌在小红书上做得怎么样，你真的知道吗？</p>
          <h2 className="mt-4 text-3xl font-bold text-white md:text-5xl leading-[1.15]">
            现在免费试用<br />最快 10 分钟看到第一份报告
          </h2>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/app" className="rounded-full bg-white px-7 py-3.5 text-base font-semibold text-[#111] hover:bg-white/90 transition-colors">
              免费试用 →
            </Link>
            <Link href="/reports" className="rounded-full border border-white/20 px-7 py-3.5 text-base font-semibold text-white hover:bg-white/8 transition-colors">
              查看历史报告
            </Link>
          </div>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="border-t border-[#ededed]">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-6 py-8 text-sm text-[#888] md:flex-row md:items-center md:justify-between">
          <div>
            <span className="font-semibold text-[#111]">Redvis</span>
            <span className="ml-2">· 小红书内容洞察</span>
          </div>
          <div className="flex flex-wrap gap-5">
            <Link href="/app" className="hover:text-[#111] transition-colors">开始使用</Link>
            <Link href="/reports" className="hover:text-[#111] transition-colors">历史报告</Link>
          </div>
        </div>
      </footer>

    </div>
  );
}
