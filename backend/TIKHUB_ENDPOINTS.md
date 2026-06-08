# TikHub API 接口文档

Base URL: https://api.tikhub.dev（大陆服务器用此域名，api.tikhub.io 被墙）
Timeout: >= 30s
Rate Limit: 10 QPS

## 接口优先级（官方建议）
App V2 > App > Web V2 > Web

## 搜索笔记
- App V2: GET /api/v1/xiaohongshu/app_v2/search_notes
  params: keyword（必填）, page, sort_type(general/time_descending/popularity_descending), search_id, search_session_id
  状态: 偶发 400，需 fallback
- App V1: GET /api/v1/xiaohongshu/app/search_notes
  params: keyword（必填）, page, sort_type(general only), search_id, session_id
  状态: 偶发 400，需 fallback
- Web V2: GET /api/v1/xiaohongshu/web_v2/fetch_search_notes
  params: keywords（必填，注意复数）, page, sort_type, note_type(0全部/1视频/2图文)
  状态: ✅ 当前最稳定
- Web V1: GET /api/v1/xiaohongshu/web/search_notes
  params: keyword（必填）, page, sort(general), noteType, noteTime
- Web V1 V3: GET /api/v1/xiaohongshu/web/search_notes_v3
  params: keyword（必填）, page, sort, noteType, noteTime

## 搜索用户
- App V2: GET /api/v1/xiaohongshu/app_v2/search_users
  params: keyword（必填，注意单数）, page, search_id
  状态: 偶发 400/422，需 fallback
- Web V2: GET /api/v1/xiaohongshu/web_v2/fetch_search_users
  params: keywords（必填，注意复数）, page
  状态: ✅ 当前最稳定
- Web V1: GET /api/v1/xiaohongshu/web/search_users
  params: keyword（必填，注意单数）, page

⚠️ 参数名规律：app 系列用 keyword（单数），web_v2 系列用 keywords（复数）

## 笔记详情
- App V1: GET /api/v1/xiaohongshu/app/get_note_info
  params: note_id
  状态: ✅ 稳定
- App V2 图文: GET /api/v1/xiaohongshu/app_v2/get_image_note_detail
  params: note_id
- App V2 视频: GET /api/v1/xiaohongshu/app_v2/get_video_note_detail
  params: note_id
- Web V2: GET /api/v1/xiaohongshu/web_v2/fetch_feed_notes_v2
  params: note_id
  状态: ✅ 稳定，返回结构 data.note_list[0]，互动数在顶层（liked_count/collected_count等）

## 账号主页笔记
- App V1: GET /api/v1/xiaohongshu/app/get_user_notes（实际用 get_user_posted_notes）
  状态: ✅ 稳定
- Web V2: GET /api/v1/xiaohongshu/web_v2/fetch_home_notes
  params: user_id, cursor
- Web V2 App版: GET /api/v1/xiaohongshu/web_v2/fetch_home_notes_app
  params: user_id, cursor

## 笔记评论
- App V2: GET /api/v1/xiaohongshu/app_v2/get_note_comments
  params: note_id, cursor, index, sort_strategy
- App V1: GET /api/v1/xiaohongshu/app/get_note_comments
  params: note_id, sort_strategy, start
  状态: 超时（不可用）
- Web V2: GET /api/v1/xiaohongshu/web_v2/fetch_note_comments
  params: note_id, cursor
