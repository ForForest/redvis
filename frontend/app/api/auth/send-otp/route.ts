import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";

const adminSupabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function POST(req: NextRequest) {
  try {
    const { email } = await req.json();
    if (!email) return NextResponse.json({ error: "请输入邮箱" }, { status: 400 });

    // 用 Admin API 生成 OTP
    const { data, error } = await adminSupabase.auth.admin.generateLink({
      type: "magiclink",
      email,
    });

    if (error) throw error;

    const otp = data.properties?.email_otp;
    if (!otp) throw new Error("无法生成验证码");

    // 通过香港服务器发邮件（绕过 163 对美国 IP 的封锁）
    const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8787";
    const emailRes = await fetch(`${backendUrl}/send-email`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        to: email,
        subject: "【Redvis】你的登录验证码",
        html: `
<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 480px; margin: 0 auto; padding: 40px 24px; color: #111;">
  <h2 style="font-size: 18px; font-weight: 700; margin-bottom: 8px;">Redvis 登录验证码</h2>
  <p style="color: #555; margin-bottom: 24px;">你的一次性验证码是：</p>
  <p style="font-size: 36px; font-weight: 800; letter-spacing: 10px; color: #111; margin: 24px 0; font-family: monospace;">${otp}</p>
  <p style="color: #999; font-size: 13px;">验证码 10 分钟内有效，请勿分享给他人。</p>
</div>`,
      }),
    });
    if (!emailRes.ok) {
      const err = await emailRes.json().catch(() => ({}));
      throw new Error(err.error || "邮件发送失败");
    }

    return NextResponse.json({ ok: true });
  } catch (err: unknown) {
    console.error("send-otp error:", err);
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "发送失败" },
      { status: 500 }
    );
  }
}
