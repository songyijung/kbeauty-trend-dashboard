"""
K-Beauty 트렌드 대시보드
이커머스 베스트셀러 + Google Trends + YouTube
"""

import os
import time
import json
from datetime import datetime, timedelta
from urllib.request import urlopen
from urllib.parse import urlencode

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from pytrends.request import TrendReq

# ── 설정 ──────────────────────────────────────────────────────────────────────

# 로컬: .env / Streamlit Cloud: st.secrets 둘 다 지원
def _get_secret(key: str) -> str:
    try:
        return st.secrets[key]
    except Exception:
        return os.environ.get(key, "")

YOUTUBE_API_KEY = _get_secret("YOUTUBE_API_KEY")
YOUTUBE_BASE = "https://www.googleapis.com/youtube/v3"
DEFAULT_KEYWORDS = ["올리브영", "olive young", "k-beauty", "korean cosmetic"]

# ── 브랜드 사전 (브랜드명 → 국가) ─────────────────────────────────────────────

BRAND_COUNTRY = {
    # 🇰🇷 한국
    "medicube": "🇰🇷 한국", "biodance": "🇰🇷 한국", "cosrx": "🇰🇷 한국",
    "anua": "🇰🇷 한국", "innisfree": "🇰🇷 한국", "laneige": "🇰🇷 한국",
    "some by mi": "🇰🇷 한국", "beauty of joseon": "🇰🇷 한국",
    "isntree": "🇰🇷 한국", "roundlab": "🇰🇷 한국", "skin1004": "🇰🇷 한국",
    "torriden": "🇰🇷 한국", "axis-y": "🇰🇷 한국", "etude": "🇰🇷 한국",
    "missha": "🇰🇷 한국", "klairs": "🇰🇷 한국", "pyunkang yul": "🇰🇷 한국",
    "tirtir": "🇰🇷 한국", "rom&nd": "🇰🇷 한국", "peripera": "🇰🇷 한국",
    "hero cosmetics": "🇺🇸 미국", "mighty patch": "🇺🇸 미국",
    # 🇺🇸 미국
    "neutrogena": "🇺🇸 미국", "eos": "🇺🇸 미국", "julep": "🇺🇸 미국",
    "cerave": "🇺🇸 미국", "olay": "🇺🇸 미국", "maybelline": "🇺🇸 미국",
    "nyx": "🇺🇸 미국", "e.l.f": "🇺🇸 미국", "covergirl": "🇺🇸 미국",
    "revlon": "🇺🇸 미국", "wet n wild": "🇺🇸 미국", "vaseline": "🇺🇸 미국",
    "dove": "🇺🇸 미국", "stridex": "🇺🇸 미국",
    # 🇫🇷 프랑스
    "la roche-posay": "🇫🇷 프랑스", "vichy": "🇫🇷 프랑스",
    "bioderma": "🇫🇷 프랑스", "nuxe": "🇫🇷 프랑스", "caudalie": "🇫🇷 프랑스",
    # 🇯🇵 일본
    "shiseido": "🇯🇵 일본", "sk-ii": "🇯🇵 일본", "biore": "🇯🇵 일본",
    "rohto": "🇯🇵 일본", "hada labo": "🇯🇵 일본",
    # 🇩🇪 독일
    "nivea": "🇩🇪 독일", "eucerin": "🇩🇪 독일",
}

# ── 제품 카테고리 분류 규칙 ────────────────────────────────────────────────────

CATEGORY_RULES = [
    ("선케어",   ["spf", "sunscreen", "sun cream", "uv", "sunblock"]),
    ("패치",     ["patch", "pimple patch", "acne patch", "hydrocolloid"]),
    ("마스크팩", ["mask", "sheet mask", "overnight mask", "peel off", "sleeping mask"]),
    ("클렌징",   ["cleanser", "cleansing", "wipe", "micellar", "remover", "foam"]),
    ("세럼/앰플",["serum", "ampoule", "essence", "ampule", "peptide serum", "vitamin c"]),
    ("토너/패드",["toner", "toner pad", "pad", "exfoliant", "aha", "bha"]),
    ("크림/보습",["cream", "moisturizer", "moisturising", "lotion", "gel cream", "barrier"]),
    ("아이케어", ["eye cream", "eye patch", "eye gel", "dark circle"]),
    ("립메이크업",["lip", "lipstick", "lip tint", "lip gloss", "lip balm", "lip liner"]),
    ("아이메이크업",["eyeshadow", "mascara", "eyeliner", "brow", "eye shadow"]),
    ("베이스",   ["foundation", "bb cream", "cc cream", "concealer", "primer", "cushion"]),
    ("바디케어", ["body lotion", "body wash", "body cream", "hand cream", "body oil"]),
    ("헤어케어", ["shampoo", "conditioner", "hair mask", "hair oil", "scalp"]),
    ("향수",     ["perfume", "fragrance", "eau de", "cologne"]),
]


def enrich_amazon(df: pd.DataFrame) -> pd.DataFrame:
    """Amazon 데이터에 브랜드·국가·카테고리 컬럼 추가"""
    if df.empty:
        return df
    df = df.copy()

    def extract_brand(name: str) -> str:
        n = name.lower()
        for brand in BRAND_COUNTRY:
            if brand in n:
                return brand.title()
        # 폴백: 첫 단어
        return name.split()[0] if name else "기타"

    def extract_country(name: str) -> str:
        n = name.lower()
        for brand, country in BRAND_COUNTRY.items():
            if brand in n:
                return country
        return "🌐 기타"

    def extract_category(name: str) -> str:
        n = name.lower()
        for cat, kws in CATEGORY_RULES:
            if any(kw in n for kw in kws):
                return cat
        return "기타"

    df["브랜드"] = df["제품명"].apply(extract_brand)
    df["브랜드국가"] = df["제품명"].apply(extract_country)
    df["카테고리"] = df["제품명"].apply(extract_category)
    return df

st.set_page_config(
    page_title="K-Beauty 트렌드",
    page_icon="💄",
    layout="wide",
)

# ── 다크 테마 스타일 ───────────────────────────────────────────────────────────

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; }
    h1 { color: #f472b6; }
    h2, h3 { color: #e2e8f0; }

    /* 인사이트 카드 */
    .insight-card {
        background: rgba(244, 114, 182, 0.08);
        border: 1px solid rgba(244, 114, 182, 0.3);
        border-radius: 12px;
        padding: 1rem 1.4rem;
        margin-bottom: 0.8rem;
        color: #f1f5f9;
        line-height: 1.7;
    }
    .insight-card b { color: #f472b6; }

    /* 집계 메타 배지 */
    .meta-badge {
        background: rgba(255,255,255,0.06);
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 8px;
        padding: 0.4rem 1rem;
        font-size: 0.8rem;
        color: #94a3b8;
        display: inline-block;
        margin-right: 0.5rem;
        margin-bottom: 0.8rem;
    }
</style>
""", unsafe_allow_html=True)

# ── 차트 공통 레이아웃 (다크) ──────────────────────────────────────────────────

DARK_LAYOUT = dict(
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#e2e8f0"),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#e2e8f0")),
)
GRID = dict(gridcolor="rgba(255,255,255,0.08)", zerolinecolor="rgba(255,255,255,0.08)")

# ── 사이드바 ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("🔍 키워드 설정")
    st.caption("쉼표로 구분, 최대 5개")
    raw = st.text_area("키워드", value="\n".join(DEFAULT_KEYWORDS), height=140)
    keywords = [k.strip() for k in raw.replace(",", "\n").split("\n") if k.strip()][:5]

    st.divider()
    period = st.selectbox("조회 기간", ["최근 1개월", "최근 3개월", "최근 6개월", "최근 12개월"], index=3)
    period_map = {"최근 1개월": "today 1-m", "최근 3개월": "today 3-m", "최근 6개월": "today 6-m", "최근 12개월": "today 12-m"}
    timeframe = period_map[period]

    region = st.selectbox("지역", ["전 세계", "한국", "미국", "영국", "일본", "중국", "태국"])
    geo_map = {"전 세계": "", "한국": "KR", "미국": "US", "영국": "GB", "일본": "JP", "중국": "CN", "태국": "TH"}
    geo = geo_map[region]

    st.divider()
    yt_days = st.slider("YouTube 기간 (일)", 3, 30, 7, step=1)
    yt_count = st.slider("키워드당 영상 수", 3, 10, 5)

    run = st.button("🚀 분석 시작", use_container_width=True, type="primary")

# ── 데이터 함수 ────────────────────────────────────────────────────────────────

@st.cache_data(ttl=3600, show_spinner=False)
def get_ecommerce():
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    from ecommerce_trends import scrape_amazon_beauty, scrape_oliveyoung_best
    rows = []
    rows.extend(scrape_amazon_beauty(20))
    rows.extend(scrape_oliveyoung_best(20))
    return pd.DataFrame(rows), datetime.now().strftime("%Y-%m-%d %H:%M")


@st.cache_data(ttl=3600, show_spinner=False)
def get_google_trends(keywords, timeframe, geo):
    pytrends = TrendReq(hl="ko-KR", tz=540)
    pytrends.build_payload(keywords, timeframe=timeframe, geo=geo)
    time.sleep(1)
    df = pytrends.interest_over_time()
    if "isPartial" in df.columns:
        df = df.drop(columns=["isPartial"])
    return df


BEAUTY_KEYWORDS_KR = [
    "올리브영", "메이크업", "스킨케어", "뷰티", "화장품", "립", "파운데이션",
    "세럼", "선크림", "마스크팩", "토너패드", "아이섀도", "k-beauty", "skincare",
]

@st.cache_data(ttl=1800, show_spinner=False)
def get_youtube_trending_beauty(max_results=10):
    """인급동(최근 7일 급상승) 뷰티 영상"""
    since = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for kw in ["뷰티 메이크업", "스킨케어 추천", "올리브영 추천", "k-beauty"]:
        params = {
            "part": "snippet", "q": kw, "type": "video",
            "order": "viewCount", "publishedAfter": since,
            "regionCode": "KR", "relevanceLanguage": "ko",
            "maxResults": 5, "key": YOUTUBE_API_KEY,
        }
        url = f"{YOUTUBE_BASE}/search?{urlencode(params)}"
        try:
            with urlopen(url) as res:
                data = json.loads(res.read())
        except Exception:
            continue
        items = data.get("items", [])
        video_ids = [i["id"].get("videoId") for i in items if i["id"].get("videoId")]
        stats = {}
        if video_ids:
            sp = {"part": "statistics", "id": ",".join(video_ids), "key": YOUTUBE_API_KEY}
            with urlopen(f"{YOUTUBE_BASE}/videos?{urlencode(sp)}") as res:
                sdata = json.loads(res.read())
            stats = {i["id"]: i["statistics"] for i in sdata.get("items", [])}
        for item in items:
            vid = item["id"].get("videoId")
            if not vid:
                continue
            s = item["snippet"]
            st_ = stats.get(vid, {})
            views = int(st_.get("viewCount", 0))
            if views > 10000:  # 1만 이상만
                rows.append({
                    "검색어": kw, "제목": s.get("title", ""),
                    "채널": s.get("channelTitle", ""),
                    "게시일": s.get("publishedAt", "")[:10],
                    "조회수": views,
                    "링크": f"https://youtu.be/{vid}",
                })
        time.sleep(0.3)

    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).drop_duplicates("링크").sort_values("조회수", ascending=False)
    return df.head(max_results)


@st.cache_data(ttl=3600, show_spinner=False)
def get_youtube(keywords, days, max_results):
    since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for kw in keywords:
        params = {"part": "snippet", "q": kw, "type": "video", "order": "viewCount",
                  "publishedAfter": since, "maxResults": max_results, "key": YOUTUBE_API_KEY}
        url = f"{YOUTUBE_BASE}/search?{urlencode(params)}"
        with urlopen(url) as res:
            data = json.loads(res.read())
        items = data.get("items", [])
        video_ids = [i["id"].get("videoId") for i in items if i["id"].get("videoId")]
        stats = {}
        if video_ids:
            sp = {"part": "statistics", "id": ",".join(video_ids), "key": YOUTUBE_API_KEY}
            with urlopen(f"{YOUTUBE_BASE}/videos?{urlencode(sp)}") as res:
                sdata = json.loads(res.read())
            stats = {i["id"]: i["statistics"] for i in sdata.get("items", [])}
        for item in items:
            vid = item["id"].get("videoId")
            if not vid:
                continue
            s = item["snippet"]
            st_ = stats.get(vid, {})
            rows.append({"키워드": kw, "제목": s.get("title", ""), "채널": s.get("channelTitle", ""),
                         "게시일": s.get("publishedAt", "")[:10], "조회수": int(st_.get("viewCount", 0)),
                         "좋아요": int(st_.get("likeCount", 0)), "링크": f"https://youtu.be/{vid}"})
        time.sleep(0.3)
    return pd.DataFrame(rows).sort_values("조회수", ascending=False)


def generate_ec_insights(df_ec):
    """이커머스 데이터 기반 자동 인사이트 생성"""
    insights = []

    df_az = df_ec[df_ec["플랫폼"] == "Amazon US"]
    df_oy = df_ec[df_ec["플랫폼"] == "Olive Young"]

    # Amazon: K-beauty 비율 (enrich 적용)
    if not df_az.empty:
        df_az_e = enrich_amazon(df_az)
        k_count = (df_az_e["브랜드국가"] == "🇰🇷 한국").sum()
        pct = int(k_count / len(df_az_e) * 100)
        top_brand = df_az_e["브랜드"].value_counts().index[0] if not df_az_e.empty else "N/A"
        top_cat = df_az_e["카테고리"].value_counts().index[0] if not df_az_e.empty else "N/A"
        insights.append(
            f"🇺🇸 <b>Amazon US</b>  뷰티 베스트셀러 Top 20 중 "
            f"<b>K-beauty {pct}%</b> 차지. 1위 브랜드: <b>{top_brand}</b>. "
            f"가장 많은 카테고리: <b>{top_cat}</b>."
        )

    # Olive Young: 상위 브랜드
    if not df_oy.empty:
        top_oy = df_oy["브랜드"].value_counts()
        top1 = top_oy.index[0] if len(top_oy) > 0 else "N/A"
        top1_cnt = top_oy.iloc[0] if len(top_oy) > 0 else 0
        # 가격 범위
        prices = df_oy["가격"].str.replace("[^0-9]", "", regex=True).replace("", "0").astype(int)
        avg_price = prices[prices > 0].mean()
        insights.append(
            f"🇰🇷 <b>Olive Young</b>  이번 주 랭킹 1위는 <b>{top1}</b>으로 "
            f"Top 20 내 <b>{top1_cnt}개 제품</b>이 진입해 있습니다. "
            f"평균 가격대는 약 <b>{avg_price:,.0f}원</b>이에요."
        )

    # 공통: 플랫폼 간 교차 브랜드
    if not df_az.empty and not df_oy.empty:
        az_text = " ".join(df_az["제품명"].str.lower().tolist())
        oy_brands_lower = df_oy["브랜드"].str.lower().unique().tolist()
        cross = [b for b in oy_brands_lower if b and b in az_text]
        if cross:
            insights.append(
                f"🔗 <b>크로스 플랫폼</b>  <b>{', '.join(cross[:3])}</b> 브랜드는 "
                f"Amazon US와 Olive Young 양쪽 랭킹에 모두 등장 중입니다. "
                f"글로벌·국내 동시 흥행 중인 브랜드예요."
            )

    return insights


def generate_trends_insights(df):
    """Google Trends 데이터 기반 자동 인사이트 생성"""
    insights = []
    if df.empty:
        return insights

    # 1위 키워드 (평균 기준)
    avg = df.mean().sort_values(ascending=False)
    top_kw = avg.index[0]
    top_val = avg.iloc[0]
    last_kw = avg.index[-1]
    last_val = avg.iloc[-1]

    insights.append(
        f"📊 <b>관심도 1위: {top_kw}</b>  평균 {top_val:.1f}점으로 가장 높은 검색 관심도를 기록했어요. "
        f"반면 <b>{last_kw}</b>는 {last_val:.1f}점으로 가장 낮아요. "
        f"숫자는 0~100의 상대 지수로, <b>절대 검색량이 아니라 '비율'</b>임을 참고하세요."
    )

    # 최근 4주 vs 이전 4주 모멘텀
    if len(df) >= 8:
        recent = df.tail(4).mean()
        prior = df.iloc[-8:-4].mean()
        rising = [(kw, recent[kw] - prior[kw]) for kw in df.columns if recent[kw] - prior[kw] > 5]
        falling = [(kw, prior[kw] - recent[kw]) for kw in df.columns if prior[kw] - recent[kw] > 5]

        if rising:
            rising_str = ", ".join([f"<b>{kw}</b> (+{d:.0f})" for kw, d in sorted(rising, key=lambda x: -x[1])])
            insights.append(f"📈 <b>상승 중</b>  최근 4주 기준 관심도가 오르고 있는 키워드: {rising_str}. 콘텐츠 및 마케팅 반응을 확인해볼 시점이에요.")
        if falling:
            falling_str = ", ".join([f"<b>{kw}</b> (-{d:.0f})" for kw, d in sorted(falling, key=lambda x: -x[1])])
            insights.append(f"📉 <b>하락 중</b>  최근 4주 기준 관심도가 줄어든 키워드: {falling_str}. 검색 트렌드가 식고 있는 신호일 수 있어요.")

    # 피크 시점
    peak_info = []
    for kw in df.columns:
        peak_date = df[kw].idxmax()
        peak_val = df[kw].max()
        if peak_val > 50:
            peak_info.append(f"<b>{kw}</b>: {peak_date.strftime('%Y-%m-%d')} ({peak_val:.0f}점)")
    if peak_info:
        insights.append(f"🏔️ <b>피크 시점</b>  " + " / ".join(peak_info) + ". 해당 시점의 이슈나 마케팅 캠페인과 연결해보세요.")

    return insights


# ── 헤더 ──────────────────────────────────────────────────────────────────────

st.title("💄 K-Beauty 트렌드 대시보드")
st.caption(f"이커머스 베스트셀러 · Google Trends · YouTube  |  {datetime.now().strftime('%Y-%m-%d %H:%M')} 기준")
st.divider()

if not run:
    st.info("👈 왼쪽 사이드바에서 키워드를 입력하고 **분석 시작**을 눌러주세요.")
    st.stop()

# ── 1. 이커머스 베스트셀러 (최상단) ───────────────────────────────────────────

st.subheader("🛒 이커머스 베스트셀러")

with st.spinner("이커머스 데이터 수집 중... (약 15초)"):
    try:
        df_ec, ec_collected_at = get_ecommerce()
    except Exception as e:
        st.error(f"이커머스 수집 오류: {e}")
        df_ec, ec_collected_at = pd.DataFrame(), ""

if not df_ec.empty:
    # 집계 메타 정보
    st.markdown(
        f'<span class="meta-badge">📅 수집일시: {ec_collected_at}</span>'
        f'<span class="meta-badge">🇺🇸 Amazon US — 실시간 Beauty Best Sellers</span>'
        f'<span class="meta-badge">🇰🇷 Olive Young — 실시간 판매 랭킹</span>',
        unsafe_allow_html=True,
    )

    # 자동 인사이트
    insights = generate_ec_insights(df_ec)
    for insight in insights:
        st.markdown(f'<div class="insight-card">💡 {insight}</div>', unsafe_allow_html=True)

    # ── Amazon US ──────────────────────────────────────────────────────────────
    st.markdown("### 🇺🇸 Amazon US  Beauty Best Sellers")
    df_az_raw = df_ec[df_ec["플랫폼"] == "Amazon US"].copy()
    df_az = enrich_amazon(df_az_raw)

    if not df_az.empty:
        # 리뷰수 숫자 변환 (차트용)
        df_az["리뷰수_n"] = df_az["리뷰수"].astype(str).str.replace(",", "").str.strip().apply(
            lambda x: int(x) if x.isdigit() else 0
        )

        # 국가별 요약 카드
        country_counts = df_az["브랜드국가"].value_counts()
        c_cols = st.columns(min(len(country_counts), 5))
        for col, (country, cnt) in zip(c_cols, country_counts.items()):
            with col:
                st.metric(country, f"{cnt}개", f"{cnt/len(df_az)*100:.0f}%")

        col_chart1, col_chart2 = st.columns([2, 1])

        with col_chart1:
            # 리뷰수 Top10 (국가별 색상)
            top10 = df_az.head(10).copy()
            fig_az = px.bar(
                top10, x="리뷰수_n", y="제품명", orientation="h",
                color="브랜드국가",
                hover_data={"브랜드": True, "카테고리": True, "평점": True, "리뷰수_n": False},
                text="리뷰수",
            )
            fig_az.update_traces(textposition="outside", textfont=dict(color="#e2e8f0"))
            fig_az.update_layout(
                height=400, margin=dict(l=0, r=90, t=30, b=0),
                title=dict(text="Top 10  (리뷰 수 기준)", font=dict(color="#e2e8f0", size=13)),
                yaxis=dict(autorange="reversed", **GRID, tickfont=dict(color="#cbd5e1")),
                xaxis=dict(**GRID, title="리뷰 수", tickfont=dict(color="#94a3b8")),
                **DARK_LAYOUT,
            )
            fig_az.update_layout(legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#e2e8f0")))
            st.plotly_chart(fig_az, use_container_width=True)

        with col_chart2:
            # 카테고리 분포
            cat_counts = df_az["카테고리"].value_counts().reset_index()
            cat_counts.columns = ["카테고리", "수"]
            fig_cat = px.bar(
                cat_counts, x="수", y="카테고리", orientation="h",
                color="수", color_continuous_scale="Purples", text="수",
            )
            fig_cat.update_traces(textposition="outside", textfont=dict(color="#e2e8f0"))
            fig_cat.update_layout(
                height=400, margin=dict(l=0, r=40, t=30, b=0),
                coloraxis_showscale=False,
                title=dict(text="카테고리 분포", font=dict(color="#e2e8f0", size=13)),
                yaxis=dict(autorange="reversed", **GRID, tickfont=dict(color="#cbd5e1")),
                xaxis=dict(**GRID, tickfont=dict(color="#94a3b8")),
                **DARK_LAYOUT,
            )
            st.plotly_chart(fig_cat, use_container_width=True)

        # 원본 랭킹 테이블
        st.caption("📋 원본 랭킹")
        st.dataframe(
            df_az_raw[["순위", "제품명", "평점", "리뷰수", "링크"]],
            use_container_width=True, hide_index=True,
            column_config={"링크": st.column_config.LinkColumn("링크")},
        )

        # 분류 테이블 (별도)
        st.caption("🏷️ 브랜드 / 국가 / 카테고리 분류")
        st.dataframe(
            df_az[["순위", "브랜드", "브랜드국가", "카테고리"]],
            use_container_width=True, hide_index=True,
        )

    st.divider()

    # ── Olive Young ────────────────────────────────────────────────────────────
    st.markdown("### 🇰🇷 Olive Young  판매 랭킹")
    df_oy = df_ec[df_ec["플랫폼"] == "Olive Young"].copy()

    if not df_oy.empty:
        brand_cnt = df_oy["브랜드"].value_counts().reset_index()
        brand_cnt.columns = ["브랜드", "랭킹 진입 수"]
        fig_oy = px.bar(
            brand_cnt, x="랭킹 진입 수", y="브랜드", orientation="h",
            color="랭킹 진입 수", color_continuous_scale="Pinkyl", text="랭킹 진입 수",
        )
        fig_oy.update_traces(textposition="outside", textfont=dict(color="#e2e8f0"))
        fig_oy.update_layout(
            height=max(250, len(brand_cnt) * 36),
            margin=dict(l=0, r=40, t=10, b=0),
            coloraxis_showscale=False,
            yaxis=dict(autorange="reversed", **GRID, tickfont=dict(color="#cbd5e1")),
            xaxis=dict(**GRID, tickfont=dict(color="#94a3b8")),
            **DARK_LAYOUT,
        )
        st.plotly_chart(fig_oy, use_container_width=True)
        st.dataframe(
            df_oy[["순위", "브랜드", "제품명", "가격", "링크"]],
            use_container_width=True, hide_index=True,
            column_config={"링크": st.column_config.LinkColumn("링크")},
        )

    st.divider()

    # ── 브랜드 비교 ────────────────────────────────────────────────────────────
    st.markdown("### 📊 플랫폼 간 브랜드 비교")
    st.caption("Amazon US와 Olive Young에 동시 등장하는 브랜드를 확인하세요")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**🇺🇸 Amazon Top 브랜드**")
        if not df_az.empty:
            az_b = df_az["브랜드"].value_counts().head(10).reset_index()
            az_b.columns = ["브랜드", "제품 수"]
            az_b["브랜드국가"] = az_b["브랜드"].apply(
                lambda b: next((v for k, v in BRAND_COUNTRY.items() if k in b.lower()), "🌐 기타")
            )
            st.dataframe(az_b, use_container_width=True, hide_index=True)

    with col2:
        st.markdown("**🇰🇷 Olive Young Top 브랜드**")
        if not df_oy.empty:
            oy_b = df_oy["브랜드"].value_counts().head(10).reset_index()
            oy_b.columns = ["브랜드", "랭킹 진입 수"]
            st.dataframe(oy_b, use_container_width=True, hide_index=True)

    # 교차 브랜드
    if not df_az.empty and not df_oy.empty:
        az_brands_set = set(df_az["브랜드"].str.lower().unique())
        oy_brands_set = set(df_oy["브랜드"].str.lower().unique())
        cross = az_brands_set & oy_brands_set - {"기타"}
        if cross:
            st.markdown(f"**🔗 양쪽 동시 랭킹 브랜드**: {', '.join(sorted(cross))}")
        else:
            st.caption("현재 두 플랫폼 공통 브랜드 없음")

st.divider()

# ── 2. Google Trends ───────────────────────────────────────────────────────────

st.subheader(f"📈 Google 검색 관심도  ({region} · {period})")

with st.spinner("Google Trends 데이터 불러오는 중..."):
    try:
        df_trends = get_google_trends(tuple(keywords), timeframe, geo)
    except Exception as e:
        st.error(f"Google Trends 오류: {e}")
        df_trends = pd.DataFrame()

if not df_trends.empty:
    # 인사이트
    trends_insights = generate_trends_insights(df_trends)
    for insight in trends_insights:
        st.markdown(f'<div class="insight-card">💡 {insight}</div>', unsafe_allow_html=True)

    # 해석 가이드 (접이식)
    with st.expander("📖 이 지표 어떻게 읽나요?"):
        st.markdown("""
**Google Trends 수치(0~100)는 상대 관심도 지수예요.**

| 수치 | 의미 |
|---|---|
| **100** | 조회 기간 내 관심도가 가장 높았던 시점 |
| **50** | 최고점 대비 절반 수준의 관심도 |
| **0** | 검색량이 너무 적거나 데이터 없음 |

**이럴 때 유용해요**
- 여러 키워드의 상대적 인기를 비교할 때
- 특정 키워드가 오르는지 내리는지 방향을 볼 때
- 국가별로 어디서 관심이 높은지 볼 때

**이럴 때는 한계가 있어요**
- 실제 검색량(몇 건인지)은 알 수 없어요
- "요즘 뜨는 화장품"처럼 긴 문장형 키워드는 0으로 나와요
- 단독으로 쓰기보다 이커머스 랭킹, YouTube와 함께 봐야 해요
        """)

    # 요약 지표 카드
    cols = st.columns(len(df_trends.columns))
    for col, kw in zip(cols, df_trends.columns):
        avg = df_trends[kw].mean()
        peak = df_trends[kw].max()
        with col:
            st.metric(label=kw, value=f"{avg:.1f}", delta=f"최고 {peak:.0f}")

    fig = go.Figure()
    colors = px.colors.qualitative.Pastel
    for i, kw in enumerate(df_trends.columns):
        color = colors[i % len(colors)]
        fig.add_trace(go.Scatter(
            x=df_trends.index, y=df_trends[kw], name=kw, mode="lines",
            line=dict(width=2.5, color=color),
            fill="tozeroy",
            fillcolor=color.replace("rgb", "rgba").replace(")", ",0.07)"),
        ))
    fig.update_layout(
        height=380, margin=dict(l=0, r=0, t=20, b=0),
        yaxis=dict(range=[0, 105], **GRID, tickfont=dict(color="#94a3b8")),
        xaxis=dict(**GRID, tickfont=dict(color="#94a3b8")),
        hovermode="x unified",
        **DARK_LAYOUT,
    )
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02,
                                  bgcolor="rgba(0,0,0,0)", font=dict(color="#e2e8f0")))
    st.plotly_chart(fig, use_container_width=True)

    avg_df = df_trends.mean().reset_index()
    avg_df.columns = ["키워드", "평균 관심도"]
    avg_df = avg_df.sort_values("평균 관심도", ascending=True)
    fig2 = px.bar(avg_df, x="평균 관심도", y="키워드", orientation="h",
                  color="평균 관심도", color_continuous_scale="RdPu", text="평균 관심도")
    fig2.update_traces(texttemplate="%{text:.1f}", textposition="outside",
                       textfont=dict(color="#e2e8f0"))
    fig2.update_layout(
        height=220, margin=dict(l=0, r=60, t=10, b=0), coloraxis_showscale=False,
        xaxis=dict(**GRID, tickfont=dict(color="#94a3b8")),
        yaxis=dict(**GRID, tickfont=dict(color="#cbd5e1")),
        **DARK_LAYOUT,
    )
    st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ── 3. YouTube ─────────────────────────────────────────────────────────────────

st.subheader(f"🎬 YouTube 뷰티 영상")

if not YOUTUBE_API_KEY:
    st.warning("YOUTUBE_API_KEY가 없습니다. .env 파일을 확인하세요.")
else:
    tab_trending, tab_keyword = st.tabs(["🔥 인급동 뷰티 (최근 7일)", f"🔍 키워드 검색 (최근 {yt_days}일)"])

    with tab_trending:
        st.caption("최근 7일 내 게시된 뷰티 관련 급상승 영상 (조회수 1만 이상)")
        with st.spinner("인급동 뷰티 영상 불러오는 중..."):
            try:
                df_trending = get_youtube_trending_beauty()
            except Exception as e:
                st.error(f"인급동 오류: {e}")
                df_trending = pd.DataFrame()

        if not df_trending.empty:
            fig_tr = px.bar(
                df_trending.head(10), x="조회수", y="제목", orientation="h",
                color="조회수", color_continuous_scale="Oranges",
                hover_data=["채널", "게시일"], text="조회수",
            )
            fig_tr.update_traces(texttemplate="%{text:,.0f}", textposition="outside",
                                 textfont=dict(color="#e2e8f0"))
            fig_tr.update_layout(
                height=380, margin=dict(l=0, r=90, t=10, b=0),
                coloraxis_showscale=False,
                yaxis=dict(autorange="reversed", **GRID, tickfont=dict(color="#cbd5e1")),
                xaxis=dict(**GRID, tickfont=dict(color="#94a3b8")),
                **DARK_LAYOUT,
            )
            st.plotly_chart(fig_tr, use_container_width=True)
            display_tr = df_trending[["제목", "채널", "게시일", "조회수", "링크"]].copy()
            display_tr["조회수"] = display_tr["조회수"].apply(lambda x: f"{x:,}")
            st.dataframe(display_tr, use_container_width=True, hide_index=True,
                         column_config={"링크": st.column_config.LinkColumn("링크")})
        else:
            st.info("최근 7일 내 급상승 뷰티 영상을 찾지 못했습니다.")

    with tab_keyword:
        st.caption(f"키워드별 최근 {yt_days}일 인기 영상 (조회수 순)")
        with st.spinner("YouTube 데이터 불러오는 중..."):
            try:
                df_yt = get_youtube(tuple(keywords), yt_days, yt_count)
            except Exception as e:
                st.error(f"YouTube API 오류: {e}")
                df_yt = pd.DataFrame()

        if not df_yt.empty:
            kw_tabs = st.tabs([f"📌 {kw}" for kw in keywords] + ["전체"])
            for tab, kw in zip(kw_tabs, keywords + ["전체"]):
                with tab:
                    subset = df_yt if kw == "전체" else df_yt[df_yt["키워드"] == kw]
                    if subset.empty:
                        st.info("결과가 없습니다.")
                        continue
                    top5 = subset.head(5)
                    fig3 = px.bar(
                        top5, x="조회수", y="제목", orientation="h",
                        color="조회수", color_continuous_scale="Pinkyl",
                        hover_data=["채널", "게시일", "좋아요"], text="조회수",
                    )
                    fig3.update_traces(texttemplate="%{text:,.0f}", textposition="outside",
                                       textfont=dict(color="#e2e8f0"))
                    fig3.update_layout(
                        height=300, margin=dict(l=0, r=80, t=10, b=0),
                        coloraxis_showscale=False,
                        yaxis=dict(autorange="reversed", **GRID, tickfont=dict(color="#cbd5e1")),
                        xaxis=dict(**GRID, tickfont=dict(color="#94a3b8")),
                        **DARK_LAYOUT,
                    )
                    st.plotly_chart(fig3, use_container_width=True)
                    display = subset[["제목", "채널", "게시일", "조회수", "좋아요", "링크"]].copy()
                    display["조회수"] = display["조회수"].apply(lambda x: f"{x:,}")
                    display["좋아요"] = display["좋아요"].apply(lambda x: f"{x:,}")
                    st.dataframe(display, use_container_width=True, hide_index=True,
                                 column_config={"링크": st.column_config.LinkColumn("링크")})
