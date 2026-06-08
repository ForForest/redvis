import httpx
import os
import json
import urllib.request
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

PROXY = os.getenv("PROXY", "")
GEMINI_PROXY = os.getenv("GEMINI_PROXY_URL", "")
MODEL = "gemini-3.1-pro-preview"


def _get_http_client():
    kwargs = {"timeout": 60, "verify": False}
    if PROXY:
        kwargs["proxy"] = PROXY
    return httpx.Client(**kwargs)


def _call_gemini(prompt: str) -> dict:
    payload = json.dumps({"model": MODEL, "prompt": prompt}).encode()
    req = urllib.request.Request(
        GEMINI_PROXY, data=payload,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    text = data.get("text", "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


async def analyze_video(video_url: str, note_title: str, note_desc: str) -> dict:
    """通过文字 prompt 分析视频笔记内容"""
    try:
        prompt = f"""你是小红书内容分析专家。根据以下视频笔记信息，分析内容特征：

标题：{note_title}
描述：{note_desc}

请返回 JSON（只返回 JSON，不要其他文字）：
{{
  "content_style": "内容风格（如：干货教程/生活分享/产品测评/剧情/vlog等）",
  "presenter_style": "讲述风格（如：专业讲解/轻松聊天/字幕展示等）",
  "hook": "开头可能的吸引点（根据标题推断）",
  "call_to_action": "是否可能有引导行动（关注/购买/评论等）",
  "target_audience": "目标受众",
  "marketing_insights": "营销洞察"
}}"""
        return _call_gemini(prompt)
    except Exception as e:
        return {"error": str(e)}


def analyze_image(image_url: str, note_title: str) -> dict:
    """分析封面图内容"""
    try:
        with _get_http_client() as http:
            resp = http.get(image_url, headers={"Referer": "https://www.xiaohongshu.com"})
            resp.raise_for_status()
            import base64
            img_b64 = base64.b64encode(resp.content).decode()

        prompt = f"""分析这张小红书笔记封面图（base64: {img_b64[:100]}...），���记标题是「{note_title}」。

请返回 JSON（只返回 JSON，不要其他文字）：
{{
  "visual_style": "视觉风格（如：简洁白底/手写笔记/真人出镜/产品展示等）",
  "color_scheme": "主色调",
  "text_overlay": "图片上的文字内容（如有）",
  "appeal_factors": ["吸引力因素1", "吸引力因素2"],
  "target_audience_hint": "从视觉判断的目标受众"
}}"""
        return _call_gemini(prompt)
    except Exception as e:
        return {"error": str(e)}
