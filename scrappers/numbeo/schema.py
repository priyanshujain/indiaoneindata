"""Data validation schema for Numbeo cost of living data."""

from typing import Dict, List, Optional, Any


class CostOfLivingSchema:
    """Schema model for cost of living data validation."""
    
    EXPECTED_CATEGORIES = {
        "restaurants": [
            "meal_inexpensive_restaurant",
            "meal_for_2_mid_range_restaurant_three_course", 
            "mcmeal_at_mcdonalds_or_equivalent_combo_meal"
        ],
        "drinks_and_coffee": [
            "domestic_beer_0_5_liter_draught",
            "imported_beer_0_33_liter_bottle",
            "coke_pepsi_0_33_liter_bottle",
            "water_0_33_liter_bottle",
            "cappuccino_regular"
        ],
        "markets_dairy_and_produce": [
            "milk_regular_1_liter",
            "loaf_of_fresh_white_bread_500g",
            "eggs_regular_12",
            "water_1_5_liter_bottle",
            "domestic_beer_0_5_liter_bottle",
            "imported_beer_0_33_liter_bottle"
        ],
        "markets_fruits_and_vegetables": [
            "apples_1kg",
            "oranges_1kg", 
            "potato_1kg",
            "lettuce_1_head",
            "rice_white_1kg",
            "tomato_1kg",
            "banana_1kg",
            "onion_1kg"
        ],
        "markets_meat_and_other": [
            "local_cheese_1kg",
            "bottle_of_wine_mid_range",
            "cigarettes_20_pack_marlboro",
            "chicken_fillets_1kg",
            "beef_round_1kg_or_equivalent_back_leg_red_meat"
        ],
        "rent_per_month": [
            "apartment_1_bedroom_in_city_centre",
            "apartment_1_bedroom_outside_of_centre",
            "apartment_3_bedrooms_in_city_centre",
            "apartment_3_bedrooms_outside_of_centre"
        ],
        "buy_apartment_price": [
            "price_per_square_meter_to_buy_apartment_in_city_centre",
            "price_per_square_meter_to_buy_apartment_outside_of_centre"
        ],
        "salaries_and_financing": [
            "average_monthly_net_salary_after_tax",
            "mortgage_interest_rate_percentages_yearly_20_years_fixed_rate"
        ],
        "transportation": [
            "one_way_ticket_local_transport",
            "gasoline_1_liter",
            "monthly_pass_regular_price"
        ],
        "utilities_monthly": [
            "basic_electricity_heating_cooling_water_garbage_for_85m2_apartment",
            "internet_60_mbps_or_more_unlimited_data_cable_adsl",
            "mobile_phone_monthly_plan_with_calls_and_10gb_data"
        ],
        "sports_and_leisure": [
            "fitness_club_monthly_fee_for_1_adult",
            "tennis_court_rent_1_hour_on_weekend",
            "cinema_international_release_1_seat"
        ],
        "clothing_and_shoes": [
            "one_pair_of_jeans_levis_501_or_similar",
            "one_summer_dress_in_a_chain_store_zara_h_and_m",
            "one_pair_of_nike_running_shoes_mid_range",
            "one_pair_of_men_leather_business_shoes"
        ]
    }
    
    def get_expected_schema(self) -> Dict[str, List[str]]:
        """Return the expected data schema."""
        return self.EXPECTED_CATEGORIES
    
    def validate_data_structure(self, data: Dict[str, Any]) -> bool:
        """Validate that data matches expected structure."""
        if not isinstance(data, dict):
            return False
        
        required_fields = {"currency", "data"}
        if not all(field in data for field in required_fields):
            return False
        
        if not isinstance(data["data"], dict):
            return False
        
        for category, items in data["data"].items():
            if not isinstance(items, list):
                return False
                
            for item_data in items:
                if not isinstance(item_data, dict):
                    return False
        
        return True
    
    def validate_category_data(self, category: str, item_data: Dict[str, Any]) -> bool:
        """Validate data for a specific category item. All fields can be null."""
        if category in self.EXPECTED_CATEGORIES:
            for field, value in item_data.items():
                if value is not None:
                    if not isinstance(value, (int, float)):
                        return False
        return True
    
    def validate_against_baseline(self, data: Dict[str, Any]) -> bool:
        """Validate data structure against baseline schema."""
        if not self.validate_data_structure(data):
            return False
        
        for category, item_list in data["data"].items():
            for item_data in item_list:
                if not self.validate_category_data(category, item_data):
                    print(f"Warning: Invalid data in category {category}")
                    return False
        
        return True