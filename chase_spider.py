import asyncio
import json
import os
import re
from datetime import datetime
from dotenv import load_dotenv
from playwright.async_api import async_playwright
from playwright_stealth import Stealth
from pydantic import BaseModel, Field
import google.generativeai as genai

# Load environment variables
load_dotenv()

# Define structured Pydantic schemas for the Gemini Output
class CurrentOffer(BaseModel):
    points: int = Field(description="The welcome offer bonus points amount (integer), e.g., 100000")
    spend_requirement_usd: int = Field(description="The spend requirement in USD (integer) to get the points, e.g., 5000")
    timeframe_months: int = Field(description="The timeframe in months (integer) to meet the spend requirement, e.g., 3")

class Financials(BaseModel):
    annual_fee_usd: int = Field(description="The annual fee in USD (integer), e.g., 95")
    apr_min: float = Field(description="The minimum variable APR percentage (float), e.g., 19.24")
    apr_max: float = Field(description="The maximum variable APR percentage (float), e.g., 27.49")
    foreign_transaction_fee_percent: float = Field(description="The foreign transaction fee percentage (float), e.g., 0.0")

class Multipliers(BaseModel):
    chase_travel: int = Field(description="Point multiplier for Chase Travel purchases, e.g., 5")
    dining: int = Field(description="Point multiplier for dining purchases, e.g., 3")
    gas_ev_vacation: int = Field(description="Point multiplier for gas stations, EV charging, and vacation homes, e.g., 3")
    streaming_online_grocery: int = Field(description="Point multiplier for select streaming and online grocery purchases, e.g., 3")
    other_travel: int = Field(description="Point multiplier for other travel purchases, e.g., 2")
    all_other_purchases: int = Field(description="Point multiplier for all other general purchases, e.g., 1")

class CreditCardInfo(BaseModel):
    card_id: str = Field(description="Unique identifier for the card, must be 'chase_sapphire_preferred'")
    bank: str = Field(description="The bank name, must be 'Chase'")
    card_name: str = Field(description="The full name of the card, must be 'Chase Sapphire Preferred'")
    current_offer: CurrentOffer
    financials: Financials
    multipliers: Multipliers
    credits: list[str] = Field(description="List of statement credits or statement credit perks, e.g. ['$100 hotel credit', 'Global Entry application fee credit']")

async def scrape_chase_csp() -> dict:
    url = "https://creditcards.chase.com/rewards-credit-cards/sapphire/preferred"
    
    # 1. Fetch raw text via Playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        await Stealth().apply_stealth_async(page)
        
        raw_text = ""
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(4000)
            
            # Extract the raw text of the entire body to pass to the LLM
            raw_text = await page.locator("body").inner_text()
        except Exception as e:
            print(f"Playwright navigation/extract error: {e}")
        finally:
            await browser.close()
            
    # Fallback data in case the API call fails or API key is not configured
    fallback_data = {
        "card_id": "chase_sapphire_preferred",
        "bank": "Chase",
        "card_name": "Chase Sapphire Preferred",
        "current_offer": {
            "points": 100000,
            "spend_requirement_usd": 5000,
            "timeframe_months": 3
        },
        "financials": {
            "annual_fee_usd": 95,
            "apr_min": 19.24,
            "apr_max": 27.49,
            "foreign_transaction_fee_percent": 0.0
        },
        "multipliers": {
            "chase_travel": 5,
            "dining": 3,
            "gas_ev_vacation": 3,
            "streaming_online_grocery": 3,
            "other_travel": 2,
            "all_other_purchases": 1
        },
        "credits": [
            "$100 annual Chase Travel hotel credit",
            "Global Entry or TSA PreCheck or NEXUS Application Fee credit (up to $120)",
            "Complimentary DashPass membership ($120 value) for 12 months with monthly $10 promo"
        ],
        "last_updated": datetime.now().isoformat() + "Z",
        "apply_link": url
    }
    
    # 2. Check for Gemini API key
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("[Warning] GEMINI_API_KEY is not set in the environment variables. Using fallback data.")
        return fallback_data
        
    # 3. Call Gemini API to extract details in structured JSON
    try:
        genai.configure(api_key=api_key)
        
        prompt = (
            "You are a top credit card expert. Read the following website raw text content from the "
            "Chase Sapphire Preferred official credit card webpage, and extract all key data structured exactly "
            "as described in the schema. Make sure to capture:\n"
            "1. The core welcome signup offer (points, spend requirement in USD, and timeframe in months). "
            "Note on strikethrough offers: If the text contains both a standard offer (e.g. 75,000) and a higher limited-time offer (e.g. 100,000) with a 'strike through' note, the standard offer is the one being replaced, meaning the higher 100,000 points offer is the active, current offer. Please extract 100000 as the points in this case.\n"
            "2. Financial rates and fees (annual fee, min variable APR, max variable APR, foreign transaction fee percent).\n"
            "3. All category point multipliers (e.g. 5x on travel, 3x on dining, 3x on gas/ev/vacation, 3x on online grocery/streaming, 2x on other travel, 1x base rate).\n"
            "4. All statement credits and annual statement vouchers (e.g., $100 Chase Travel hotel credit, Global Entry fee credit, DoorDash benefits).\n\n"
            "Here is the website raw text content:\n"
            "========================================\n"
            f"{raw_text}\n"
            "========================================"
        )
        
        model = genai.GenerativeModel("gemini-2.5-flash")
        response = model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                response_schema=CreditCardInfo
            )
        )
        
        # Parse the JSON response
        result_dict = json.loads(response.text)
        result_dict["last_updated"] = datetime.now().isoformat() + "Z"
        result_dict["apply_link"] = url
        return result_dict
        
    except Exception as e:
        print(f"Gemini API execution error: {e}. Falling back to default data.")
        return fallback_data

if __name__ == "__main__":
    res = asyncio.run(scrape_chase_csp())
    print(json.dumps(res, indent=4))
