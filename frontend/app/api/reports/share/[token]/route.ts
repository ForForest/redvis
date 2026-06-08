import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.SUPABASE_SERVICE_KEY!
);

export async function GET(
  _req: NextRequest,
  { params }: { params: Promise<{ token: string }> }
) {
  const { token } = await params;
  const { data, error } = await supabase
    .from("reports")
    .select("*")
    .eq("share_token", token)
    .single();

  if (error || !data) {
    return NextResponse.json({ error: "链接无效或已过期" }, { status: 404 });
  }

  return NextResponse.json(data);
}
