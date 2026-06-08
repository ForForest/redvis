import asyncio
import sys, os
sys.path.append(os.path.dirname(__file__))

from db import supabase
from media_analyzer import analyze_image, analyze_video
import json

async def test():
    notes = supabase.table("notes").select("*").limit(3).execute().data

    print("=== 测试图片分析 ===")
    for note in notes:
        if note.get("cover_url"):
            print(f"\n笔记: {note['title'][:30]}")
            result = analyze_image(note["cover_url"], note["title"])
            print(json.dumps(result, ensure_ascii=False, indent=2))
            break

    print("\n=== 测试视频分析 ===")
    video_notes = supabase.table("notes").select("*").eq("note_type", "video").not_.is_("video_url", "null").limit(1).execute().data
    if video_notes:
        note = video_notes[0]
        print(f"视频笔记: {note['title'][:30]}")
        result = await analyze_video(note["video_url"], note["title"], note["description"] or "")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("数据库里没有视频笔记，跳过")

asyncio.run(test())
