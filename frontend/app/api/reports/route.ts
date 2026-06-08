import { NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";
import { createClient as createServerSupabase } from "@/app/lib/supabase-server";

const adminSupabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function GET() {
  const supabase = await createServerSupabase();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user?.email) return NextResponse.json({ error: "未登录" }, { status: 401 });

  const { data } = await adminSupabase
    .from("analysis_tasks")
    .select("id, brand_keywords, competitor_keywords, status, created_at, completed_at")
    .eq("email", user.email)
    .eq("status", "completed")
    .order("created_at", { ascending: false })
    .limit(20);

  return NextResponse.json(data || []);
}
