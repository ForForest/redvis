import asyncio
import sys
import os
sys.path.append(os.path.dirname(__file__))

from db import create_task, get_task
from collect import collect_for_task

async def test():
    print("=== 创建测试任务 ===")
    task = create_task(
        email="test@test.com",
        brand_keywords=["英语学习"],
        competitor_keywords=[],
        sample_size=3
    )
    task_id = task["id"]
    print(f"任务ID: {task_id}")

    print("\n=== 开始采集 ===")
    notes, comments = await collect_for_task(
        task_id=task_id,
        keywords=["英语学习"],
        keyword_type="brand",
        brand_keywords=["英语学习"],
        competitor_keywords=[],
        sample_size=3
    )
    print(f"\n采集完成: {notes}篇笔记, {comments}条评论")

    print("\n=== 验证数据库 ===")
    task = get_task(task_id)
    print(f"任务状态: {task['status']}")
    print(f"进度: {task['progress']}")

asyncio.run(test())
