"use client";

import { useEffect, use } from "react";
import { useRouter } from "next/navigation";

export default function SharePage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const router = useRouter();

  useEffect(() => {
    fetch(`/api/reports/share/${token}`)
      .then(r => r.json())
      .then(data => {
        if (data.task_id) {
          router.replace(`/reports/${data.task_id}`);
        }
      })
      .catch(() => {});
  }, [token, router]);

  return (
    <div className="min-h-screen flex items-center justify-center text-sm text-[#999]">
      正在加载报告...
    </div>
  );
}
