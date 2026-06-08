import asyncio
import json
import sys
import os
sys.path.append(os.path.dirname(__file__))
from tikhub import search_notes, get_note_detail, get_note_comments

async def test():
    print("=== 测试搜索 ===")
    notes = await search_notes("英语学习", page=1)
    print(f"搜索结果数量: {len(notes)}")
    if notes:
        first = notes[0]
        print(f"第一条笔记: {json.dumps(first, ensure_ascii=False, indent=2)[:500]}")

        note_id = first.get("note_id") or first.get("id")
        print(f"note_id: {note_id}")
        print(f"所有字段: {list(first.keys())}")
        if note_id:
            print(f"\n=== 测试笔记详情 (id: {note_id}) ===")
            detail = await get_note_detail(note_id)
            print(json.dumps(detail, ensure_ascii=False, indent=2)[:500])

            print(f"\n=== 测试评论 ===")
            comments = await get_note_comments(note_id)
            print(f"评论数量: {len(comments)}")
            if comments:
                print(json.dumps(comments[0], ensure_ascii=False, indent=2)[:300])

asyncio.run(test())
