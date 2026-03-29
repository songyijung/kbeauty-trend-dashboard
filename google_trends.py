"""
Google Trends 분석 스크립트
키워드: 올리브영, olive young, k-beauty, korean cosmetic, 요즘 뜨는 화장품
"""

import time
import pandas as pd
from pytrends.request import TrendReq

# 키워드 설정
KEYWORDS = ["올리브영", "olive young", "k-beauty", "korean cosmetic", "요즘 뜨는 화장품"]

# Google Trends 연결
pytrends = TrendReq(hl="ko-KR", tz=540)  # tz=540 → 한국 시간(KST)


def fetch_interest_over_time(keywords, timeframe="today 12-m", geo=""):
    """키워드별 시간대별 관심도 조회"""
    pytrends.build_payload(keywords, timeframe=timeframe, geo=geo)
    time.sleep(1)  # rate limit 방지
    df = pytrends.interest_over_time()
    if "isPartial" in df.columns:
        df = df.drop(columns=["isPartial"])
    return df


def fetch_related_queries(keywords):
    """연관 검색어 조회"""
    pytrends.build_payload(keywords, timeframe="today 12-m")
    time.sleep(1)
    return pytrends.related_queries()


def print_summary(df):
    """최근 관심도 요약 출력"""
    print("\n=== 최근 12개월 평균 관심도 (0~100) ===")
    summary = df.mean().sort_values(ascending=False)
    for kw, val in summary.items():
        bar = "█" * int(val / 5)
        print(f"  {kw:<25} {val:5.1f}  {bar}")


def print_recent(df, n=5):
    """최근 N주 데이터 출력"""
    print(f"\n=== 최근 {n}주 관심도 ===")
    print(df.tail(n).to_string())


def print_related(related, top_n=5):
    """연관 검색어 상위 출력"""
    print("\n=== 연관 검색어 Top 5 ===")
    for kw in KEYWORDS:
        data = related.get(kw, {})
        top = data.get("top")
        if top is not None and not top.empty:
            print(f"\n  [{kw}]")
            for _, row in top.head(top_n).iterrows():
                print(f"    {row['query']:<30} (관심도: {row['value']})")


if __name__ == "__main__":
    print("Google Trends 분석 시작...")
    print(f"키워드: {KEYWORDS}\n")

    # 1. 전 세계 관심도
    print("▶ 전 세계 관심도 조회 중...")
    df_global = fetch_interest_over_time(KEYWORDS, geo="")
    print_summary(df_global)
    print_recent(df_global)
    df_global.to_csv("trends_global.csv")
    print("\n  → trends_global.csv 저장 완료")

    time.sleep(2)

    # 2. 한국 관심도
    print("\n▶ 한국 관심도 조회 중...")
    df_kr = fetch_interest_over_time(KEYWORDS, geo="KR")
    print_summary(df_kr)
    df_kr.to_csv("trends_korea.csv")
    print("  → trends_korea.csv 저장 완료")

    time.sleep(2)

    # 3. 연관 검색어
    print("\n▶ 연관 검색어 조회 중...")
    related = fetch_related_queries(KEYWORDS)
    print_related(related)

    print("\n✓ 분석 완료!")
