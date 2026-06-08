import os
import json
import re
import jieba
import jieba.analyse
from collections import Counter
import urllib.request
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

MODEL = "gemini-3.1-pro-preview"
GEMINI_PROXY = os.getenv("GEMINI_PROXY_URL", "")

CLAUDE_BASE_URL = os.getenv("ANTHROPIC_BASE_URL", "https://hongmacc.com/api")
CLAUDE_API_KEY = os.getenv("ANTHROPIC_AUTH_TOKEN", "sk-hongmacc-b96106d4fa9349eeb2d743d540b8310a")
CLAUDE_MODEL = "claude-sonnet-4-6"


def _claude(prompt: str, retries: int = 3) -> str:
    """fallback 到 Gemini 直连（Claude 代理已下线），返回纯 JSON 文本"""
    import time
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={api_key}"
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=body,
                                         headers={"Content-Type": "application/json"},
                                         method="POST")
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read())
            cand = (data.get("candidates") or [{}])[0]
            parts = (cand.get("content") or {}).get("parts") or [{}]
            text = (parts[0].get("text", "") or "").strip()
            if text.startswith("```"):
                text = re.sub(r"^```[a-z]*\n?", "", text)
                text = re.sub(r"\n?```$", "", text).strip()
            if text:
                return text
            print(f"[claude->gemini] empty response, retry {attempt+1}/{retries}")
        except Exception as e:
            print(f"[claude->gemini] error on attempt {attempt+1}/{retries}: {e}")
            if attempt == retries - 1:
                raise
        time.sleep(2)
    return ""


def _safe_json_loads(text: str) -> dict:
    """尝试解析 JSON，若失败则清理控制字符后重试"""
    try:
        return json.loads(text)
    except Exception:
        pass
    # 清理：把 JSON 字符串值内的字面换行/制表符替换为空格
    # 思路：逐字符扫描，在字符串内时把 \n \r \t 替换为空格
    cleaned = []
    in_string = False
    escape_next = False
    for ch in text:
        if escape_next:
            cleaned.append(ch)
            escape_next = False
        elif ch == '\\' and in_string:
            cleaned.append(ch)
            escape_next = True
        elif ch == '"':
            in_string = not in_string
            cleaned.append(ch)
        elif in_string and ch in ('\n', '\r', '\t', '\x00'):
            cleaned.append(' ')
        else:
            cleaned.append(ch)
    return json.loads(''.join(cleaned))

# 爆款基准线
VIRAL_THRESHOLD_UGC = 100      # 达人笔记点赞≥100算爆款
VIRAL_THRESHOLD_OFFICIAL = 30  # 官号笔记点赞≥30算爆款

# 停用词
STOPWORDS = set([
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个",
    "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好",
    "自己", "这", "那", "们", "来", "他", "她", "它", "我们", "你们", "他们",
    "啊", "呢", "吗", "哦", "嗯", "哈", "呀", "哇", "吧", "嘛", "哎",
    "但", "但是", "所以", "因为", "如果", "这个", "那个", "还是", "已经", "可以",
    "什么", "怎么", "为什么", "多少", "哪里", "谁", "这样", "那样",
])

# Duolingo 财报风格写作规范（注入所有 AI prompt）
WRITING_STYLE = """【写作风格：数据驱动，直接有力】
- 数据先行：每句话以具体数字开头，如「达人视频爆款率67%，是品牌自身的2倍」
- 自信直接：不用「可能」「或许」「似乎」「一定程度上」「不难发现」
- 短句为主：每句不超过25字，一个句号一个观点
- 洞察优于描述：不说「达人视频爆款率高」，说「达人视频是当前最高效的内容形式，因为…」
- 坦诚面对弱点：不回避负面数据，直接说「官号图文爆款率仅5%，远低于行业均值」
- 商业影响导向：每个发现都要说「这意味着…」或「这说明…」
- 禁止使用：值得注意、不难发现、可以看出、显而易见、综合来看、整体而言、表现突出、有所不足、押注、阵地、截流、低配"""


def _json(text: str) -> dict | list:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    match = re.search(r'(\{[\s\S]*\}|\[[\s\S]*\])', text)
    if match:
        return json.loads(match.group())
    return json.loads(text)


def _gemini(prompt: str, retries: int = 3) -> dict | list:
    import time
    if GEMINI_PROXY:
        for attempt in range(retries):
            try:
                payload = json.dumps({"model": MODEL, "prompt": prompt}).encode()
                req = urllib.request.Request(
                    GEMINI_PROXY,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=90) as resp:
                    data = json.loads(resp.read())
                result = _json(data["text"])
                if result:
                    return result
                print(f"[ai] empty response, retry {attempt+1}/{retries}")
            except Exception as e:
                print(f"[ai] error on attempt {attempt+1}/{retries}: {e}")
                if attempt == retries - 1:
                    raise
            time.sleep(2)
        return {}

    # Direct Google AI Studio fallback when no proxy configured
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return {}
    model_id = MODEL  # gemini-3.1-pro-preview
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=body,
                                         headers={"Content-Type": "application/json"},
                                         method="POST")
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read())
            cand = (data.get("candidates") or [{}])[0]
            parts = (cand.get("content") or {}).get("parts") or [{}]
            text = parts[0].get("text", "")
            result = _json(text)
            if result:
                return result
            print(f"[ai-direct] empty response, retry {attempt+1}/{retries}")
        except Exception as e:
            print(f"[ai-direct] error on attempt {attempt+1}/{retries}: {e}")
            if attempt == retries - 1:
                raise
        time.sleep(2)
    return {}


# ── 硬统计 ────────────────────────────────────────────────────────────────────

def _note_summary(n: dict, meta: dict) -> dict:
    return {
        "id": n["id"],
        "title": n.get("title", ""),
        "author_id": n.get("author_id", ""),
        "author_nickname": n.get("author_nickname", ""),
        "author_type": meta.get("author_type", "ugc"),
        "keyword_type": meta.get("keyword_type", "brand"),
        "brand": meta.get("brand", ""),
        "note_type": n.get("note_type", "normal"),
        "liked_count": n.get("liked_count", 0),
        "collected_count": n.get("collected_count", 0),
        "comment_count": n.get("comment_count", 0),
        "share_count": n.get("share_count", 0),
        "description": (n.get("description") or "")[:200],
        "tags": n.get("tags", []),
        "cover_url": n.get("cover_url", ""),
        "published_at": n.get("published_at", ""),
    }


def _is_viral(note: dict, author_type: str = "ugc", note_type: str = "normal") -> bool:
    """
    爆款定义（按业务场景）：
    - 官号图文：点赞 > 10
    - 达人视频：点赞 > 100
    - 达人图文：点赞 > 20
    """
    liked = note.get("liked_count", 0)

    if author_type == "official":
        # 官号图文
        return liked > 10
    else:
        # 达人
        if note_type == "video":
            return liked > 100
        else:
            # 图文
            return liked > 20


def _viral_threshold_relative(notes: list[dict]) -> float:
    """基于当次数据分布，取前20%的score作为爆款门槛（相对标准）"""
    if not notes:
        return 200
    scores = sorted([
        n.get("liked_count", 0) * 1 +
        n.get("collected_count", 0) * 2 +
        n.get("comment_count", 0) * 1.5 +
        n.get("share_count", 0) * 3
        for n in notes
    ], reverse=True)
    idx = max(0, int(len(scores) * 0.2) - 1)
    return max(scores[idx], 200)  # 不低于绝对最低门槛200


def _dim_stats(notes: list[dict], meta_map: dict, viral_threshold: float = 200) -> dict:
    """计算一组笔记的统计数据"""
    if not notes:
        return {"count": 0, "viral_rate": 0, "viral_count": 0, "note_ids": [], "top_keywords": []}
    viral_count = sum(1 for n in notes if _is_viral(
        n,
        author_type=meta_map.get(n["id"], {}).get("author_type", "ugc"),
        note_type=n.get("note_type", "normal")
    ))
    return {
        "count": len(notes),
        "viral_rate": round(viral_count / len(notes) * 100, 1),
        "viral_count": viral_count,
        "note_ids": [n["id"] for n in notes],
        "top_keywords": [],  # 由 ai_matrix_keywords 批量填充
    }


def ai_matrix_keywords(matrix: dict, notes_map: dict, all_brands: list) -> dict:
    """批量 AI 分析各品牌各维度的营销方向，一次调用返回所有格子"""
    DIMS = ["official_image", "official_video", "ugc_image", "ugc_video"]
    DIM_LABEL = {"official_image": "官号图文", "official_video": "官号视频",
                 "ugc_image": "达人图文", "ugc_video": "达人视频"}

    # 构建输入：每个格子的笔记内容
    cells_input = {}
    for b in all_brands:
        for dim in DIMS:
            note_ids = matrix.get(b, {}).get(dim, {}).get("note_ids", [])
            if not note_ids:
                continue
            # 爆款笔记优先，最多取 20 篇（避免 prompt 过大超时）
            viral_ids = [nid for nid in note_ids if notes_map.get(nid, {}).get("_is_viral")]
            non_viral = [nid for nid in note_ids if nid not in set(viral_ids)]
            non_viral.sort(key=lambda nid: int(notes_map.get(nid, {}).get("liked_count") or 0), reverse=True)
            source_ids = (viral_ids + non_viral)[:20]
            contents = []
            for nid in source_ids:
                n = notes_map.get(nid, {})
                title = n.get("title", "").strip()
                desc = (n.get("description", "") or "").strip()
                tags = " ".join(n.get("tags", []))
                text = " | ".join(filter(None, [title, desc, tags]))
                if text:
                    contents.append(text)
            if contents:
                cells_input[f"{b}::{dim}"] = contents

    if not cells_input:
        return {}

    prompt = f"""你是小红书内容策略分析师。以下是各品牌各维度笔记的标题、正文和标签原文，请总结每个格子的核心内容方向。

【严格要求】
- 只能基于原文内容总结，不能编造原文里没有的词或概念
- 总结的是「这批笔记在讲什么」，用大白话说清楚
- 每条5-10字，说清楚人群+痛点或场景，不要用「方向」「打法」「赛道」这类词
- 好的示例：「妈妈给孩子选数学课」「孩子不爱学习怎么办」「对比几个课程哪个好」「真实上课效果分享」
- 差的示例：「素人真实测评」「竞品对比打差异」「职场妈妈省心神器」（这些是编造的，不是原文有的）
- 每个格子返回3-5条，笔记少的格子返回1-2条即可

【笔记原文数据】
{json.dumps(cells_input, ensure_ascii=False)}

只返回 JSON，格式：
{{
  "品牌名::维度key": ["内容方向1", "内容方向2", "内容方向3"],
  ...
}}
维度key固定为：official_image / official_video / ugc_image / ugc_video"""

    try:
        result = json.loads(_claude(prompt))
        if not isinstance(result, dict):
            return {}
        # 回填到 matrix
        for key, keywords in result.items():
            if "::" not in key:
                continue
            b, dim = key.split("::", 1)
            if b in matrix and dim in matrix[b]:
                matrix[b][dim]["top_keywords"] = keywords if isinstance(keywords, list) else []
        return matrix
    except Exception as e:
        print(f"[ai] matrix keywords error: {e}")
        return matrix


def ai_topic_stats(notes: list[dict], brand: str, competitor_keywords: list) -> dict:
    """Monitor 模式专用：AI 对所有笔记做话题聚类，返回话题 → {count, note_ids, brands, avg_liked, sample_titles}"""
    if not notes:
        return {}

    all_brands = [brand] + list(competitor_keywords)

    # 构建输入：每篇笔记的 id + 标题 + 描述 + 标签 + 品牌
    notes_input = []
    for n in notes:
        text = " | ".join(filter(None, [
            n.get("title", ""),
            (n.get("description", "") or "")[:100],
            " ".join(n.get("tags", [])),
        ]))
        if text.strip():
            notes_input.append({
                "id": n["id"],
                "brand": n.get("brand", brand),
                "text": text,
                "liked": n.get("liked_count", 0),
            })

    if not notes_input:
        return {}

    prompt = (
        f"你是旅游口碑分析师。品牌：「{brand}」，竞品：{competitor_keywords}。\n\n"
        "以下是小红书笔记列表，请把它们归类到话题（topic）。\n\n"
        "【话题定义规则】\n"
        "- 话题是用户真实讨论的内容主题，如「向导评价」「行程攻略」「价格咨询」「避雷投诉」「动物迁徙」\n"
        "- 每个话题用4-8字概括，直接说清楚讨论的是什么\n"
        "- 话题数量：5-12个，不要太细也不要太粗\n"
        "- 一篇笔记可以属于多个话题\n"
        "- 不要用���内容」「分享」「推荐」这类无意义的词\n\n"
        "【笔记数据】\n"
        f"{json.dumps(notes_input, ensure_ascii=False)}\n\n"
        "只返回 JSON：\n"
        "{\n"
        '  "topics": [\n'
        '    {\n'
        '      "topic": "话题名称",\n'
        '      "note_ids": ["笔记id列表"]\n'
        '    }\n'
        '  ]\n'
        "}"   )

    try:
        result = json.loads(_claude(prompt))
        topics_raw = result.get("topics", [])
    except Exception as e:
        print(f"[ai] topic stats error: {e}")
        return {}

    # 构建 notes_map 用于补充统计
    notes_map = {n["id"]: n for n in notes}

    topic_stats = {}
    for t in topics_raw:
        topic_name = t.get("topic", "")
        note_ids = [nid for nid in t.get("note_ids", []) if nid in notes_map]
        if not topic_name or not note_ids:
            continue
        topic_notes = [notes_map[nid] for nid in note_ids]
        brands_in_topic = list({n.get("brand", brand) for n in topic_notes})
        avg_liked = round(sum(n.get("liked_count", 0) for n in topic_notes) / len(topic_notes), 1)
        sample_titles = [n.get("title", "") for n in sorted(topic_notes, key=lambda x: x.get("liked_count", 0), reverse=True) if n.get("title")][:3]
        viral_count = sum(1 for n in topic_notes if _is_viral(n, n.get("author_type", "ugc"), n.get("note_type", "normal")))
        viral_rate = round(viral_count / len(topic_notes) * 100, 1) if topic_notes else 0
        max_liked = max((n.get("liked_count", 0) for n in topic_notes), default=0)
        topic_stats[topic_name] = {
            "count": len(note_ids),
            "note_ids": note_ids,
            "brands": brands_in_topic,
            "avg_liked": avg_liked,
            "max_liked": max_liked,
            "viral_count": viral_count,
            "viral_rate": viral_rate,
            "sample_titles": sample_titles,
        }

    return topic_stats


def compute_note_stats(notes: list[dict], task_notes_meta: list[dict],
                       brand: str, brand_keywords: list, competitor_keywords: list) -> dict:
    """笔记维度硬统计，核心是三维矩阵：品牌 × 账号类型 × 内容形式"""
    # 按发布时间倒序
    notes = sorted(notes, key=lambda n: n.get("published_at") or "", reverse=True)

    # 建映射
    meta_map = {m["note_id"]: m for m in task_notes_meta}

    # 收集所有品牌名（自己 + 竞品）
    all_brands = [brand] + list(competitor_keywords)

    # ── 三维矩阵 ──────────────────────────────────────────────────────────────
    # 维度：brand_name × author_type(official/ugc) × note_type(image/video)
    DIMS = ["official_image", "official_video", "ugc_image", "ugc_video"]

    matrix = {}  # brand_name → {dim → stats}
    for b in all_brands:
        matrix[b] = {}
        for dim in DIMS:
            author_t, note_t = dim.split("_")
            dim_notes = [
                n for n in notes
                if meta_map.get(n["id"], {}).get("brand") == b
                and meta_map.get(n["id"], {}).get("author_type") == author_t
                and (n.get("note_type") == "video") == (note_t == "video")
            ]
            matrix[b][dim] = _dim_stats(dim_notes, meta_map)

    # ── 各品牌汇总 ────────────────────────────────────────────────────────────
    brand_summary = {}
    for b in all_brands:
        b_notes = [n for n in notes if meta_map.get(n["id"], {}).get("brand") == b]
        brand_summary[b] = _dim_stats(b_notes, meta_map)

    # ── 达人名单（分品牌，所有达人按点赞排序 Top10） ─────────────────────────
    kol_by_brand = {}  # brand → {author_id → best note}
    for n in notes:
        meta = meta_map.get(n["id"], {})
        if meta.get("author_type") != "ugc":
            continue
        b = meta.get("brand", "")
        aid = n.get("author_id", "")
        if not aid or not b:
            continue
        if b not in kol_by_brand:
            kol_by_brand[b] = {}
        if aid not in kol_by_brand[b] or n.get("liked_count", 0) > kol_by_brand[b][aid].get("liked_count", 0):
            kol_by_brand[b][aid] = n

    kol_list_by_brand = {}
    for b, kol_map in kol_by_brand.items():
        sorted_kols = sorted(kol_map.values(), key=lambda n: n.get("liked_count", 0), reverse=True)
        kol_list_by_brand[b] = [
            {
                "author_id": n.get("author_id", ""),
                "author_nickname": n.get("author_nickname", ""),
                "note_id": n["id"],
                "note_title": n.get("title", ""),
                "note_type": n.get("note_type", "normal"),
                "liked_count": n.get("liked_count", 0),
                "collected_count": n.get("collected_count", 0),
                "published_at": n.get("published_at", ""),
                "brand": b,
            }
            for n in sorted_kols[:10]
        ]

    # 兼容旧字段：合并所有品牌达人列表
    kol_list = [kol for kols in kol_list_by_brand.values() for kol in kols]

    # ── 负面笔记 ──────────────────────────────────────────────────────────────
    # 品牌关键词映射：brand_name → [keywords]
    brand_kw_map = {brand: brand_keywords}
    for ck in competitor_keywords:
        brand_kw_map[ck] = [ck]

    def _note_is_relevant(n, brand_name):
        """笔记标题/描述/标签必须包含该品牌的至少一个关键词"""
        kws = brand_kw_map.get(brand_name, [brand_name])
        text = " ".join(filter(None, [
            n.get("title", ""),
            n.get("description", ""),
            " ".join(n.get("tags", [])),
        ]))
        def _match(kw):
            t = text.lower()
            kl = kw.lower().strip()
            if kl in t:
                return True
            parts = kl.split()
            if len(parts) >= 2 and all(p.isascii() for p in parts):
                return all(p in t for p in parts)
            return False
        return any(_match(kw) for kw in kws)

    negative_notes = [
        {
            "id": n["id"],
            "title": n.get("title", ""),
            "author_nickname": n.get("author_nickname", ""),
            "liked_count": n.get("liked_count", 0),
            "published_at": n.get("published_at", ""),
            "negative_signals": meta_map.get(n["id"], {}).get("negative_signals", []),
            "brand": meta_map.get(n["id"], {}).get("brand", ""),
        }
        for n in notes
        if meta_map.get(n["id"], {}).get("negative_signals")
        and _note_is_relevant(n, meta_map.get(n["id"], {}).get("brand", ""))
    ]

    # ── all_notes 索引（报告页用，过滤与品牌无关的笔记） ─────────────────────
    all_notes = [
        _note_summary(n, meta_map.get(n["id"], {}))
        for n in notes
        if _note_is_relevant(n, meta_map.get(n["id"], {}).get("brand", ""))
    ]

    # ── 基准线（用于前端颜色标注） ───────────────────────────────────────────
    all_cells = [matrix[b][d] for b in all_brands for d in DIMS if matrix[b][d]["count"] > 0]
    benchmarks = {
        "avg_viral_rate": round(sum(c["viral_rate"] for c in all_cells) / len(all_cells), 1) if all_cells else 0,
    }

    # ── AI 批量分析各维度营销方向（由 task_runner 单独调用） ──────────────────
    # 建 notes_map，标记爆款（供外部 ai_matrix_keywords 使用）
    notes_map = {}
    for n in notes:
        meta = meta_map.get(n["id"], {})
        notes_map[n["id"]] = {**n, "_is_viral": _is_viral(
            n,
            author_type=meta.get("author_type", "ugc"),
            note_type=n.get("note_type", "normal")
        )}

    return {
        "total_notes": len(notes),
        "brand_notes_count": len([n for n in notes if meta_map.get(n["id"], {}).get("keyword_type") == "brand"]),
        "competitor_notes_count": len([n for n in notes if meta_map.get(n["id"], {}).get("keyword_type") == "competitor"]),
        "matrix": matrix,
        "brand_summary": brand_summary,
        "kol_list": kol_list,
        "kol_list_by_brand": kol_list_by_brand,
        "negative_notes": negative_notes,
        "all_notes": all_notes,
        "benchmarks": benchmarks,
        "_notes_map": notes_map,  # 供 ai_matrix_keywords 使用，保存报告前会删除
    }


def compute_comment_stats(comments: list[dict], brand: str,
                          brand_keywords: list, competitor_keywords: list,
                          all_brand_names: list) -> dict:
    """评论维度硬统计，按品牌分组"""

    def _brand_comment_stats(brand_comments: list[dict], all_brands: list, current_brand: str = "") -> dict:
        if not brand_comments:
            return {
                "total": 0, "keyword_freq": [], "competitor_mentions": {},
                "positive_voices": [], "negative_voices": [],
            }
        all_text = " ".join(c.get("content", "") for c in brand_comments)
        keywords = jieba.analyse.extract_tags(all_text, topK=30, withWeight=True)
        keyword_freq = [
            {"word": w, "weight": round(weight, 4)}
            for w, weight in keywords
            if w not in STOPWORDS and len(w) > 1
        ]

        # 竞品提及（排除自己品牌）
        comp_mentions = {}
        for kw in all_brands:
            if kw == current_brand:
                continue
            count = sum(1 for c in brand_comments if kw in c.get("content", ""))
            if count > 0:
                comp_mentions[kw] = count

        # 业务词典定义正负面
        # 正面词：明确表达满意/推荐/好评的词，不含中性话题词
        POSITIVE_WORDS = [
            "推荐", "好评", "满意", "值得", "喜欢", "棒", "赞", "超好", "很好", "非常好",
            "效果好", "进步大", "提升明显", "有效果", "真的好", "太好了", "很棒",
            "老师很好", "老师负责", "老师耐心", "老师专业", "老师认真", "老师有趣",
            "试听很好", "试听不错", "试听满意",
            "价格合理", "价格实惠", "性价比高", "不贵", "划算",
            "班型好", "时间灵活", "课程好", "内容好", "互动好",
            "活泼", "生动", "有趣", "认真负责", "耐心",
        ]
        # 负面词：明确表达不满/投诉/差评的词
        NEGATIVE_WORDS = [
            "退费", "退款", "退课", "不退", "退不了",
            "老师不好", "老师差", "老师不负责", "老师不耐心", "老师不满意", "换老师",
            "太贵", "贵死", "价格贵", "不值", "浪费钱", "骗钱", "骗人", "骗",
            "差", "很差", "太差", "垃圾", "烂", "坑", "坑人",
            "动画太多", "全是动画", "都是动画", "没有真人",
            "后悔", "避雷", "踩雷", "投诉", "失望", "不推荐", "不行",
            "卡顿", "客服差", "客服不好", "售后差",
        ]

        def is_positive(c):
            text = c.get("content", "")
            # 含负面词直接排除（先检查，避免"不推荐"被正面词"推荐"命中）
            if is_negative(c):
                return False
            return any(w in text for w in POSITIVE_WORDS)

        def is_negative(c):
            text = c.get("content", "")
            for w in NEGATIVE_WORDS:
                if w not in text:
                    continue
                # 检查该词前是否有否定词（否定语境则不算负面）
                idx = text.index(w)
                prefix = text[max(0, idx-5):idx]
                if any(neg in prefix for neg in ["不会", "不", "没有", "绝对不", "从不", "不是", "不算"]):
                    continue
                return True
            return False

        # 正面原声：含正面词且不含负面词，按点赞排序
        pos_comments = sorted(
            [c for c in brand_comments if c.get("content") and is_positive(c)],
            key=lambda x: x.get("liked_count", 0), reverse=True
        )
        positive_voices = [{"content": c["content"], "liked_count": c.get("liked_count", 0)} for c in pos_comments[:10]]

        # 负面原声：含负面词，全量展示（一条不漏）
        neg_comments = sorted(
            [c for c in brand_comments if c.get("content") and is_negative(c)],
            key=lambda x: x.get("liked_count", 0), reverse=True
        )
        negative_voices = [{"content": c["content"], "liked_count": c.get("liked_count", 0)} for c in neg_comments]

        # 正负面词云（分开统计）
        pos_text = " ".join(c.get("content", "") for c in pos_comments)
        neg_text = " ".join(c.get("content", "") for c in neg_comments)
        positive_keyword_freq = [
            {"word": w, "weight": round(wt, 4)}
            for w, wt in jieba.analyse.extract_tags(pos_text, topK=15, withWeight=True)
            if w not in STOPWORDS and len(w) > 1
        ] if pos_text else []
        negative_keyword_freq = [
            {"word": w, "weight": round(wt, 4)}
            for w, wt in jieba.analyse.extract_tags(neg_text, topK=15, withWeight=True)
            if w not in STOPWORDS and len(w) > 1
        ] if neg_text else []

        pos_count = len(pos_comments)
        neg_count = len(neg_comments)
        total_count = len(brand_comments)
        sentiment_ratio = round(pos_count / total_count * 100, 1) if total_count > 0 else 0.0

        return {
            "total": total_count,
            "keyword_freq": keyword_freq[:20],
            "positive_keyword_freq": positive_keyword_freq,
            "negative_keyword_freq": negative_keyword_freq,
            "competitor_mentions": comp_mentions,
            "positive_voices": positive_voices,
            "negative_voices": negative_voices,
            "sentiment_ratio": sentiment_ratio,
        }

    # 按品牌分组（comments 里有 brand 字段，由 task_runner 注入）
    by_brand = {}
    for b in all_brand_names:
        by_brand[b] = [c for c in comments if c.get("brand") == b]

    # 兜底：没有 brand 字段的评论归到自己品牌
    untagged = [c for c in comments if not c.get("brand")]
    if untagged:
        by_brand[brand] = by_brand.get(brand, []) + untagged

    brand_comment_stats = {b: _brand_comment_stats(by_brand.get(b, []), all_brand_names, current_brand=b) for b in all_brand_names}

    # 全局汇总（给 AI 用）
    total = len(comments)
    all_text = " ".join(c.get("content", "") for c in comments)
    global_keywords = jieba.analyse.extract_tags(all_text, topK=30, withWeight=True)
    global_keyword_freq = [
        {"word": w, "weight": round(weight, 4)}
        for w, weight in global_keywords
        if w not in STOPWORDS and len(w) > 1
    ]
    global_top_liked = sorted(
        [c for c in comments if c.get("content")],
        key=lambda x: x.get("liked_count", 0), reverse=True
    )[:15]

    return {
        "total_comments": total,
        "by_brand": brand_comment_stats,   # 分品牌统计
        "keyword_freq": global_keyword_freq[:20],  # 全局关键词（给 AI）
        "high_liked_voices": [{"content": c["content"], "liked_count": c.get("liked_count", 0)} for c in global_top_liked],
        "competitor_mentions": {kw: sum(1 for c in comments if kw in c.get("content", "")) for kw in competitor_keywords if sum(1 for c in comments if kw in c.get("content", "")) > 0},
    }


def ai_industry_insights(industry_notes: list[dict], brand: str, brand_topic_stats: dict) -> dict:
    if not industry_notes:
        return {
            "hot_topics": [],
            "opportunity_gaps": [],
            "industry_insight": "未设置行业关键词，行业洞察区块暂无数据",
        }

    topic_stats = ai_topic_stats(industry_notes, brand, [])
    topic_summary = []
    for topic, data in sorted(topic_stats.items(), key=lambda item: ((item[1].get("viral_rate", 0), item[1].get("count", 0))), reverse=True)[:12]:
        topic_summary.append({
            "topic": topic,
            "viral_rate": data.get("viral_rate", 0),
            "count": data.get("count", 0),
            "max_liked": data.get("max_liked", 0),
            "note_ids": data.get("note_ids", [])[:5],
        })

    prompt = f"""你是小红书行业趋势分析师。品牌：「{brand}」。

{WRITING_STYLE}

【背景】
- 下面是行业关键词采集到的用户自发内容，不含竞品对比逻辑
- 你的任务是判断行业里哪些话题最容易传播，以及品牌还没覆盖的机会

【行业话题统计】
{json.dumps(topic_summary, ensure_ascii=False)}

【品牌当前已覆盖的话题】
{json.dumps(brand_topic_stats, ensure_ascii=False)}

只返回 JSON：
{{
  "hot_topics": [{{"topic": "话题名", "viral_rate": 30, "count": 20, "max_liked": 500, "note_ids": ["id1"]}}],
  "opportunity_gaps": ["行业热度高但品牌尚未覆盖的话题机会"],
  "industry_insight": "1-2句总结行业趋势和最大机会"
}}

要求：
- hot_topics 返回 3-6 个，按 viral_rate 从高到低
- opportunity_gaps 返回 2-4 条，直接说可执行机会
- 不能编造数据，数字必须来自输入
"""

    try:
        result = _safe_json_loads(_claude(prompt))
        if not result.get("hot_topics"):
            result["hot_topics"] = topic_summary[:5]
        return result
    except Exception as e:
        print(f"[ai] industry insights error: {e}")
        return {
            "hot_topics": topic_summary[:5],
            "opportunity_gaps": [],
            "industry_insight": "行业热点已生成，但机会分析暂时失败",
        }


def ai_industry_deep_insights(industry_notes: list[dict], brand: str,
                              industry_topic_stats: dict) -> dict:
    """insight 模式专用：行业爆文 + 火的达人 + 热门话题 + 核心观点"""
    if not industry_notes:
        return {"viral_notes": [], "hot_kols": [], "hot_topics": [], "core_demands": [], "industry_summary": "未采集行业笔记"}

    # 纯 Python 计算爆文（按 liked_count 降序，不限条数）
    viral_notes_raw = sorted(industry_notes, key=lambda n: n.get("liked_count", 0) or 0, reverse=True)

    # 纯 Python 计算火的达人（按 author_id 聚合总赞数）
    kol_map: dict = {}
    for n in industry_notes:
        aid = n.get("author_id") or n.get("author_nickname", "")
        if not aid:
            continue
        if aid not in kol_map:
            kol_map[aid] = {"author_id": aid, "author_nickname": n.get("author_nickname", ""), "total_liked": 0, "note_count": 0, "top_note_id": n.get("id", ""), "top_note_liked": 0}
        kol_map[aid]["total_liked"] += n.get("liked_count", 0) or 0
        kol_map[aid]["note_count"] += 1
        if (n.get("liked_count") or 0) > kol_map[aid]["top_note_liked"]:
            kol_map[aid]["top_note_id"] = n.get("id", "")
            kol_map[aid]["top_note_liked"] = n.get("liked_count", 0) or 0
    hot_kols_raw = sorted(kol_map.values(), key=lambda k: k["total_liked"], reverse=True)[:10]

    # 热门话题来自 industry_topic_stats
    hot_topics_raw = sorted(
        [{"topic": t, **d} for t, d in industry_topic_stats.items()],
        key=lambda x: (x.get("viral_rate", 0), x.get("count", 0)),
        reverse=True
    )[:15]

    # 用于 AI 分析的爆文摘要（标题+描述，不超过50篇）
    notes_for_ai = [
        {"id": n.get("id",""), "title": n.get("title",""), "desc": (n.get("description","") or "")[:80],
         "liked": n.get("liked_count",0), "type": n.get("note_type","normal")}
        for n in viral_notes_raw[:50]
    ]

    prompt = f"""你是小红书行业洞察分析师。品牌：「{brand}」。

{WRITING_STYLE}

【行业笔记（按点赞降序，最多50篇）】
{json.dumps(notes_for_ai, ensure_ascii=False)}

【热门话题统计】
{json.dumps(hot_topics_raw[:10], ensure_ascii=False)}

只返回 JSON（严格控制长度，不超过3000字符）：
{{
  "top_viral_notes": [{{"note_id": "id", "why_viral": "一句话分析为什么爆（内容角度+情绪+形式，20字以内）"}}],
  "hot_kols": [{{"author_id": "id", "author_nickname": "昵称", "style_summary": "一句话总结该达人内容风格"}}],
  "hot_topics": [{{"topic": "话题名", "trend_signal": "一句话传播趋势"}}],
  "core_demands": ["用户核心诉求1（引用原文关键词）", "用户核心诉求2", "用户核心诉求3"],
  "industry_summary": "2-3句总结行业整体态势（口语化，不超过100字）"
}}

要求：
- top_viral_notes 只输出前15篇的 note_id + why_viral，不要完整笔记信息
- hot_kols 最多10条，只要 author_id + author_nickname + style_summary
- hot_topics 最多10条，只要 topic + trend_signal
- core_demands 3-5条
- 所有 id 必须来自输入，不可编造
"""

    # 构建 raw viral_notes（Python直接组装，不依赖AI）
    raw_viral_notes = [
        {"note_id": n.get("id",""), "title": n.get("title",""), "author_nickname": n.get("author_nickname",""),
         "liked_count": n.get("liked_count",0), "note_type": n.get("note_type","normal"), "why_viral": ""}
        for n in viral_notes_raw
    ]
    raw_hot_kols = [{"author_id": k["author_id"], "author_nickname": k["author_nickname"],
                     "total_liked": k["total_liked"], "note_count": k["note_count"],
                     "top_note_id": k["top_note_id"], "style_summary": ""} for k in hot_kols_raw]

    try:
        result = _safe_json_loads(_claude(prompt))
        # 合并 AI 的 why_viral 到 raw_viral_notes
        why_map = {item["note_id"]: item.get("why_viral","") for item in (result.get("top_viral_notes") or [])}
        for n in raw_viral_notes:
            if n["note_id"] in why_map:
                n["why_viral"] = why_map[n["note_id"]]
        # 合并 AI 的 style_summary 到 raw_hot_kols
        style_map = {item["author_id"]: item.get("style_summary","") for item in (result.get("hot_kols") or [])}
        for k in raw_hot_kols:
            if k["author_id"] in style_map:
                k["style_summary"] = style_map[k["author_id"]]
        # 合并 AI 的 trend_signal 到 hot_topics
        trend_map = {item["topic"]: item.get("trend_signal","") for item in (result.get("hot_topics") or [])}
        for t in hot_topics_raw:
            t["trend_signal"] = trend_map.get(t["topic"], "")
        return {
            "viral_notes": raw_viral_notes,
            "hot_kols": raw_hot_kols,
            "hot_topics": hot_topics_raw,
            "core_demands": result.get("core_demands", []),
            "industry_summary": result.get("industry_summary", ""),
        }
    except Exception as e:
        print(f"[ai] industry deep insights error: {e}")
        return {
            "viral_notes": raw_viral_notes,
            "hot_kols": raw_hot_kols,
            "hot_topics": hot_topics_raw,
            "core_demands": [],
            "industry_summary": "",
        }


def ai_brand_overview_summary(note_stats: dict, comment_stats: dict, brand: str) -> dict:
    """insight 模式：品牌数据概览的 AI 一句话总结"""
    brand_summary = note_stats.get("brand_summary", {}).get(brand, {})
    brand_comments = comment_stats.get("by_brand", {}).get(brand, {})
    prompt = f"""你是小红书品牌洞察顾问。品牌：「{brand}」。

{WRITING_STYLE}

【品牌笔记表现】
{json.dumps(brand_summary, ensure_ascii=False)}

【品牌评论状态】
{json.dumps({k: brand_comments.get(k) for k in ["total","sentiment_ratio","positive_voices","negative_voices"]}, ensure_ascii=False)}

只返回 JSON：
{{
  "brand_presence": "品牌在小红书的存在感总结（笔记数+互动水平，含数字）",
  "sentiment_summary": "正负面评论比例和核心信号（含数字）",
  "attention_signal": "最需要立刻关注的一个信号（直接说，不废话）"
}}"""

    try:
        return _safe_json_loads(_claude(prompt))
    except Exception as e:
        print(f"[ai] brand overview summary error: {e}")
        return {"brand_presence": "", "sentiment_summary": "", "attention_signal": ""}


def ai_insight_recommendations(industry_deep: dict, brand_overview: dict,
                                note_stats: dict, comment_stats: dict,
                                negative_notes: list[dict]) -> dict:
    """insight 模式：投放建议 + 负面反馈管理建议 + 账号运营建议"""
    brand_summary = note_stats.get("brand_summary", {})
    brand_comment = list(comment_stats.get("by_brand", {}).values())[0] if comment_stats.get("by_brand") else {}

    # 爆文样本（只传前20条给 prompt）
    viral_sample = [{"note_id": n.get("note_id",""), "title": n.get("title",""), "liked_count": n.get("liked_count",0),
                     "note_type": n.get("note_type","normal"), "why_viral": n.get("why_viral","")}
                    for n in industry_deep.get("viral_notes", [])[:20]]

    prompt = f"""你是小红书品牌洞察顾问，直接服务于品牌运营负责人。

{WRITING_STYLE}

【行业爆文（前20篇，按点赞降序）】
{json.dumps(viral_sample, ensure_ascii=False)}

【行业热门话题】
{json.dumps(industry_deep.get("hot_topics", [])[:8], ensure_ascii=False)}

【品牌当前内容表现】
{json.dumps(brand_summary, ensure_ascii=False)}

【品牌评论状态】
{json.dumps(brand_overview, ensure_ascii=False)}

【负面笔记】
{json.dumps(negative_notes[:10], ensure_ascii=False)}

只返回 JSON：
{{
  "投放建议": [{{"title": "建议标题", "detail": "具体做法：什么类型文章爆、什么值得投、预估转化潜力", "priority": "high", "note_ids": ["id1"], "evidence": "行业数据支撑"}}],
  "负面管理建议": [{{"title": "建议标题", "detail": "具体做法+为什么", "priority": "medium"}}],
  "账号运营建议": [{{"title": "建议标题", "detail": "具体做法+为什么", "priority": "medium", "note_ids": ["id1"]}}]
}}

要求：
- 每类 2-4 条，priority 只能是 high / medium / low
- 投放建议必须说清楚「什么类型文章爆」「值得投的理由」「转化潜力判断」
- note_ids 只能引用输入里已有的 id
- 直接给可执行建议，不废话
"""

    try:
        return _safe_json_loads(_claude(prompt))
    except Exception as e:
        print(f"[ai] insight recommendations error: {e}")
        return {"投放建议": [], "负面管理建议": [], "账号运营建议": []}


def ai_opportunity_mining(all_notes: list[dict], brand: str, industry_deep: dict, brand_overview: dict) -> dict:
    """从笔记中挖掘高互动但品牌未系统化利用的内容角度"""
    # 取前80篇（按点赞降序），只传关键字段
    sorted_notes = sorted(all_notes, key=lambda n: int(n.get("liked_count") or 0), reverse=True)[:80]
    note_summaries = [
        {
            "id": n.get("id", ""),
            "title": n.get("title", ""),
            "liked_count": n.get("liked_count", 0),
            "collected_count": n.get("collected_count", 0),
            "note_type": n.get("note_type", "normal"),
            "tags": n.get("tags", [])[:5],
            "description": (n.get("description") or "")[:80],
        }
        for n in sorted_notes
    ]

    prompt = f"""你是小红书品牌洞察顾问。品牌：「{brand}」。

{WRITING_STYLE}

【任务】
从以下笔记数据中，找出「高互动但{brand}还没系统化利用的内容角度」。
不是总结热门话题，而是找到：行业里有人做了、效果好、但{brand}没有规律性地做的内容方向。

【品牌当前状态】
{json.dumps(brand_overview, ensure_ascii=False)}

【行业爆文概况】
{json.dumps({"viral_notes_count": len(industry_deep.get("viral_notes", [])), "hot_topics": industry_deep.get("hot_topics", [])[:5], "core_demands": industry_deep.get("core_demands", [])}, ensure_ascii=False)}

【笔记数据（按点赞降序，最多80篇）】
{json.dumps(note_summaries, ensure_ascii=False)}

请识别 5-8 个机会，每个机会必须：
1. 有具体数据支撑（引用笔记点赞数、数量等）
2. 说清楚为什么这是机会（不是泛泛而谈）
3. 给出明天就能执行的具体动作

只返回 JSON：
{{
  "items": [
    {{
      "title": "机会名称（8字以内，口语化，如「向导个人故事」）",
      "evidence_data": "数据证据（含具体数字，如「8篇此类笔记平均点赞1200，是其他内容3倍」）",
      "evidence_text": "白话解读（2-3句，说清楚为什么这是机会，不用书面语）",
      "action": "具体行动（一句话，明天就能做的事）",
      "note_ids": ["引用的笔记id列表，最多3个"]
    }}
  ],
  "total_count": 7
}}

要求：
- total_count 等于 items 数组长度
- title 必须口语化，不能是「内容矩阵优化」这种废话
- evidence_data 必须有具体数字
- action 必须具体到可执行，不能是「加强内容运营」
- note_ids 只能引用输入里已有的 id
"""

    try:
        result = _safe_json_loads(_claude(prompt))
        if not isinstance(result.get("items"), list):
            result["items"] = []
        result["total_count"] = len(result["items"])
        return result
    except Exception as e:
        print(f"[ai] opportunity mining error: {e}")
        return {"items": [], "total_count": 0}


def ai_insight_hook(opportunities: dict, brand_overview: dict, industry_deep: dict, brand: str) -> dict:
    """生成报告第一屏的钩子——最惊喜的一个发现"""
    top_opportunity = opportunities.get("items", [{}])[0] if opportunities.get("items") else {}

    prompt = f"""你是小红书品牌洞察顾问。品牌：「{brand}」。

【任务】
根据以下分析结果，生成报告开头的「钩子」——一句让品牌方看了就想继续读的话。
要求：像一个懂行的朋友在说「你知道吗，你们品牌有个很有意思的现象...」
不能是数据堆砌，要有具体的、出乎意料的发现。

【最强机会】
{json.dumps(top_opportunity, ensure_ascii=False)}

【品牌概览】
{json.dumps(brand_overview, ensure_ascii=False)}

【行业概况】
{json.dumps({"industry_summary": industry_deep.get("industry_summary",""), "core_demands": industry_deep.get("core_demands",[])[:3]}, ensure_ascii=False)}

只返回 JSON：
{{
  "headline": "最强一句话发现（20字以内，口语化，有具体信息，让人想继续读）",
  "subtext": "支撑说明（2句话，给出数据或具体细节，解释为什么这个发现重要）"
}}

禁止：
- 不能是「我们发现了X个机会」这种废话
- 不能是「品牌在小红书表现良好」这种空话
- headline 必须有具体信息，让人一眼就觉得「这说的是我」
"""

    try:
        return _safe_json_loads(_claude(prompt))
    except Exception as e:
        print(f"[ai] insight hook error: {e}")
        return {"headline": "", "subtext": ""}


def ai_growth_recommendations(brand_note_stats: dict, brand_comment_stats: dict,
                              industry_insights: dict, negative_notes: list[dict]) -> dict:
    prompt = f"""你是小红书增长顾问，直接服务于品牌运营负责人。

{WRITING_STYLE}

【输入数据】
- 品牌内容表现：{json.dumps(brand_note_stats, ensure_ascii=False)}
- 品牌评论状态：{json.dumps(brand_comment_stats, ensure_ascii=False)}
- 行业机会：{json.dumps(industry_insights, ensure_ascii=False)}
- 负面笔记：{json.dumps(negative_notes[:10], ensure_ascii=False)}

只返回 JSON：
{{
  "投放建议": [{{"title": "建议标题", "detail": "具体做法+为什么", "priority": "high", "note_ids": ["id1"]}}],
  "负面管理建议": [{{"title": "建议标题", "detail": "具体做法+为什么", "priority": "medium"}}],
  "账号运营建议": [{{"title": "建议标题", "detail": "具体做法+为什么", "priority": "medium", "note_ids": ["id1"]}}]
}}

要求：
- 每类 2-4 条
- priority 只能是 high / medium / low
- 高优先级建议尽量附 note_ids，且只能引用输入里已有的 note_id
- 投放建议聚焦行业热点和内容机会
- 负面管理建议聚焦评论区和负面笔记暴露的问题
- 账号运营建议聚焦官号/UGC 组合、内容频率、形式选择
"""

    try:
        return _safe_json_loads(_claude(prompt))
    except Exception as e:
        print(f"[ai] growth recommendations error: {e}")
        return {
            "投放建议": [],
            "负面管理建议": [],
            "账号运营建议": [],
        }


# ── AI 洞察层 ─────────────────────────────────────────────────────────────────

def ai_cluster_comment_keywords(brand: str, pos_voices: list, neg_voices: list) -> dict:
    """将评论原声聚类为语义主题，替代原始高频词"""
    pos_text = " ".join(v.get("content", "") for v in pos_voices[:30])
    neg_text = " ".join(v.get("content", "") for v in neg_voices[:30])
    if not pos_text and not neg_text:
        return {"positive_themes": [], "negative_themes": []}

    prompt = f"""你是小红书评论分析师。品牌：「{brand}」。

以下是该品牌评论区的正面和负面原声。请将反复出现的关键词聚类为语义主题。

【正面原声】
{pos_text[:2000]}

【负面原声】
{neg_text[:2000]}

{WRITING_STYLE}

【要求】
- 每个主题用 2-4 个字概括（如「师资满意」「退费困难」）
- keywords 是该主题下出现的具体词/短语（直接引用原声）
- count 是该主题相关评论的大致条数（基于原文估算）
- 正面主题 3-5 个，负面主题 3-5 个
- 只基于原文内容，不编造

只返回 JSON：
{{
  "positive_themes": [{{"theme": "主题名", "keywords": ["词1", "词2"], "count": 12}}],
  "negative_themes": [{{"theme": "主���名", "keywords": ["词1", "词2"], "count": 5}}]
}}"""

    try:
        raw = _claude(prompt)
        m = re.search(r'\{[\s\S]*\}', raw)
        return json.loads(m.group()) if m else {"positive_themes": [], "negative_themes": []}
    except Exception as e:
        print(f"[ai] cluster comment keywords error: {e}")
        return {"positive_themes": [], "negative_themes": []}


def ai_comment_insights(comment_stats: dict, brand: str, all_brand_names: list, task_type: str = "benchmark") -> dict:
    """基于分品牌评论统计的 AI 洞察"""
    by_brand_summary = {}
    for b, s in comment_stats.get("by_brand", {}).items():
        by_brand_summary[b] = {
            "total": s["total"],
            "keyword_freq": s["keyword_freq"][:8],
            "competitor_mentions": s["competitor_mentions"],
            "positive_voices": s["positive_voices"][:3],
            "negative_voices": s["negative_voices"][:3],
            "sentiment_ratio": s.get("sentiment_ratio", 0),
        }

    has_competitors = len(all_brand_names) > 1

    if task_type == "monitor":
        # 口碑监控：聚焦用户真实声音，不分析内容形式
        prompt = (
            f"你是旅游口碑分析师，直接服务于品牌运营负责人。品牌：「{brand}」。\n\n"
            + WRITING_STYLE + "\n\n"
            + "【额外要求】\n"
            + "- 原声必须直接引用数据中的真实评论，不能改写或编造\n"
            + "- JSON 所有字符串值不得包含换行符，保持单行\n"
            + "- JSON 字符串内不得出现双引号（\"），如需引用请改用单引号（'）或书名号（「」）\n\n"
            + f"【数据】各品牌评论区真实统计：\n{json.dumps(by_brand_summary, ensure_ascii=False)}\n\n"
            + f"只返回 JSON，by_brand 必须包含所有品牌 {all_brand_names}：\n"
            + "{\n"
            + f'  "by_brand": {{\n'
            + f'    "{brand}": {{\n'
            + '      "positive_summary": "用户最常夸的是什么（引用原声关键词，说明出现次数，禁止输出权重/TF-IDF等技术数字）",\n'
            + '      "negative_summary": "用户最常投诉的是什么（引用原声关键词，说明出现次数，禁止输出权重/TF-IDF等技术数字）",\n'
            + '      "top_positive_quotes": ["直接引用原声1", "直接引用原声2"],\n'
            + '      "top_negative_quotes": ["直接引用原声1", "直接引用原声2"],\n'
            + '      "insight": "评论区最值得关注的一个信号（含数字）"\n'
            + '    }\n'
            + '  },\n'
            + '  "reputation_summary": "一句话总结当前口碑：正负面比例、最突出的正面标签、最需警惕的负面信号（含数字）",\n'
            + '  "cross_brand_insight": "",\n'
            + '  "attack_angles": []\n'
            + "}"
        )
    elif task_type == "growth":
        prompt = (
            f"你是小红书增长顾问，直接服务于品牌运营负责人。品牌：「{brand}」。\n\n"
            + WRITING_STYLE + "\n\n"
            + "【目标】\n"
            + "- 总结品牌当前评论区的正面口碑亮点\n"
            + "- 找出负面集中点和最需要优先处理的不满\n"
            + "- 不做竞品攻防，不输出 attack_angles\n\n"
            + f"【数据】品牌评论区真实统计：\n{json.dumps(by_brand_summary, ensure_ascii=False)}\n\n"
            + "只返回 JSON：\n"
            + "{\n"
            + f'  "by_brand": {{\n'
            + f'    "{brand}": {{\n'
            + '      "positive_summary": "用户最常夸的亮点（引用原声关键词，说明出现次数，禁止输出权重/TF-IDF等技术数字）",\n'
            + '      "negative_summary": "用户最常抱怨的问题（引用原声关键词，说明出现次数，禁止输出权重/TF-IDF等技术数字）",\n'
            + '      "top_positive_quotes": ["直接引用原声1", "直接引用原声2"],\n'
            + '      "top_negative_quotes": ["直接引用原声1", "直接引用原声2"],\n'
            + '      "insight": "当前最需要优先解决的一条用户不满（含数字）"\n'
            + '    }\n'
            + '  },\n'
            + '  "reputation_summary": "一句话总结当前品牌口碑的好坏两面",\n'
            + '  "cross_brand_insight": "",\n'
            + '  "attack_angles": []\n'
            + "}"
        )
    else:
        prompt = f"""你是小红书竞品分析师，直接服务于品牌运营负责人。品牌：「{brand}」，分析品牌列表：{all_brand_names}。

{WRITING_STYLE}

【额外要求】
- 原声必须直接引用数据中的真实评论，不能改写或编造
- 好的示例：「用户反复提到"成分太刺激"，出现8次，是最高频负面词」
- JSON 所有字符串值不得包含换行符，保持单行
- JSON 字符串内不得出现双引号（"），如需引用请改用单引号（'）或书名号（「」）

【数据】各品牌评论区真实统计：
{json.dumps(by_brand_summary, ensure_ascii=False)}

只返回 JSON，by_brand 必须包含所有品牌 {all_brand_names}：
{{
  "by_brand": {{
    "{brand}": {{
      "positive_summary": "正面核心主题，一句话，引用原声关键词，说明出现次数，禁止输出权重/TF-IDF等技术数字",
      "negative_summary": "负面核心主题，一句话，引用原声关键词，说明出现次数，禁止输出权重/TF-IDF等技术数字",
      "top_positive_quotes": ["直接引用原声1", "直接引用原声2"],
      "top_negative_quotes": ["直接引用原声1", "直接引用原声2"],
      "insight": "评论区最值得关注的一个信号（含数字）"
    }}
  }},
  "cross_brand_insight": "一句话：竞品评论区最大弱点是什么，「{brand}」可以怎么打（含具体词）",
  "attack_angles": [
    {{
      "target": "竞品品牌名",
      "weakness": "竞品评论区暴露的弱点（直接引用原声，说明出现频次）",
      "counter": "针对此弱点，「{brand}」可以发什么内容、用什么关键词去打"
    }}
  ]
}}

注意：attack_angles 必须覆盖每个竞品，每个竞品至少1条，共{len(all_brand_names)-1}条以上"""

    try:
        raw = _claude(prompt)
        return _safe_json_loads(raw)
    except Exception as e:
        print(f"[ai] comment insights error: {e}")
        return {}


def ai_note_insights(note_stats: dict, brand: str, brand_keywords: list,
                     competitor_keywords: list, attack_angles: list = None,
                     task_type: str = "benchmark") -> dict:
    """笔记 AI 洞察：monitor 模式基于话题聚类，benchmark 模式基于三维矩阵"""
    comp_str = "、".join(competitor_keywords) if competitor_keywords else "无"
    all_brands = [brand] + list(competitor_keywords)
    has_competitors = bool(competitor_keywords)

    # ── Monitor 模式：话题视角 ─────────────────────────────────────────────────
    if task_type == "monitor":
        topic_stats = note_stats.get("topic_stats", {})
        brand_summary = note_stats.get("brand_summary", {})

        # 构建话题摘要给 AI
        topic_summary = {}
        for topic, data in topic_stats.items():
            topic_summary[topic] = {
                "count": data["count"],
                "avg_liked": data["avg_liked"],
                "max_liked": data.get("max_liked", 0),
                "viral_count": data.get("viral_count", 0),
                "viral_rate": data.get("viral_rate", 0),
                "brands": data["brands"],
                "sample_titles": data["sample_titles"],
                "note_ids": data["note_ids"][:5],
            }

        prompt = (
            f"你是旅游口碑分析师，直接服务于品牌运营负责人。品牌：「{brand}」"
            + (f"，竞品：「{comp_str}」" if has_competitors else "") + "。\n\n"
            + "【背景】所有笔记都是用户自发的 UGC 内容（非品牌投放）。\n\n"
            + WRITING_STYLE + "\n\n"
            + "【分析要求】\n"
            + "- 基于话题聚类数据，分析用户真实关注点和传播潜力\n"
            + "- 不要分析内容形式（图文/视频/官号/达人），只看话题内容\n"
            + "- 每条 finding 必须引用具体话题名和数字\n"
            + "- note_ids 只能从数据中的 note_ids 字段取，不能编造\n\n"
            + f"【话题聚类数据】（topic=话题名，count=笔记数，avg_liked=平均点赞，max_liked=最高点赞，viral_count=爆款笔记数，viral_rate=爆款率%，brands=涉及品牌）：\n"
            + f"{json.dumps(topic_summary, ensure_ascii=False)}\n\n"
            + f"【各品牌声量汇总】：{json.dumps(brand_summary, ensure_ascii=False)}\n\n"
            + "只返回 JSON：\n"
            + "{\n"
            + '  "brand_strengths": {\n'
            + f'    "{brand}": "一句话：用户最认可的是什么话题/场景（含数字）"\n'
            + '  },\n'
            + '  "key_findings": [\n'
            + '    {\n'
            + '      "angle": "viral_topics",\n'
            + '      "finding": "爆款率最高的话题是哪些？这些话题为什么容易破圈传播（含爆款率和爆款笔记数）",\n'
            + '      "impact": "high",\n'
            + '      "evidence": "话题A: 爆款率X%，话题B: 爆款率Y%",\n'
            + '      "note_ids": ["高爆款率话题的笔记id"]\n'
            + '    },\n'
            + '    {\n'
            + '      "angle": "top_topics",\n'
            + '      "finding": "声量最高的3个话题是什么，用户在讨论什么（含笔记数）",\n'
            + '      "impact": "high",\n'
            + '      "evidence": "话题A: X篇，话题B: Y篇，话题C: Z篇",\n'
            + '      "note_ids": ["支撑结论的笔记id"]\n'
            + '    },\n'
            + '    {\n'
            + '      "angle": "gap_or_risk",\n'
            + '      "finding": "有没有用户关心但声量很低的话题？或者有没有负面话题需要警惕？",\n'
            + '      "impact": "medium/low",\n'
            + '      "evidence": "数据支撑",\n'
            + '      "note_ids": ["相关笔记id"]\n'
            + '    }\n'
            + '  ],\n'
            + '  "recommendations": [\n'
            + '    {\n'
            + '      "priority": "high/medium/low",\n'
            + '      "action": "具体建议：围绕哪个高爆款率话题发内容、怎么发（参考爆款笔记的内容角度）",\n'
            + '      "rationale": "原因：该话题爆款率X%，X篇爆款笔记，传播势能强",\n'
            + '      "note_ids": ["参考笔记id"]\n'
            + '    }\n'
            + '  ]\n'
            + "}"
        )

        try:
            return _safe_json_loads(_claude(prompt))
        except Exception as e:
            print(f"[ai] note insights (monitor) error: {e}")
            return {}

    # ── Benchmark 模式：三维矩阵视角 ──────────────────────────────────────────
    matrix_summary = {}
    for b in all_brands:
        matrix_summary[b] = note_stats["matrix"].get(b, {})

    brand_summary = note_stats.get("brand_summary", {})

    brand_note_ids = {}
    for b in all_brands:
        ids = []
        for dim_data in note_stats["matrix"].get(b, {}).values():
            ids.extend(dim_data.get("note_ids", []))
        brand_note_ids[b] = list(set(ids))

    prompt = (
            f"你是小红书内容策略分析师，直接服务于品牌运营负责人。品牌：「{brand}」，竞品：「{comp_str}」。\n\n"
            + WRITING_STYLE + "\n\n"
            + f"【note_ids 严格规则】\n"
            + f"- 每条 finding 的 note_ids 只能包含该 finding 中提到的品牌的笔记\n"
            + f"- own_roi 的 note_ids 只能是「{brand}」的笔记\n"
            + f"- competitor_layout / copy_target 的 note_ids 只能是该条提到的竞品的笔记\n"
            + f"- effect_comparison 的 note_ids 只能是对比中表现更好一方的笔记\n"
            + f"- 每条 finding 选最能支撑该结论的 2-3 篇笔记，优先选爆款笔记\n"
            + f"- 绝对不能把 A 品牌的笔记放到 B 品牌的 finding 里\n"
            + f"各品牌笔记ID归属：{json.dumps(brand_note_ids, ensure_ascii=False)}\n\n"
            + f"【recommendations 严格规则】\n"
            + f"- 每条建议必须点名至少一个竞品品牌名\n"
            + f"- 必须引用具体数字（笔记数、爆款率、评论频次）\n"
            + f"- 如果有 attack_angles 数据，至少一条建议要利用竞品评论区暴露的弱点\n"
            + f"- 不要说「加大投入」这种空话，要说「发X篇关于Y话题的达人图文，参考竞品Z的做法」\n"
            + f"竞品评论区攻防点：{json.dumps(attack_angles or [], ensure_ascii=False)}\n\n"
            + f"【数据】\n"
            + f"各品牌各维度（count=笔记数，viral_rate=爆款率%，top_keywords=该维度爆款笔记的营销方向词）：\n"
            + f"{json.dumps(matrix_summary, ensure_ascii=False)}\n"
            + f"各品牌汇总：{json.dumps(brand_summary, ensure_ascii=False)}\n\n"
            + '''严格基于以上数据，只返回 JSON，数字必须与数据完全一致：
{
  "brand_strengths": {
    "BRAND": "一句话核心优势（基于矩阵数据，含数字，说清楚哪类内容最强、爆款率多少）",
    "竞品名": "一句话核心优势"
  },
  "key_findings": [
    {
      "angle": "own_roi",
      "finding": "「BRAND」发了最多的是什么内容、爆款率多少、和效果最好的内容是否一致（说清楚，用大白话）",
      "impact": "high/medium/low",
      "evidence": "X篇讲「原词A」爆款率Y%，Z篇讲「原词B」爆款率W%",
      "note_ids": ["只能是BRAND的笔记id"]
    },
    {
      "angle": "competitor_layout",
      "finding": "竞品发最多的是什么内容、爆款率多少（说出品牌名）",
      "impact": "high/medium/low",
      "evidence": "数据支撑",
      "note_ids": ["只能是该竞品的笔记id"]
    },
    {
      "angle": "effect_comparison",
      "finding": "「BRAND」和竞品在同一类内容上效果差距最大的是哪类（说出倍数）",
      "impact": "high/medium/low",
      "evidence": "数据支撑",
      "note_ids": ["表现更好一方的笔记id"]
    },
    {
      "angle": "copy_target",
      "finding": "竞品哪类内容爆款率最高、「BRAND」有没有发过（给出能不能参考的判断）",
      "impact": "high/medium/low",
      "evidence": "数据支撑",
      "note_ids": ["只能是该竞品的笔记id"]
    }
  ],
  "recommendations": [
    {
      "priority": "high/medium/low",
      "action": "具体建议：发什么内容、参考哪个竞品（点名品牌）的哪类内容、用什么关键词",
      "rationale": "原因：竞品X的该类内容爆款率Y%，共Z篇；自己只发了W篇；竞品评论区暴露的弱点是…",
      "note_ids": ["这类内容里爆款率最高的top2笔记id"]
    }
  ]
}'''
        ).replace('"BRAND"', f'"{brand}"').replace('「BRAND」', f'「{brand}」').replace('BRAND的笔记', f'{brand}的笔记')

    try:
        return json.loads(_claude(prompt))
    except Exception as e:
        print(f"[ai] note insights error: {e}")
        return {}


def ai_executive_summary(note_stats: dict, comment_stats: dict,
                          note_insights: dict, comment_insights: dict,
                          brand: str, competitor_keywords: list,
                          task_type: str = "benchmark",
                          industry_insights: dict = None) -> dict:
    """生成执行摘要"""
    comp_str = "、".join(competitor_keywords) if competitor_keywords else "无"
    has_competitors = bool(competitor_keywords)

    if task_type == "insight":
        brand_summary = note_stats.get("brand_summary", {}).get(brand, {})
        prompt = (
            f"你是小红书品牌洞察顾问，直接服务于品牌运营负责人。\n\n"
            + WRITING_STYLE + "\n\n"
            + f"【数据】\n"
            + f"品牌：「{brand}」\n"
            + f"品牌内容表现：{json.dumps(brand_summary, ensure_ascii=False)}\n"
            + f"品牌评论洞察：{json.dumps(comment_insights.get('by_brand', {}).get(brand, {}), ensure_ascii=False)}\n"
            + f"行业洞察摘要：{json.dumps(note_insights.get('industry_summary', '') if isinstance(note_insights, dict) else '', ensure_ascii=False)}\n"
            + f"热门话题：{json.dumps(note_insights.get('hot_topics', [])[:5] if isinstance(note_insights, dict) else [], ensure_ascii=False)}\n\n"
            + "只返回 JSON：\n"
            + "{\n"
            + f'  "executive_summary": "3句话：1)行业最火的话题/内容形式（含数字）2)「{brand}」品牌当前存在感和口碑状态 3)最该立刻做的一件事",\n'
            + '  "competitive_positioning": ""\n'
            + "}"
        )
    elif task_type == "monitor":
        topic_stats = note_stats.get("topic_stats", {})
        top_topics = sorted(topic_stats.items(), key=lambda x: x[1].get("viral_rate", 0), reverse=True)[:5]
        top_topics_str = "、".join(f"{t}({d['count']}篇,爆款率{d.get('viral_rate', 0)}%)" for t, d in top_topics)
        prompt = (
            f"你是旅游口碑分析师，直接服务于品牌运营负责人。\n\n"
            + WRITING_STYLE + "\n\n"
            + f"【数据】\n"
            + f"品牌：「{brand}」" + (f"，竞品：「{comp_str}」" if has_competitors else "") + "\n"
            + f"数据规模：{note_stats['total_notes']}篇笔记（全部为用户自发UGC），{comment_stats['total_comments']}条评论\n"
            + f"热门话题（按爆款率排序）：{top_topics_str}\n"
            + f"关键发现：{json.dumps(note_insights.get('key_findings', []), ensure_ascii=False)}\n"
            + f"口碑状态：{comment_insights.get('reputation_summary', '')}\n\n"
            + f"只返回 JSON：\n"
            + "{\n"
            + f'  "executive_summary": "3句话：1)「{brand}」用户自发讨论最多+爆款率最高的话题（含数字）2)口碑健康度：正负面比例和最突出信号 3)最需要立刻做的一件事",\n'
            + f'  "competitive_positioning": "' + (f'「{brand}」vs「{comp_str}」：哪些话题上有优势、哪些话题上落后' if has_competitors else '') + '"\n'
            + "}"
        )
    elif task_type == "growth":
        brand_summary = note_stats.get("brand_summary", {}).get(brand, {})
        prompt = (
            f"你是小红书增长顾问，直接服务于品牌运营负责人。\n\n"
            + WRITING_STYLE + "\n\n"
            + f"【数据】\n"
            + f"品牌：「{brand}」\n"
            + f"品牌内容表现：{json.dumps(brand_summary, ensure_ascii=False)}\n"
            + f"品牌评论洞察：{json.dumps(comment_insights.get('by_brand', {}).get(brand, {}), ensure_ascii=False)}\n"
            + f"行业机会：{json.dumps(industry_insights or {}, ensure_ascii=False)}\n"
            + f"增长建议：{json.dumps(note_insights, ensure_ascii=False)}\n\n"
            + "只返回 JSON：\n"
            + "{\n"
            + f'  "executive_summary": "3句话：1)「{brand}」当前内容最好和最差的表现 2)行业最大机会是什么 3)下一步最重要的一个动作",\n'
            + '  "competitive_positioning": ""\n'
            + "}"
        )
    else:
        prompt = (
            f"你是小红书竞品分析师，直接服务于品牌运营负责人。\n\n"
            + WRITING_STYLE + "\n\n"
            + f"【数据】\n"
            + f"品牌：「{brand}」，竞品：「{comp_str}」\n"
            + f"数据规模：{note_stats['total_notes']}篇笔记，{comment_stats['total_comments']}条评论\n"
            + f"各品牌汇总（含营销方向词）：{json.dumps(note_stats.get('brand_summary', {}), ensure_ascii=False)}\n"
            + f"各品牌核心优势：{json.dumps(note_insights.get('brand_strengths', {}), ensure_ascii=False)}\n"
            + f"关键发现：{json.dumps(note_insights.get('key_findings', []), ensure_ascii=False)}\n"
            + f"评论跨品牌洞察：{comment_insights.get('cross_brand_insight', '')}\n\n"
            + f"只返回 JSON：\n"
            + "{\n"
            + f'  "executive_summary": "3句话：1)「{brand}」目前发的最多的内容和效果最好的内容是否一致（含数字）2)竞品哪类内容最值得参考（说原词和数字）3)最该做的一件具体的事",\n'
            + f'  "competitive_positioning": "「{brand}」和「{comp_str}」相比：在哪类内容上有优势、在哪类内容上落后（说原词和数字）"\n'
            + "}"
        )

    try:
        return json.loads(_claude(prompt))
    except Exception as e:
        print(f"[ai] executive summary error: {e}")
        return {}


def ai_surprise_findings(note_stats: dict, comment_stats: dict, brand: str) -> list:
    """发现异常信号：高频需求缺口、竞品异动、显著差距"""
    brand_summary = note_stats.get("brand_summary", {})
    benchmarks = note_stats.get("benchmarks", {})
    top_needs = comment_stats.get("keyword_freq", [])[:15]
    positive_voices = comment_stats.get("high_liked_voices", [])[:10]
    negative_voices = []
    for b_stats in comment_stats.get("by_brand", {}).values():
        negative_voices.extend(b_stats.get("negative_voices", []))
    negative_voices = negative_voices[:10]

    prompt = f"""你是小红书竞品分析师。品牌：「{brand}」。

{WRITING_STYLE}

数据：
- 各品牌汇总：{json.dumps(brand_summary, ensure_ascii=False)}
- 全局基准：{json.dumps(benchmarks, ensure_ascii=False)}
- 评论高频词：{json.dumps(top_needs, ensure_ascii=False)}
- 用户负面原声：{json.dumps(negative_voices, ensure_ascii=False)}
- 用户正面原声：{json.dumps(positive_voices, ensure_ascii=False)}

请找出 2-3 条真正值得注意的异常信号或惊喜发现，只返回 JSON 数组：
[
  {{
    "title": "一句话标题（10字内）",
    "detail": "具体说明，引用数据或原声（2-3句）",
    "type": "opportunity" | "risk" | "anomaly"
  }}
]
只返回 JSON，不要解释。"""

    try:
        result = json.loads(_claude(prompt))
        return result if isinstance(result, list) else []
    except Exception as e:
        print(f"[ai] surprise findings error: {e}")
        return []
