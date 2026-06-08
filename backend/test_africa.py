import asyncio
import sys
import os
sys.path.append(os.path.dirname(__file__))

from db import create_task, supabase
from collect import collect_for_task

KEYWORD = "Africa Celebrity"
SAMPLE_SIZE = 150

async def test():
    print("=== 创建测试任务 ===")
    task = create_task(
        email="test@test.com",
        brand_keywords=[KEYWORD],
        competitor_keywords=[],
        sample_size=SAMPLE_SIZE,
    )
    task_id = task["id"]
    print(f"任务ID: {task_id}")

    print(f"\n=== 开始采集（sample_size={SAMPLE_SIZE}）===")
    notes, comments = await collect_for_task(
        task_id=task_id,
        keywords=[KEYWORD],
        keyword_type="brand",
        brand_keywords=[KEYWORD],
        competitor_keywords=[],
        sample_size=SAMPLE_SIZE,
    )
    print(f"\n采集完成: {notes}篇笔记, {comments}条评论")

    print("\n=== 从数据库读取笔记（发布时间倒序）===")
    # 查 task_notes 拿 note_id 列表
    tn = supabase.table("task_notes").select("note_id").eq("task_id", task_id).execute()
    note_ids = [r["note_id"] for r in tn.data]
    print(f"task_notes 关联笔记数: {len(note_ids)}")

    if not note_ids:
        print("没有关联笔记，退出")
        return

    # 分批查 notes（Supabase in 限制 100 个）
    all_notes = []
    batch_size = 100
    for i in range(0, len(note_ids), batch_size):
        batch = note_ids[i:i+batch_size]
        res = supabase.table("notes").select(
            "id, title, description, published_at, liked_count, collected_count, comment_count, author_nickname, note_type"
        ).in_("id", batch).execute()
        all_notes.extend(res.data)

    # 发布时间倒序
    all_notes.sort(key=lambda n: n.get("published_at") or "", reverse=True)

    print(f"实际查到笔记数: {len(all_notes)}")
    print(f"\n{'#':<4} {'发布时间':<22} {'点赞':<6} {'标题'}")
    print("-" * 80)
    for i, n in enumerate(all_notes[:30], 1):
        pub = (n.get("published_at") or "")[:16]
        liked = n.get("liked_count", 0)
        title = (n.get("title") or n.get("description") or "")[:40]
        print(f"{i:<4} {pub:<22} {liked:<6} {title}")

    if len(all_notes) > 30:
        print(f"... 共 {len(all_notes)} 篇，只显示前30篇")

asyncio.run(test())
