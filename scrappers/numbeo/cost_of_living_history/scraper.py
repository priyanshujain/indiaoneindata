"""Numbeo cost of living history scraper."""

import csv
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

import click
import requests
from bs4 import BeautifulSoup

from ..schema import CostOfLivingSchema


# Table ID to category mapping
TABLE_CATEGORY_MAPPING = {
    "tier_1": "restaurants",
    "tier_2": "drinks_and_coffee", 
    "tier_3": "markets_dairy_and_produce",
    "tier_4": "markets_fruits_and_vegetables",
    "tier_5": "markets_meat_and_other",
    "tier_6": "rent_per_month",
    "tier_7": "buy_apartment_price",
    "tier_8": "salaries_and_financing",
    "tier_9": "transportation",
    "tier_10": "transportation",  # monthly_pass gets merged with transportation
    "tier_14": "salaries_and_financing",  # mortgage rate gets merged with salaries
    "tier_15": "utilities_monthly",
    "tier_16": "sports_and_leisure", 
    "tier_18": "clothing_and_shoes"
}


def load_cities_csv() -> List[Dict[str, str]]:
    """Load cities from CSV file."""
    cities_file = Path(__file__).parent / "cities.csv"
    cities = []
    
    with open(cities_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            cities.append(row)
    
    return cities


def check_existing_data(city: str, year: int) -> bool:
    """Check if data already exists for city and year."""
    output_dir = Path("data/numbeo") / str(year)
    output_file = output_dir / f"{city}.json"
    return output_file.exists()


def create_output_dirs(year: int) -> None:
    """Create output directories if they don't exist."""
    output_dir = Path("data/numbeo") / str(year)
    output_dir.mkdir(parents=True, exist_ok=True)


def should_process_year(city: str, year: int) -> bool:
    """Determine if we should process this year for the city."""
    current_year = datetime.now().year
    
    # Always update current year
    if year == current_year:
        return True
    
    # Skip previous years if data exists (incremental updates)
    if year < current_year and check_existing_data(city, year):
        return False
    
    return True


def clean_field_name(text: str) -> str:
    """Convert table header text to field name."""
    text = text.lower().strip()
    text = text.replace(' ', '_')
    text = text.replace(',', '')
    text = text.replace('(', '').replace(')', '')
    text = text.replace('-', '_')
    text = text.replace('.', '')
    text = text.replace('%', 'percentages')
    text = text.replace('/', '_')
    text = text.replace('&', 'and')
    
    # Handle specific cases
    replacements = {
        'meal_inexpensive_restaurant': 'meal_inexpensive_restaurant',
        'meal_for_2_people_mid_range_restaurant_three_course': 'meal_for_2_mid_range_restaurant_three_course',
        'mcmeal_at_mcdonalds_or_equivalent_combo_meal': 'mcmeal_at_mcdonalds_or_equivalent_combo_meal'
    }
    
    for old, new in replacements.items():
        if old in text:
            text = text.replace(old, new)
    
    return text


def parse_price_value(value_str: str) -> Optional[float]:
    """Parse price value from string, return None for missing data."""
    if not value_str or value_str.strip() in ['-', '', 'N/A']:
        return None
    
    try:
        # Remove currency symbols and spaces
        cleaned = value_str.replace('₹', '').replace(',', '').strip()
        return float(cleaned)
    except (ValueError, AttributeError):
        return None


def parse_html_tables(html_content: str) -> Dict[str, List[Dict[str, Any]]]:
    """Parse HTML tables and extract data."""
    soup = BeautifulSoup(html_content, 'html.parser')
    parsed_data = {}
    
    for table_id, category in TABLE_CATEGORY_MAPPING.items():
        table = soup.find('table', {'id': table_id})
        if not table:
            print(f"Warning: Table {table_id} not found")
            continue
        
        # Get headers
        header_row = table.find('thead').find('tr') if table.find('thead') else None
        if not header_row:
            print(f"Warning: No header found for table {table_id}")
            continue
        
        headers = []
        for th in header_row.find_all('th'):
            header_text = th.get_text().strip()
            if header_text.lower() != 'year':
                headers.append(clean_field_name(header_text))
        
        # Get data rows
        tbody = table.find('tbody')
        if not tbody:
            print(f"Warning: No tbody found for table {table_id}")
            continue
        
        rows = []
        for tr in tbody.find_all('tr'):
            cells = tr.find_all(['td', 'th'])
            if len(cells) < 2:
                continue
            
            year_text = cells[0].get_text().strip()
            try:
                year = int(year_text)
            except ValueError:
                continue
            
            row_data = {"year": year}
            
            for i, header in enumerate(headers):
                if i + 1 < len(cells):
                    value_text = cells[i + 1].get_text().strip()
                    value = parse_price_value(value_text)
                    row_data[header] = value
                else:
                    row_data[header] = None
            
            rows.append(row_data)
        
        if rows:
            if category in parsed_data:
                # Merge data for categories that have multiple tables
                existing_data = {item["year"]: item for item in parsed_data[category]}
                for row in rows:
                    year = row["year"]
                    if year in existing_data:
                        existing_data[year].update({k: v for k, v in row.items() if k != "year"})
                    else:
                        existing_data[year] = row
                
                parsed_data[category] = list(existing_data.values())
            else:
                parsed_data[category] = rows
    
    return parsed_data



def save_city_data(raw_data: Dict[str, List[Dict[str, Any]]], city_name: str) -> None:
    """Save city data organized by year."""
    # Get all years from the data
    all_years = set()
    for category_data in raw_data.values():
        for item in category_data:
            all_years.add(item["year"])
    
    # Save data for each year
    for year in sorted(all_years):
        if not should_process_year(city_name, year):
            continue
            
        create_output_dirs(year)
        
        year_data = {
            "currency": "INR",
            "data": {}
        }
        
        # Filter data for this specific year and remove year field
        for category, year_list in raw_data.items():
            year_items = [item for item in year_list if item["year"] == year]
            if year_items:
                # Remove year field since it's redundant
                clean_items = [{k: v for k, v in item.items() if k != "year"} for item in year_items]
                year_data["data"][category] = clean_items
        
        if year_data["data"]:  # Only save if we have data for this year
            output_file = Path("data/numbeo") / str(year) / f"{city_name}.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(year_data, f, indent=2, ensure_ascii=False)
            print(f"✓ Saved {city_name} data for {year}")


def scrape_city(city_name: str, url: str) -> Optional[Dict[str, Any]]:
    """Scrape cost of living data for a single city."""
    print(f"Scraping {city_name}...")
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Parse HTML tables
        raw_data = parse_html_tables(response.text)
        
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
@click.option('--city', help='Scrape specific city')
@click.option('--all', 'scrape_all', is_flag=True, help='Scrape all cities')
@click.option('--force', is_flag=True, help='Force update existing data')
def main(city: Optional[str], scrape_all: bool, force: bool):
    """Numbeo cost of living history scraper."""
    
    if not city and not scrape_all:
        print("Please specify --city <name> or --all")
        return
    
    cities = load_cities_csv()
    
    if city:
        # Find specific city
        city_data = next((c for c in cities if c['city'].lower() == city.lower()), None)
        if not city_data:
            print(f"City '{city}' not found in cities.csv")
            return
        cities_to_process = [city_data]
    else:
        cities_to_process = cities
    
    for city_info in cities_to_process:
        city_name = city_info['city']
        url = city_info['history_url']
        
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