"""
이커머스 Top Selling 브랜드/제품 수집
- Amazon US: Beauty Best Sellers
- Olive Young: 베스트 랭킹
"""

import time
import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


# ── Amazon US ─────────────────────────────────────────────────────────────────

def scrape_amazon_beauty(max_items=20):
    """Amazon US Beauty Best Sellers 수집"""
    url = "https://www.amazon.com/Best-Sellers-Beauty/zgbs/beauty/"
    print("  Amazon US 수집 중...")

    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.raise_for_status()
    except Exception as e:
        print(f"  ✗ Amazon 접근 실패: {e}")
        return []

    soup = BeautifulSoup(res.text, "html.parser")
    items = []

    cards = soup.select("div.zg-grid-general-faceout")

    for i, card in enumerate(cards[:max_items], 1):
        title_el = card.select_one("div._cDEzb_p13n-sc-css-line-clamp-3_g3dy1, div._cDEzb_p13n-sc-css-line-clamp-1_1Fn1y")
        rating_el = card.select_one("span.a-icon-alt")
        reviews_el = card.select_one("span.a-size-small")
        link_el = card.select_one("a.a-link-normal.aok-block")

        title = title_el.get_text(strip=True) if title_el else "N/A"
        rating = rating_el.get_text(strip=True).split(" ")[0] if rating_el else "N/A"
        reviews = reviews_el.get_text(strip=True) if reviews_el else "N/A"
        link = "https://amazon.com" + link_el["href"] if link_el and link_el.get("href") else "N/A"

        if title != "N/A":
            items.append({
                "플랫폼": "Amazon US",
                "순위": i,
                "제품명": title[:60],
                "평점": rating,
                "리뷰수": reviews,
                "링크": link,
            })

    print(f"  ✓ Amazon {len(items)}건 수집")
    return items


# ── Olive Young ───────────────────────────────────────────────────────────────

def scrape_oliveyoung_best(max_items=20):
    """Olive Young 베스트 랭킹 수집 (Playwright 사용)"""
    print("  Olive Young 수집 중...")

    try:
        from playwright.sync_api import sync_playwright
        import time as _time

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                locale="ko-KR",
            )
            page = ctx.new_page()
            page.goto("https://www.oliveyoung.co.kr/store/main/main.do", timeout=30000)
            _time.sleep(3)
            page.click("a[href*='getBestList']")
            _time.sleep(4)

            html = page.content()
            browser.close()

        soup = BeautifulSoup(html, "html.parser")
        items = []

        cards = soup.select("div.prd_info")
        for i, card in enumerate(cards[:max_items], 1):
            name_el = card.select_one("p.tx_name")
            brand_el = card.select_one("span.tx_brand")
            price_el = card.select_one("span.tx_cur")
            link_el = card.select_one("a.prd_thumb")

            name = name_el.get_text(strip=True) if name_el else "N/A"
            brand = brand_el.get_text(strip=True) if brand_el else "N/A"
            price = price_el.get_text(strip=True) if price_el else "N/A"
            rank = str(i)
            href = link_el.get("href", "") if link_el else ""
            link = href if href.startswith("http") else ("https://www.oliveyoung.co.kr" + href)

            if name != "N/A":
                items.append({
                    "플랫폼": "Olive Young",
                    "순위": rank,
                    "브랜드": brand,
                    "제품명": name[:60],
                    "가격": price,
                    "링크": link,
                })

        print(f"  ✓ Olive Young {len(items)}건 수집")
        return items

    except Exception as e:
        print(f"  ✗ Olive Young 수집 실패: {e}")
        return []


# ── 메인 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print(f"이커머스 트렌드 수집 시작 ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    print("=" * 60)

    all_items = []

    amazon = scrape_amazon_beauty()
    all_items.extend(amazon)
    time.sleep(2)

    oliveyoung = scrape_oliveyoung_best()
    all_items.extend(oliveyoung)

    if all_items:
        df = pd.DataFrame(all_items)
        print("\n=== Amazon US Top 10 ===")
        amazon_df = df[df["플랫폼"] == "Amazon US"].head(10)
        print(amazon_df[["순위", "제품명", "평점", "리뷰수"]].to_string(index=False))

        print("\n=== Olive Young Top 10 ===")
        oy_df = df[df["플랫폼"] == "Olive Young"].head(10)
        if "브랜드" in oy_df.columns:
            print(oy_df[["순위", "브랜드", "제품명", "가격"]].to_string(index=False))

        df.to_csv("ecommerce_best.csv", index=False, encoding="utf-8-sig")
        print(f"\n→ ecommerce_best.csv 저장 완료 ({len(df)}건)")
    else:
        print("수집된 데이터가 없습니다.")

    print("\n✓ 완료!")
