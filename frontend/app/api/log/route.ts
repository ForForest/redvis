import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";

const adminSupabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { event, source = "frontend", level = "info", email, task_id, message, meta } = body;
    if (!event) return NextResponse.json({ ok: false }, { status: 400 });

    await adminSupabase.from("logs").insert({
      source,
      event,
      level,
      email: email || null,
      task_id: task_id || null,
      message: message || null,
      meta: meta || {},
    });
    return NextResponse.json({ ok: true });
  } catch (err) {
    // 静默失败，不影响用户
    console.error("[log api]", err);
    return NextResponse.json({ ok: false }, { status: 500 });
  }
}
