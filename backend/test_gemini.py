import asyncio
import sys, os
sys.path.append(os.path.dirname(__file__))

from db import supabase
from gemini_analyzer import analyze_notes, analyze_comments, generate_report

def test():
    # 从数据库取已采集的笔记
    notes = supabase.table("notes").select("*").limit(5).execute().data
    print(f"笔记数量: {len(notes)}")

    print("\n=== 测试笔记分析 ===")
    notes_analysis = analyze_notes(
        notes,
        brand_keywords=["英语学习"],
        competitor_keywords=[]
    )
    import json
    print(json.dumps(notes_analysis, ensure_ascii=False, indent=2)[:1000])

    print("\n=== 测试评论分析 ===")
    comments = supabase.table("comments").select("*").limit(20).execute().data
    if comments:
        comment_analysis = analyze_comments(comments, notes[0]["title"])
        print(json.dumps(comment_analysis, ensure_ascii=False, indent=2))

    print("\n=== 测试报告生成 ===")
    task = {
        "brand_keywords": ["英语学习"],
        "competitor_keywords": []
    }
    report = generate_report(task, notes_analysis, [comment_analysis] if comments else [])
    print(json.dumps(report, ensure_ascii=False, indent=2)[:1000])
    print("\n成功！")

test()
