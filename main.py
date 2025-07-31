import json


def calculate_inflation_from_file(file_path):
    """
    Calculates the overall year-over-year inflation rate for Bangalore
    based on a weighted average of different cost of living categories.

    Args:
        file_path (str): The path to the JSON file containing the cost of living data.

    Returns:
        list: A list of dictionaries, where each dictionary contains the year
              and the calculated overall inflation rate for that year.
    """
    try:
        with open(file_path, "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found.")
        return []
    except json.JSONDecodeError:
        print(
            f"Error: Could not decode JSON from the file '{file_path}'. Please check its format."
        )
        return []

    # Define weights for each category (sum should be 100)
    categories_weights = {
        "rent_per_month": 43,
        "utilities_monthly": 9,
        "restaurants": 8,
        "transportation": 8,
        "drinks_and_coffee": 8,
        "clothing_and_shoes": 7,
        "sports_and_leisure": 5,
        "markets_dairy_and_produce": 4,
        "monthly_pass": 3,
        "markets_meat_and_other": 3,
        "markets_fruits_and_vegetables": 2,
    }

    overall_inflation_results = []

    # Get all unique years from the data and sort them
    all_years = sorted(
        list(
            set(
                item["year"]
                for category_data in data["data"].values()
                for item in category_data
            )
        )
    )

    # Calculate inflation for each category year over year
    category_inflation_rates = {}

    for category_name, category_data_list in data["data"].items():
        # Skip categories not included in weight calculation
        if (
            category_name not in categories_weights
            and category_name != "buy_apartment_price"
            and category_name != "salaries_and_financing"
        ):
            continue

        category_inflation_rates[category_name] = {}
        sorted_category_data = sorted(category_data_list, key=lambda x: x["year"])

        for i in range(1, len(sorted_category_data)):
            current_year_data = sorted_category_data[i]
            previous_year_data = sorted_category_data[i - 1]

            current_year = current_year_data["year"]
            item_inflations = []

            for item_key in current_year_data.keys():
                if item_key != "year":
                    current_price = current_year_data[item_key]
                    previous_price = previous_year_data.get(item_key)

                    if (
                        current_price is not None
                        and previous_price is not None
                        and previous_price != 0
                    ):
                        inflation = (
                            (current_price - previous_price) / previous_price
                        ) * 100
                        item_inflations.append(inflation)

            if item_inflations:
                category_inflation_rates[category_name][current_year] = sum(
                    item_inflations
                ) / len(item_inflations)
            else:
                category_inflation_rates[category_name][
                    current_year
                ] = None  # No data to calculate inflation for this category/year

    # Calculate overall inflation
    for year_index in range(1, len(all_years)):
        current_year = all_years[year_index]
        weighted_inflation_sum = 0
        total_weight_considered = 0

        for category_name, weight in categories_weights.items():
            if current_year in category_inflation_rates.get(category_name, {}):
                inflation_rate = category_inflation_rates[category_name][current_year]
                if inflation_rate is not None:
                    weighted_inflation_sum += inflation_rate * weight
                    total_weight_considered += weight

        if total_weight_considered > 0:
            overall_annual_inflation = weighted_inflation_sum / total_weight_considered
            overall_inflation_results.append(
                {
                    "year": current_year,
                    "overall_inflation_rate_percent": round(
                        overall_annual_inflation, 2
                    ),
                }
            )
        else:
            overall_inflation_results.append(
                {
                    "year": current_year,
                    "overall_inflation_rate_percent": None,  # Not enough valid data for this year across weighted categories
                }
            )

    return overall_inflation_results


if __name__ == "__main__":
    json_file_path = "bangalore_cost_of_living.json"
    inflation_data = calculate_inflation_from_file(json_file_path)

    if inflation_data:
        print(json.dumps(inflation_data, indent=2))
