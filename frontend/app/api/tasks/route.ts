import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";
import { createClient as createServerSupabase } from "@/app/lib/supabase-server";

const adminSupabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function GET() {
  try {
    const supabase = await createServerSupabase();
    const { data: { user }, error: authError } = await supabase.auth.getUser();
    if (authError || !user?.email) {
      return NextResponse.json({ error: "未登录" }, { status: 401 });
    }
    const { data, error } = await adminSupabase
      .from("analysis_tasks")
      .select("id, status, task_type, brand_keywords, competitor_keywords, created_at, completed_at, progress")
      .eq("email", user.email)
      .order("created_at", { ascending: false })
      .limit(20);
    if (error) throw error;
    return NextResponse.json(data || []);
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}

async function writeLog(params: {
  event: string; level?: string; email?: string;
  task_id?: string; message?: string; meta?: Record<string, unknown>;
}) {
  try {
    await adminSupabase.from("logs").insert({
      source: "frontend",
      event: params.event,
      level: params.level || "info",
      email: params.email || null,
      task_id: params.task_id || null,
      message: params.message || null,
      meta: params.meta || {},
    });
  } catch { /* 静默，不影响主流程 */ }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { brand_keywords, competitor_keywords, industry_keywords, sample_size = 5, official_sample_size = 30, custom_requirements, negative_keywords, official_account_urls, official_accounts, time_range_days = 30, time_range_days_list, depth_key, comment_limit, task_type = "benchmark" } = body;

    const isDev = body.dev === true;
    let email: string;

    if (isDev) {
      email = "dev@redvis.test";
    } else {
      const supabase = await createServerSupabase();
      const { data: { user }, error: authError } = await supabase.auth.getUser();
      if (authError || !user?.email) {
        await writeLog({ event: "auth_fail", level: "warn", message: "未登录尝试提交任务", meta: { path: "/api/tasks" } });
        return NextResponse.json({ error: "未登录" }, { status: 401 });
      }
      email = user.email;
    }

    if (!brand_keywords?.length) {
      return NextResponse.json({ error: "品牌关键词不能为空" }, { status: 400 });
    }

    // 次数校验（dev 模式跳过）
    if (!isDev) {
      const { data: quota } = await adminSupabase
        .from("user_quotas")
        .select("quota, used")
        .eq("email", email)
        .single();

      if (!quota) {
        await writeLog({ event: "quota_exceeded", level: "warn", email, message: "user_quotas 找不到记录" });
        return NextResponse.json({ error: "请先登录以获取免费次数" }, { status: 403 });
      }
      if (quota.used >= quota.quota) {
        await writeLog({ event: "quota_exceeded", level: "warn", email, message: `次数用完 used=${quota.used} quota=${quota.quota}` });
        return NextResponse.json({ error: "次数已用完，请激活激活码获取更多次数" }, { status: 403 });
      }

      // 扣减次数
      await adminSupabase
        .from("user_quotas")
        .update({ used: quota.used + 1 })
        .eq("email", email);
    }

    // monitor 类型固定 sample_size=50（后端也会强制，这里前端也保持一致）
    const effectiveSampleSize = task_type === "monitor" ? 50 : (isDev ? 2 : sample_size);

    // 创建任务
    const { data: task, error } = await adminSupabase
      .from("analysis_tasks")
      .insert({
        email,
        brand_keywords,
        competitor_keywords: task_type === "growth" ? [] : (competitor_keywords || []),
        industry_keywords: industry_keywords || [],
        sample_size: effectiveSampleSize,
        official_sample_size: isDev ? 2 : official_sample_size,
        status: "pending",
        progress: { steps: [], counts: {} },
        custom_requirements: custom_requirements || null,
        negative_keywords: negative_keywords || null,
        official_account_urls: official_account_urls || null,
        official_accounts: official_accounts || null,
        time_range_days: isDev ? 30 : (time_range_days || 30),
        time_range_days_list: Array.isArray(time_range_days_list) && time_range_days_list.length ? time_range_days_list : [isDev ? 30 : (time_range_days || 30)],
        depth_key: depth_key || "standard",
        comment_limit: isDev ? 20 : (comment_limit || 500),
        task_type,
      })
      .select()
      .single();

    if (error) throw new Error(error.message || JSON.stringify(error));

    await writeLog({
      event: "task_submit", email, task_id: task.id,
      message: `任务提交成功 brand=${brand_keywords?.[0]} type=${task_type}`,
      meta: { task_type, brand_keywords, competitor_keywords, industry_keywords, sample_size: effectiveSampleSize, depth_key, comment_limit, time_range_days_list },
    });

    const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || process.env.BACKEND_URL || "http://127.0.0.1:8787";
    fetch(`${backendUrl}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: task.id }),
    }).catch(() => {});

    return NextResponse.json({ task_id: task.id });
  } catch (err: unknown) {
    console.error("Create task error:", err);
    const msg = err instanceof Error ? err.message : String(err);
    await writeLog({ event: "task_submit_error", level: "error", message: msg, meta: { body: {} } });
    return NextResponse.json(
      { error: msg },
      { status: 500 }
    );
  }
}
