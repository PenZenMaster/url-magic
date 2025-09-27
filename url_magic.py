"""
Module/Script Name: url_magic.py

Description:
Quick utility to fetch Google CID, Place ID, and Knowledge Graph ID (KG ID) for a business.
Accepts either a Google Maps URL or a business name as input.

Author(s):
Skippy the Magnificent with an eensy weensy bit of help from that filthy monkey, Big G

Created Date:
2025-09-27

Last Modified Date:
2025-09-27

Comments:
- v1.00 initial release
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Dict, Optional
import requests
from bs4 import BeautifulSoup

# === CONFIG ===
def load_api_key() -> str:
    """Load API key from .env file or environment variable."""
    # First try environment variable
    api_key = os.environ.get("GOOGLE_API_KEY")
    if api_key and api_key != "YOUR_API_KEY_HERE":
        return api_key

    # Then try .env file
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        try:
            with open(env_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("GOOGLE_API_KEY=") and not line.startswith("#"):
                        key = line.split("=", 1)[1].strip()
                        if key and key != "YOUR_API_KEY_HERE":
                            return key
        except Exception as e:
            print(f"Warning: Could not read .env file: {e}")

    return "YOUR_API_KEY_HERE"

GOOGLE_API_KEY = load_api_key()


def extract_cid_from_url(url: str) -> Optional[str]:
    """Extracts CID from a Google Maps URL if present."""
    # Pattern 1: Direct cid parameter (most common in business URLs)
    match = re.search(r"cid=(\d+)", url)
    if match:
        return match.group(1)

    # Pattern 2: CID embedded in data parameter (knowledge panel URLs)
    match = re.search(r"1s0x[0-9a-f]+:0x([0-9a-f]+)", url)
    if match:
        # Convert hex to decimal for consistency
        try:
            return str(int(match.group(1), 16))
        except ValueError:
            pass

    # Pattern 3: CID in place_id format conversion (some share links)
    match = re.search(r"!1s0x[0-9a-f]*:0x([0-9a-f]+)", url)
    if match:
        try:
            return str(int(match.group(1), 16))
        except ValueError:
            pass

    return None


def get_place_id(business_name: str) -> Optional[str]:
    """Uses Google Places API to fetch Place ID for a business."""
    if GOOGLE_API_KEY == "YOUR_API_KEY_HERE":
        print("Warning: Google API key not configured. Set GOOGLE_API_KEY environment variable.")
        return None

    endpoint = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
    params = {
        "input": business_name,
        "inputtype": "textquery",
        "fields": "place_id",
        "key": GOOGLE_API_KEY
    }

    try:
        r = requests.get(endpoint, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()

        if "error_message" in data:
            print(f"Google Places API error: {data['error_message']}")
            return None

        if data.get("candidates"):
            return data["candidates"][0]["place_id"]
        else:
            print(f"No Place ID found for: {business_name}")
            return None

    except requests.exceptions.RequestException as e:
        print(f"Error fetching Place ID: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error: {e}")
        return None


def get_kg_id(business_name: str) -> Optional[str]:
    """Scrapes Google Search results for the KG ID."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    url = f"https://www.google.com/search?q={business_name}"

    try:
        r = requests.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        kgmid = None
        for script in soup.find_all("script"):
            if script.string and "kgmid" in script.string:
                match = re.search(r'"kgmid":"(.*?)"', script.string)
                if match:
                    kgmid = match.group(1)
                    break

        if not kgmid:
            print(f"No Knowledge Graph ID found for: {business_name}")

        return kgmid

    except requests.exceptions.RequestException as e:
        print(f"Error fetching Knowledge Graph ID: {e}")
        return None
    except Exception as e:
        print(f"Unexpected error while parsing KG ID: {e}")
        return None


def detect_url_type(url: str) -> str:
    """Detect the type of Google Maps URL provided."""
    if "maps.app.goo.gl" in url or "goo.gl/maps" in url:
        return "short_share_link"
    elif "google.com/maps" in url:
        if "cid=" in url:
            return "direct_cid_url"
        elif "data=" in url and ("1s0x" in url or "!1s0x" in url):
            return "knowledge_panel_url"
        elif "place/" in url:
            return "place_url"
        else:
            return "maps_url_unknown"
    else:
        return "not_maps_url"


def get_entity_ids(input_value: str) -> Dict[str, Optional[str]]:
    """Main function: determines whether input is a URL or business name and fetches IDs."""
    print(f"Processing: {input_value}")

    url_type = detect_url_type(input_value)

    if url_type == "short_share_link":
        print("Detected shortened share link - these don't contain CIDs.")
        print("Please use the full Google Maps URL instead.")
        print("Tip: Open the short link, then copy the full URL from the address bar.")
        return {
            "CID": None, "CID URL": None, "Place ID": None,
            "Place API URL": None, "KG ID": None, "KG URL": None
        }
    elif url_type != "not_maps_url":
        print(f"Detected Google Maps URL ({url_type.replace('_', ' ')}) - extracting CID...")
        cid = extract_cid_from_url(input_value)
        if cid:
            print(f"Found CID: {cid}")
        else:
            print("No CID found in this URL type")
            if url_type == "place_url":
                print("Tip: Click on the business in Google Maps to get the full URL with CID")
        place_id = None
        kg_id = None
    else:
        print("Detected business name - fetching Place ID and KG ID...")
        cid = None
        place_id = get_place_id(input_value)
        kg_id = get_kg_id(input_value)

    return {
        "CID": cid,
        "CID URL": f"https://www.google.com/maps?cid={cid}" if cid else None,
        "Place ID": place_id,
        "Place API URL": f"https://maps.googleapis.com/maps/api/place/details/json?place_id={place_id}&key=YOUR_API_KEY" if place_id else None,
        "KG ID": kg_id,
        "KG URL": f"https://www.google.com/search?kgmid={kg_id}" if kg_id else None,
    }


def create_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser with comprehensive help."""
    parser = argparse.ArgumentParser(
        prog='url_magic.py',
        description='Extract Google CID, Place ID, and Knowledge Graph ID for businesses',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  Interactive mode:
    python url_magic.py

  Direct input - Business name:
    python url_magic.py "McDonald's Times Square"
    python url_magic.py "Starbucks Seattle"

  Direct input - Google Maps URL:
    python url_magic.py "https://www.google.com/maps/place/McDonald's/@40.7580,-73.9855,17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x12345678901234567890!8m2!3d40.7580!4d-73.9855!16s%2Fg%2F12345"

INPUT REQUIREMENTS:
  Business Names:
    - Use specific business names with location for better results
    - Examples: "Apple Store Fifth Avenue", "Tesla Gigafactory Texas"
    - Requires Google Places API key for Place ID lookup

  Google Maps URLs:
    - Copy from Google Maps address bar or "Share" button
    - Must contain CID parameter for extraction
    - Example format: https://www.google.com/maps/place/Name/@lat,lng,zoom/data=...cid=123...

GOOGLE MAPS URL - WHICH URL TO USE:

  [WORKS] Business Detail Page URL (RECOMMENDED):
    - Example: https://www.google.com/maps/place/Business+Name/@lat,lng,zoom/data=...1s0x...0x123...
    - How to get: Search business > Click on business > Copy address bar URL
    - Contains CID embedded in the data parameter

  [WORKS] Direct CID URL:
    - Example: https://www.google.com/maps?cid=1234567890
    - How to get: Sometimes found in business listings or generated by tools

  [FAILS] Short Share Links:
    - Example: https://maps.app.goo.gl/xyz123 or https://goo.gl/maps/abc456
    - These shortened URLs don't contain CIDs
    - Fix: Open the short link, then copy the full URL from address bar

  [FAILS] Basic Place URLs:
    - Example: https://www.google.com/maps/place/Business+Name/@lat,lng,zoom
    - These are search results, not business detail pages
    - Fix: Click on the specific business to get the detailed URL

  STEP-BY-STEP TO GET THE RIGHT URL:
    1. Go to maps.google.com
    2. Search for your business
    3. Click on the business result (not just hover)
    4. Wait for the business details panel to fully load
    5. Copy the URL from your browser's address bar
    6. The URL should be long and contain "data=" with encoded information

API KEY SETUP:
  1. Get Google Places API key:
     https://developers.google.com/maps/documentation/places/web-service/get-api-key
  2. Enable Places API for your project
  3. Configure the key:
     - Edit .env file: GOOGLE_API_KEY=your_key_here, OR
     - Set environment variable: export GOOGLE_API_KEY="your_key"

OUTPUT INFORMATION:
  CID (Customer ID):
    - Google's internal business identifier
    - Used in Google Maps URLs: google.com/maps?cid=123456

  Place ID:
    - Google Places API identifier
    - Used for Google Places API calls

  Knowledge Graph ID (KG ID):
    - Google's knowledge graph identifier
    - Used for Google Search: google.com/search?kgmid=abc123
"""
    )

    parser.add_argument(
        'input',
        nargs='?',
        help='Business name or Google Maps URL (if not provided, will prompt interactively)'
    )

    return parser


def main():
    """Main application entry point."""
    parser = create_parser()
    args = parser.parse_args()

    print("=== URL Magic - Business Entity ID Fetcher ===\n")

    if GOOGLE_API_KEY == "YOUR_API_KEY_HERE":
        print("Note: For Google Places API functionality:")
        print("  1. Edit .env file and add your API key, OR")
        print("  2. Set GOOGLE_API_KEY environment variable")
        print("  3. Use --help for setup instructions\n")

    # Get input from command line argument or interactive prompt
    if args.input:
        test_input = args.input.strip()
    else:
        test_input = input("Enter a business name or Google Maps URL: ").strip()

    if not test_input:
        print("Error: No input provided.")
        parser.print_help()
        sys.exit(1)

    print()
    results = get_entity_ids(test_input)

    print("\n=== Results ===")
    found_any = False
    for k, v in results.items():
        if v:
            print(f"{k}: {v}")
            found_any = True

    if not found_any:
        print("No entity IDs found. Try:")
        print("- Check your input spelling")
        print("- Configure API key in .env file for Place ID lookup")
        print("- Ensure the Google Maps URL contains a CID parameter")
        print("- Use --help for detailed guidance")


if __name__ == "__main__":
    main()
