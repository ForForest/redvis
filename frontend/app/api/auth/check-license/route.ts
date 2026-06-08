import { NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";
import { createClient as createServerSupabase } from "@/app/lib/supabase-server";

const adminSupabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function GET() {
  const supabase = await createServerSupabase();
  const { data: { user }, error } = await supabase.auth.getUser();

  if (error || !user?.email) {
    return NextResponse.json({ error: "未登录" }, { status: 401 });
  }

  // 首次登录自动创建免费额度（3次），已存在则直接读
  const { data: quota, error: upsertErr } = await adminSupabase
    .from("user_quotas")
    .upsert({ email: user.email, quota: 3, used: 0 }, {
      onConflict: "email",
      ignoreDuplicates: true,
    })
    .select()
    .single();

  if (upsertErr || !quota) {
    // upsert 返回空时说明记录已存在，重新 select
    const { data: existing } = await adminSupabase
      .from("user_quotas")
      .select("*")
      .eq("email", user.email)
      .single();

    if (!existing) {
      return NextResponse.json({ error: "无法获取额度信息" }, { status: 500 });
    }

    return NextResponse.json({
      email: user.email,
      quota: existing.quota,
      used: existing.used,
    });
  }

  return NextResponse.json({
    email: user.email,
    quota: quota.quota,
    used: quota.used,
  });
}
