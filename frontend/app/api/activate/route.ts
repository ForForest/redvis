import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";
import { createClient as createServerSupabase } from "@/app/lib/supabase-server";

const adminSupabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function POST(req: NextRequest) {
  try {
    const { code } = await req.json();
    if (!code) return NextResponse.json({ error: "请输入激活码" }, { status: 400 });

    // 从 session 取邮箱
    const supabase = await createServerSupabase();
    const { data: { user }, error: authErr } = await supabase.auth.getUser();
    if (authErr || !user?.email) {
      return NextResponse.json({ error: "未登录" }, { status: 401 });
    }
    const email = user.email;

    // 查激活码
    const { data: license, error: licErr } = await adminSupabase
      .from("licenses")
      .select("*")
      .eq("code", code.trim().toUpperCase())
      .single();

    if (licErr || !license) {
      return NextResponse.json({ error: "激活码无效" }, { status: 400 });
    }
    if (new Date(license.expires_at) < new Date()) {
      return NextResponse.json({ error: "激活码已过期" }, { status: 400 });
    }

    // 检查该激活码是否已被此邮箱使用过
    const { count } = await adminSupabase
      .from("license_activations")
      .select("*", { count: "exact", head: true })
      .eq("code", license.code)
      .eq("email", email);

    if ((count ?? 0) > 0) {
      return NextResponse.json({ error: "你已激活过该激活码" }, { status: 400 });
    }

    // 检查激活码总激活次数
    if (license.activation_count >= license.max_activations) {
      return NextResponse.json({ error: "该激活码已达到最大激活次数" }, { status: 400 });
    }

    // 记录激活
    await adminSupabase.from("license_activations").insert({ code: license.code, email });

    // 更新激活码已用次数
    await adminSupabase
      .from("licenses")
      .update({ activation_count: license.activation_count + 1 })
      .eq("code", license.code);

    // 给用户加次数（叠加），不存在则先创建
    const { data: existingQuota } = await adminSupabase
      .from("user_quotas")
      .select("quota, used")
      .eq("email", email)
      .single();

    if (existingQuota) {
      await adminSupabase
        .from("user_quotas")
        .update({ quota: existingQuota.quota + license.quota })
        .eq("email", email);
    } else {
      await adminSupabase
        .from("user_quotas")
        .insert({ email, quota: 3 + license.quota, used: 0 });
    }

    return NextResponse.json({ ok: true, added: license.quota });
  } catch (err: unknown) {
    console.error("activate error:", err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "激活失败" },
      { status: 500 }
    );
  }
}
