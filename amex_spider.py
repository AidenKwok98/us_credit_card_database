import asyncio
import re
from datetime import datetime
from playwright.async_api import async_playwright
from playwright_stealth import Stealth

async def scrape_amex_gold() -> dict:
    url = "https://www.americanexpress.com/us/credit-cards/card/gold-card/"
    apply_link = "https://caylet.com/out/amex-gold-referral"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        await Stealth().apply_stealth_async(page)
        
        # Default fallback values for Amex Gold
        points = 60000
        spend = 6000
        timeframe = 6
        annual_fee = 325
        apr_min = 19.49
        apr_max = 28.49
        foreign_tx_fee = 0.0
        
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(4000)
            
            # Using locator to avoid eval restriction error on Amex Gold page
            body_text = await page.locator("body").inner_text()
            
            # 1. Parse Points (e.g. "AS HIGH AS 100,000")
            points_match = re.search(r"(?:AS\s+HIGH\s+AS|Earn)\s+(\d{1,3},\d{3})", body_text, re.IGNORECASE)
            if points_match:
                points = int(points_match.group(1).replace(",", ""))
            else:
                pts_fallback = re.search(r"(\d{2,3},\d{3})\s+Membership\s+Rewards", body_text, re.IGNORECASE)
                if pts_fallback:
                    points = int(pts_fallback.group(1).replace(",", ""))
            
            # 2. Parse Spend Requirement (e.g. "spend $8,000")
            spend_match = re.search(r"spend\s+\$(\d{1,3}(?:,\d{3})*)", body_text, re.IGNORECASE)
            if spend_match:
                spend = int(spend_match.group(1).replace(",", ""))
                
            # 3. Parse Timeframe (e.g. "first 6 months" or "in 6 months")
            timeframe_match = re.search(r"(?:first|within\s+the\s+first)?\s+(\d+)\s+months", body_text, re.IGNORECASE)
            if timeframe_match:
                timeframe = int(timeframe_match.group(1))
                
            # 4. Parse Annual Fee (e.g. "Annual Fee: $325")
            fee_match = re.search(r"Annual\s+Fee:\s+\$(\d+)", body_text, re.IGNORECASE)
            if fee_match:
                annual_fee = int(fee_match.group(1))
                
            # 5. Parse APR Range (e.g. "19.49% to 28.49%")
            apr_match = re.search(r"(\d+\.\d+)%\s*[-–to\s]+\s*(\d+\.\d+)%", body_text, re.IGNORECASE)
            if apr_match:
                apr_min = float(apr_match.group(1))
                apr_max = float(apr_match.group(2))
                
        except Exception as e:
            print(f"Error scraping Amex: {e}")
            
        finally:
            await browser.close()
            
        return {
            "card_id": "amex_gold",
            "bank": "American Express",
            "card_name": "American Express Gold Card",
            "current_offer": {
                "points": points,
                "spend_requirement_usd": spend,
                "timeframe_months": timeframe
            },
            "financials": {
                "annual_fee_usd": annual_fee,
                "apr_min": apr_min,
                "apr_max": apr_max,
                "foreign_transaction_fee_percent": foreign_tx_fee
            },
            "multipliers": {
                "dining": 4,
                "grocery": 4,
                "flights": 3,
                "prepaid_hotels": 5,
                "base": 1
            },
            "last_updated": datetime.now().isoformat() + "Z",
            "apply_link": apply_link
        }

if __name__ == "__main__":
    res = asyncio.run(scrape_amex_gold())
    import json
    print(json.dumps(res, indent=4))
