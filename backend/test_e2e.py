import asyncio
import sys, os
sys.path.append(os.path.dirname(__file__))

from db import create_task, get_task, get_report
from task_runner import run_task

async def test():
    print("=== 创建任务 ===")
    task = create_task(
        email="test@test.com",
        brand_keywords=["英语学习"],
        competitor_keywords=["英语口语"],
        sample_size=3
    )
    task_id = task["id"]
    print(f"任务ID: {task_id}")

    print("\n=== 运行任务 ===")
    await run_task(task_id)

    print("\n=== 验证结果 ===")
    task = get_task(task_id)
    print(f"状态: {task['status']}")
    print(f"进度步骤: {[s['message'] for s in task['progress']['steps']]}")

    report = get_report(task_id)
    if report:
        import json
        print(f"\n报告摘要: {report['content']['report']['executive_summary'][:200]}")
        print("\n成功！")
    else:
        print("报告未生成")

asyncio.run(test())
