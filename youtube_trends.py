"""
YouTube 트렌드 분석 스크립트
키워드: 올리브영, olive young, k-beauty, korean cosmetic
"""

import os
import csv
from datetime import datetime, timedelta
from urllib.request import urlopen
from urllib.parse import urlencode
import json

API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
BASE_URL = "https://www.googleapis.com/youtube/v3"

KEYWORDS = ["올리브영", "olive young", "k-beauty", "korean cosmetic"]


def search_videos(keyword, max_results=10, published_after_days=90):
    """키워드로 최근 영상 검색"""
    since = (datetime.utcnow() - timedelta(days=published_after_days)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    params = {
        "part": "snippet",
        "q": keyword,
        "type": "video",
        "order": "viewCount",
        "publishedAfter": since,
        "maxResults": max_results,
        "key": API_KEY,
    }
    url = f"{BASE_URL}/search?{urlencode(params)}"
    with urlopen(url) as res:
        return json.loads(res.read())


def get_video_stats(video_ids):
    """영상 통계(조회수, 좋아요) 조회"""
    params = {
        "part": "statistics",
        "id": ",".join(video_ids),
        "key": API_KEY,
    }
    url = f"{BASE_URL}/videos?{urlencode(params)}"
    with urlopen(url) as res:
        data = json.loads(res.read())
    return {item["id"]: item["statistics"] for item in data.get("items", [])}


def analyze_keyword(keyword):
    """키워드별 인기 영상 분석"""
    print(f"\n  [{keyword}] 검색 중...")
    result = search_videos(keyword)
    items = result.get("items", [])

    if not items:
        print("  → 결과 없음")
        return []

    video_ids = [item["id"]["videoId"] for item in items if "videoId" in item.get("id", {})]
    stats = get_video_stats(video_ids)

    rows = []
    for item in items:
        vid = item["id"].get("videoId")
        if not vid:
            continue
        snippet = item["snippet"]
        s = stats.get(vid, {})
        rows.append({
            "keyword": keyword,
            "title": snippet.get("title", ""),
            "channel": snippet.get("channelTitle", ""),
            "published": snippet.get("publishedAt", "")[:10],
            "views": int(s.get("viewCount", 0)),
            "likes": int(s.get("likeCount", 0)),
            "url": f"https://youtu.be/{vid}",
        })

    # 조회수 내림차순 정렬
    rows.sort(key=lambda x: x["views"], reverse=True)
    return rows


def print_results(all_rows):
    """결과 출력"""
    print("\n=== YouTube 인기 영상 Top 5 (키워드별) ===")
    current_kw = None
    count = 0
    for row in all_rows:
        if row["keyword"] != current_kw:
            current_kw = row["keyword"]
            count = 0
            print(f"\n  ▶ {current_kw}")
        if count >= 5:
            continue
        views = f"{row['views']:,}"
        print(f"    {count+1}. {row['title'][:45]:<45}  조회수: {views:>10}  ({row['published']})")
        count += 1


def save_csv(all_rows, filename="youtube_trends.csv"):
    """CSV 저장"""
    if not all_rows:
        return
    fields = ["keyword", "title", "channel", "published", "views", "likes", "url"]
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"\n  → {filename} 저장 완료 ({len(all_rows)}건)")


if __name__ == "__main__":
    if not API_KEY:
        print("오류: YOUTUBE_API_KEY가 없습니다. .env 파일을 확인하세요.")
        exit(1)

    print("YouTube 트렌드 분석 시작 (최근 90일 기준)...")
    print(f"키워드: {KEYWORDS}")

    all_rows = []
    for kw in KEYWORDS:
        rows = analyze_keyword(kw)
        all_rows.extend(rows)

    print_results(all_rows)
    save_csv(all_rows)
    print("\n✓ 분석 완료!")
