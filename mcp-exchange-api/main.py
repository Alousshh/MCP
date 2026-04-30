from fastapi import FastAPI
from playwright.sync_api import sync_playwright
import pandas as pd
from io import StringIO

app = FastAPI()

URL = "https://www.cbe.org.eg/en/economic-research/statistics/cbe-exchange-rates"

WANTED = {
    "US Dollar",
    "Euro",
    "Pound Sterling",
    "Swiss Franc",
    "Japanese Yen 100",
    "Saudi Riyal",
    "Kuwaiti Dinar",
    "UAE Dirham",
    "Chinese Yuan"
}


# -------------------------
# SCRAPER (FIXED)
# -------------------------
def scrape_cbe():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox"]
        )

        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            )
        )

        page = context.new_page()

        page.goto(URL, wait_until="domcontentloaded", timeout=60000)

        # 🔥 أهم fix هنا
        page.wait_for_timeout(5000)

        # نستنى بدل table حاجة مضمونة
        page.wait_for_function(
            "document.body.innerText.includes('Currency')"
        )

        html = page.content()
        browser.close()

        return html


# -------------------------
# PARSER
# -------------------------
def parse(html: str):
    tables = pd.read_html(StringIO(html))

    target = None

    for t in tables:
        if t.astype(str).apply(
            lambda c: c.str.contains("Dollar", case=False, na=False)
        ).any().any():
            target = t
            break

    if target is None:
        return None

    target.columns = ["Currency", "Buy", "Sell"]
    target["Currency"] = target["Currency"].astype(str).str.strip()

    result = target[target["Currency"].isin(WANTED)]

    return result.to_dict(orient="records")


# -------------------------
# API
# -------------------------
@app.get("/tools/get_exchange_rate")
def get_exchange_rate():
    try:
        html = scrape_cbe()

        data = parse(html)

        if not data:
            return {
                "status": "error",
                "message": "Table found but parsing failed"
            }

        return {
            "status": "success",
            "source": "CBE",
            "data": data
        }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }
