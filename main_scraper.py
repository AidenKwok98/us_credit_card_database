import asyncio
import json
import os
from datetime import datetime
from chase_spider import scrape_chase_csp
from amex_spider import scrape_amex_gold

async def main():
    print(f"Scraper started at: {datetime.now()}")
    
    # Run both card spiders concurrently
    chase_task = scrape_chase_csp()
    amex_task = scrape_amex_gold()
    
    chase_res, amex_res = await asyncio.gather(chase_task, amex_task)
    
    output_data = {
        "scraped_at": datetime.now().isoformat(),
        "cards": [chase_res, amex_res]
    }
    
    # Ensure the data directory exists
    os.makedirs("data", exist_ok=True)
    
    output_path = "data/cards.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=4, ensure_ascii=False)
        
    print("\nScraping complete! Combined Results:")
    print(json.dumps(output_data, indent=4, ensure_ascii=False))
    print(f"\nSaved results to {output_path}")

if __name__ == "__main__":
    asyncio.run(main())
