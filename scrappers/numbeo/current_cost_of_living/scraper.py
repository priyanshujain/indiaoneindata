"""Numbeo current cost of living scraper."""

import csv
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any

import click
import requests
from bs4 import BeautifulSoup

from ..schema import CostOfLivingSchema


# CSS selectors for different sections
SECTION_SELECTORS = {
    "restaurants": ".new_bar_left .restaurant_prices",
    "markets": ".new_bar_left .market_prices",
    "transportation": ".new_bar_left .transportation_prices",
    "utilities": ".new_bar_left .utilities_prices",
    "sports_leisure": ".new_bar_left .sports_leisure_prices",
    "clothing": ".new_bar_left .clothing_prices",
    "rent": ".new_bar_left .rent_prices",
    "buy_apartment": ".new_bar_left .buy_apartment_prices",
    "salaries": ".new_bar_left .salaries_prices",
}


def load_cities_csv() -> List[Dict[str, str]]:
    """Load cities from CSV file."""
    cities_file = Path(__file__).parent / "cities.csv"
    cities = []

    with open(cities_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cities.append(row)

    return cities


def create_output_dirs() -> None:
    """Create output directories if they don't exist."""
    output_dir = Path("data/numbeo/2025")
    output_dir.mkdir(parents=True, exist_ok=True)


def clean_field_name(text: str) -> str:
    """Convert table row text to field name."""
    text = text.lower().strip()

    # Remove extra whitespace and normalize
    text = " ".join(text.split())

    # Replace characters
    text = text.replace(" ", "_")
    text = text.replace(",", "")
    text = text.replace("(", "").replace(")", "")
    text = text.replace("-", "_")
    text = text.replace(".", "")
    text = text.replace("%", "percentages")
    text = text.replace("/", "_")
    text = text.replace("&", "and")
    text = text.replace("'", "")
    text = text.replace('"', "")
    text = text.replace(":", "")
    text = text.replace("?", "")
    text = text.replace("+", "")

    # Handle specific numbeo patterns
    text = text.replace("₹", "")
    text = text.replace("inr", "")

    # Clean up multiple underscores
    while "__" in text:
        text = text.replace("__", "_")

    # Remove leading/trailing underscores
    text = text.strip("_")

    return text


def parse_price_value(value_str: str) -> Optional[float]:
    """Parse price value from string, return None for missing data."""
    if not value_str or value_str.strip() in ["-", "", "N/A", "?"]:
        return None

    try:
        # Remove currency symbols, commas, and spaces
        cleaned = value_str.replace("₹", "").replace(",", "").replace(" ", "").strip()

        # Handle range values (take average)
        if "-" in cleaned:
            parts = cleaned.split("-")
            if len(parts) == 2:
                try:
                    low = float(parts[0])
                    high = float(parts[1])
                    return (low + high) / 2
                except ValueError:
                    pass

        return float(cleaned)
    except (ValueError, AttributeError):
        return None


def map_to_schema_categories(
    raw_data: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Map scraped data to schema categories."""
    schema_data = {}

    # Direct mapping for categories that match
    direct_mapping = {
        "restaurants": "restaurants",
        "transportation": "transportation",
        "utilities": "utilities_monthly",
        "sports_leisure": "sports_and_leisure",
        "clothing": "clothing_and_shoes",
        "rent": "rent_per_month",
        "buy_apartment": "buy_apartment_price",
        "salaries": "salaries_and_financing",
    }

    # Handle markets category - split into subcategories
    if "markets" in raw_data:
        markets_data = raw_data["markets"][0]

        # Define field mappings for different market subcategories
        dairy_produce_fields = {
            "milk_regular_1_liter",
            "loaf_of_fresh_white_bread_500g",
            "eggs_regular_12",
            "water_15_liter_bottle",
            "domestic_beer_05_liter_bottle",
            "imported_beer_033_liter_bottle",
        }

        fruits_vegetables_fields = {
            "apples_1kg",
            "oranges_1kg",
            "potato_1kg",
            "lettuce_1_head",
            "rice_white_1kg",
            "tomato_1kg",
            "banana_1kg",
            "onion_1kg",
        }

        meat_other_fields = {
            "local_cheese_1kg",
            "bottle_of_wine_mid_range",
            "chicken_fillets_1kg",
            "buffalo_round_1kg_or_equivalent_back_leg_red_meat",
        }

        # Create subcategory data
        dairy_produce_data = {
            k: v for k, v in markets_data.items() if k in dairy_produce_fields
        }
        fruits_vegetables_data = {
            k: v for k, v in markets_data.items() if k in fruits_vegetables_fields
        }
        meat_other_data = {
            k: v for k, v in markets_data.items() if k in meat_other_fields
        }

        if dairy_produce_data:
            schema_data["markets_dairy_and_produce"] = [dairy_produce_data]
        if fruits_vegetables_data:
            schema_data["markets_fruits_and_vegetables"] = [fruits_vegetables_data]
        if meat_other_data:
            schema_data["markets_meat_and_other"] = [meat_other_data]

    # Handle drinks from restaurants category
    if "restaurants" in raw_data:
        restaurants_data = raw_data["restaurants"][0]

        # Extract drink fields
        drink_fields = {
            "domestic_beer_05_liter_draught",
            "imported_beer_033_liter_bottle",
            "coke_pepsi_033_liter_bottle",
            "water_033_liter_bottle",
            "cappuccino_regular",
        }

        # Split restaurants and drinks
        drinks_data = {k: v for k, v in restaurants_data.items() if k in drink_fields}
        restaurant_only_data = {
            k: v for k, v in restaurants_data.items() if k not in drink_fields
        }

        if restaurant_only_data:
            schema_data["restaurants"] = [restaurant_only_data]
        if drinks_data:
            schema_data["drinks_and_coffee"] = [drinks_data]

    # Handle other direct mappings
    for raw_category, items in raw_data.items():
        if raw_category in direct_mapping:
            schema_category = direct_mapping[raw_category]
            if (
                schema_category not in schema_data
            ):  # Don't override if already processed
                schema_data[schema_category] = items

    return schema_data


def parse_cost_of_living_data(soup: BeautifulSoup) -> Dict[str, List[Dict[str, Any]]]:
    """Parse the cost of living data from the current page structure."""
    parsed_data = {}

    # Find the main table
    main_table = soup.find("table", class_="data_wide_table")
    if not main_table:
        return parsed_data

    rows = main_table.find_all("tr")
    current_category = None
    current_items = {}

    for row in rows:
        cells = row.find_all(["td", "th"])

        # Check if this is a category header (has TH with category name and "Edit")
        if (
            len(cells) >= 2
            and cells[0].name == "th"
            and cells[1].get_text().strip() == "Edit"
        ):
            # Save previous category if exists
            if current_category and current_items:
                parsed_data[current_category] = [current_items]

            # Start new category
            category_text = cells[0].get_text().strip()
            current_category = determine_category(category_text)
            current_items = {}
            continue

        # Parse data rows (TD elements with item name and price)
        if len(cells) >= 2 and cells[0].name == "td":
            item_name = cells[0].get_text().strip()
            price_text = cells[1].get_text().strip()

            if item_name and current_category and price_text != "Edit":
                field_name = clean_field_name(item_name)
                price_value = parse_price_value(price_text)

                if field_name:
                    current_items[field_name] = price_value

    # Save last category
    if current_category and current_items:
        parsed_data[current_category] = [current_items]

    return parsed_data


def determine_category(category_text: str) -> str:
    """Determine category based on section header text."""
    text = category_text.lower()

    if "restaurant" in text:
        return "restaurants"
    elif "market" in text and ("dairy" in text or "produce" in text):
        return "markets_general"
    elif "market" in text and ("fruit" in text or "vegetable" in text):
        return "markets_fruits_vegetables"
    elif "market" in text and ("meat" in text or "other" in text):
        return "markets_meat_other"
    elif "rent" in text:
        return "rent"
    elif "buy" in text or "apartment" in text:
        return "buy_apartment"
    elif "salary" in text or "financing" in text:
        return "salaries"
    elif "transport" in text:
        return "transportation"
    elif "utilities" in text:
        return "utilities"
    elif "sport" in text or "leisure" in text:
        return "sports_leisure"
    elif "clothing" in text or "shoes" in text:
        return "clothing"
    elif "drink" in text or "coffee" in text:
        return "drinks_coffee"
    else:
        return clean_field_name(category_text)


def save_city_data(raw_data: Dict[str, List[Dict[str, Any]]], city_name: str) -> None:
    """Save city data for 2025."""
    create_output_dirs()

    # Map to schema categories
    schema_data = map_to_schema_categories(raw_data)

    year_data = {"currency": "INR", "data": schema_data}

    # Validate against schema
    schema = CostOfLivingSchema()
    if not schema.validate_against_baseline(year_data):
        print(f"⚠️  Warning: {city_name} data validation failed")

    output_file = Path("data/numbeo/2025") / f"{city_name}.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(year_data, f, indent=2, ensure_ascii=False)
    print(f"✓ Saved {city_name} data for 2025")


def scrape_city(city_name: str, url: str) -> Optional[Dict[str, Any]]:
    """Scrape current cost of living data for a single city."""
    print(f"Scraping {city_name}...")

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }

        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        # Parse HTML
        soup = BeautifulSoup(response.text, "html.parser")
        raw_data = parse_cost_of_living_data(soup)

        if not raw_data:
            print(f"✗ No data found for {city_name}")
            return None

        return raw_data

    except requests.RequestException as e:
        print(f"✗ Error fetching data for {city_name}: {e}")
        return None
    except Exception as e:
        print(f"✗ Error processing data for {city_name}: {e}")
        return None


@click.command()
@click.option("--city", help="Scrape specific city")
@click.option("--all", "scrape_all", is_flag=True, help="Scrape all cities")
def main(city: Optional[str], scrape_all: bool):
    """Numbeo current cost of living scraper."""

    if not city and not scrape_all:
        print("Please specify --city <name> or --all")
        return

    cities = load_cities_csv()

    if city:
        # Find specific city
        city_data = next((c for c in cities if c["city"].lower() == city.lower()), None)
        if not city_data:
            print(f"City '{city}' not found in cities.csv")
            return
        cities_to_process = [city_data]
    else:
        cities_to_process = cities

    for city_info in cities_to_process:
        city_name = city_info["city"]
        url = city_info["current_url"]

        # Scrape city data
        raw_data = scrape_city(city_name, url)

        if raw_data:
            save_city_data(raw_data, city_name)
        else:
            print(f"Skipping {city_name} - no data available")

        # Respectful delay between requests
        if len(cities_to_process) > 1:
            print("Waiting 3 seconds...")
            time.sleep(3)

    print("Scraping completed!")


if __name__ == "__main__":
    main()
