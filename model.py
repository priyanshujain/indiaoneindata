import json
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime

class BangaloreInflationCalculator:
    """
    Calculate inflation rates for Indian metro cities based on Bangalore cost of living data.
    Uses weighted allocation based on actual spending patterns.
    """
    
    def __init__(self, json_file_path: str):
        """
        Initialize with Bangalore cost of living JSON data.
        
        Args:
            json_file_path (str): Path to the Bangalore cost of living JSON file
        """
        self.allocation = {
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
            "markets_fruits_and_vegetables": 2
        }
        
        # Representative items for each category to track inflation
        self.category_items = {
            "rent_per_month": "apartment_1_bedroom_in_city_centre",
            "utilities_monthly": "basic_electricity_heating_cooling_water_garbage_for_85m2_apartment",
            "restaurants": "meal_inexpensive_restaurant",
            "transportation": "gasoline_1_liter",
            "drinks_and_coffee": "cappuccino_regular",
            "clothing_and_shoes": "one_pair_of_jeans_levis_501_or_similar",
            "sports_and_leisure": "fitness_club_monthly_fee_for_1_adult",
            "markets_dairy_and_produce": "milk_regular_1_liter",
            "monthly_pass": "monthly_pass_regular_price",
            "markets_meat_and_other": "chicken_fillets_1kg",
            "markets_fruits_and_vegetables": "rice_white_1kg"
        }
        
        self.data = self._load_data(json_file_path)
        self.processed_data = self._process_data()
    
    def _load_data(self, json_file_path: str) -> Dict:
        """Load and validate JSON data."""
        try:
            with open(json_file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            print(f"✓ Successfully loaded data for {data['city']}")
            return data
        except FileNotFoundError:
            raise FileNotFoundError(f"Could not find file: {json_file_path}")
        except json.JSONDecodeError:
            raise ValueError(f"Invalid JSON format in file: {json_file_path}")
    
    def _process_data(self) -> pd.DataFrame:
        """Process raw data into a structured DataFrame."""
        processed_rows = []
        
        for category, items_list in self.data['data'].items():
            if category in self.category_items:
                item_name = self.category_items[category]
                
                for year_data in items_list:
                    if item_name in year_data and year_data[item_name] is not None:
                        processed_rows.append({
                            'year': year_data['year'],
                            'category': category,
                            'item': item_name,
                            'price': year_data[item_name],
                            'weight': self.allocation[category]
                        })
        
        df = pd.DataFrame(processed_rows)
        df = df.sort_values(['category', 'year']).reset_index(drop=True)
        print(f"✓ Processed {len(df)} data points across {df['year'].nunique()} years")
        return df
    
    def calculate_yoy_inflation(self) -> pd.DataFrame:
        """Calculate year-over-year inflation rates for each category."""
        inflation_data = []
        
        for category in self.processed_data['category'].unique():
            cat_data = self.processed_data[self.processed_data['category'] == category].copy()
            cat_data = cat_data.sort_values('year')
            
            for i in range(1, len(cat_data)):
                current_price = cat_data.iloc[i]['price']
                previous_price = cat_data.iloc[i-1]['price']
                current_year = cat_data.iloc[i]['year']
                
                yoy_inflation = ((current_price - previous_price) / previous_price) * 100
                
                inflation_data.append({
                    'year': current_year,
                    'category': category,
                    'yoy_inflation': yoy_inflation,
                    'weight': cat_data.iloc[i]['weight'],
                    'current_price': current_price,
                    'previous_price': previous_price
                })
        
        return pd.DataFrame(inflation_data)
    
    def calculate_cagr(self, start_year: int = None, end_year: int = None) -> pd.DataFrame:
        """
        Calculate Compound Annual Growth Rate (CAGR) for each category.
        
        Args:
            start_year (int): Starting year (default: earliest available)
            end_year (int): Ending year (default: latest available)
        """
        years_available = sorted(self.processed_data['year'].unique())
        start_year = start_year or years_available[0]
        end_year = end_year or years_available[-1]
        
        cagr_results = []
        
        for category in self.processed_data['category'].unique():
            cat_data = self.processed_data[self.processed_data['category'] == category]
            
            start_data = cat_data[cat_data['year'] == start_year]
            end_data = cat_data[cat_data['year'] == end_year]
            
            if len(start_data) > 0 and len(end_data) > 0:
                start_price = start_data.iloc[0]['price']
                end_price = end_data.iloc[0]['price']
                years = end_year - start_year
                
                if years > 0 and start_price > 0:
                    cagr = (((end_price / start_price) ** (1/years)) - 1) * 100
                    total_increase = ((end_price - start_price) / start_price) * 100
                    
                    cagr_results.append({
                        'category': category,
                        'start_year': start_year,
                        'end_year': end_year,
                        'start_price': start_price,
                        'end_price': end_price,
                        'cagr': cagr,
                        'total_increase': total_increase,
                        'weight': self.allocation[category]
                    })
        
        return pd.DataFrame(cagr_results)
    
    def calculate_weighted_inflation(self, inflation_df: pd.DataFrame) -> pd.DataFrame:
        """Calculate weighted average inflation by year."""
        weighted_inflation = []
        
        for year in inflation_df['year'].unique():
            year_data = inflation_df[inflation_df['year'] == year]
            
            # Calculate weighted average
            total_weight = year_data['weight'].sum()
            if total_weight > 0:
                weighted_avg = (year_data['yoy_inflation'] * year_data['weight']).sum() / total_weight
                
                weighted_inflation.append({
                    'year': year,
                    'weighted_inflation': weighted_avg,
                    'categories_count': len(year_data)
                })
        
        return pd.DataFrame(weighted_inflation)
    
    def generate_inflation_report(self, start_year: int = None, end_year: int = None) -> Dict:
        """
        Generate comprehensive inflation report.
        
        Args:
            start_year (int): Analysis start year
            end_year (int): Analysis end year
        """
        # Calculate metrics
        yoy_inflation = self.calculate_yoy_inflation()
        cagr_data = self.calculate_cagr(start_year, end_year)
        weighted_inflation = self.calculate_weighted_inflation(yoy_inflation)
        
        # Summary statistics
        years_range = f"{start_year or self.processed_data['year'].min()}-{end_year or self.processed_data['year'].max()}"
        
        report = {
            'analysis_period': years_range,
            'city': self.data['city'],
            'currency': self.data['currency'],
            'data_points': len(self.processed_data),
            'categories_analyzed': len(self.allocation),
            'allocation_weights': self.allocation,
            'cagr_by_category': cagr_data.to_dict('records'),
            'weighted_average_cagr': (cagr_data['cagr'] * cagr_data['weight']).sum() / cagr_data['weight'].sum(),
            'yoy_inflation': yoy_inflation.to_dict('records'),
            'weighted_inflation_by_year': weighted_inflation.to_dict('records'),
            'highest_inflation_categories': cagr_data.nlargest(3, 'cagr')[['category', 'cagr', 'total_increase']].to_dict('records'),
            'lowest_inflation_categories': cagr_data.nsmallest(3, 'cagr')[['category', 'cagr', 'total_increase']].to_dict('records')
        }
        
        return report
    
    def print_summary_report(self, start_year: int = None, end_year: int = None):
        """Print a formatted summary report."""
        report = self.generate_inflation_report(start_year, end_year)
        
        print("=" * 60)
        print(f"BANGALORE INFLATION ANALYSIS REPORT")
        print("=" * 60)
        print(f"City: {report['city']}")
        print(f"Period: {report['analysis_period']}")
        print(f"Data Points: {report['data_points']}")
        print(f"Categories: {report['categories_analyzed']}")
        
        print(f"\n📊 WEIGHTED AVERAGE INFLATION RATE: {report['weighted_average_cagr']:.2f}% CAGR")
        
        print(f"\n🔺 HIGHEST INFLATION CATEGORIES:")
        for i, cat in enumerate(report['highest_inflation_categories'], 1):
            print(f"  {i}. {cat['category'].replace('_', ' ').title()}: {cat['cagr']:.2f}% CAGR (+{cat['total_increase']:.0f}% total)")
        
        print(f"\n🔻 LOWEST INFLATION CATEGORIES:")
        for i, cat in enumerate(report['lowest_inflation_categories'], 1):
            print(f"  {i}. {cat['category'].replace('_', ' ').title()}: {cat['cagr']:.2f}% CAGR (+{cat['total_increase']:.0f}% total)")
        
        print(f"\n💰 ALLOCATION WEIGHTS:")
        for category, weight in sorted(report['allocation_weights'].items(), key=lambda x: x[1], reverse=True):
            print(f"  {category.replace('_', ' ').title()}: {weight}%")
        
        print("\n" + "=" * 60)
    
    def plot_inflation_trends(self, save_path: str = None):
        """Create visualization of inflation trends."""
        yoy_inflation = self.calculate_yoy_inflation()
        weighted_inflation = self.calculate_weighted_inflation(yoy_inflation)
        
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
        
        # 1. Category-wise CAGR
        cagr_data = self.calculate_cagr()
        cagr_sorted = cagr_data.sort_values('cagr', ascending=True)
        
        bars = ax1.barh(cagr_sorted['category'], cagr_sorted['cagr'])
        ax1.set_xlabel('CAGR (%)')
        ax1.set_title('Inflation Rate by Category (CAGR)', fontweight='bold')
        ax1.grid(axis='x', alpha=0.3)
        
        # Color bars by inflation level
        for i, bar in enumerate(bars):
            if cagr_sorted.iloc[i]['cagr'] > 8:
                bar.set_color('#d32f2f')  # Red for high inflation
            elif cagr_sorted.iloc[i]['cagr'] > 5:
                bar.set_color('#ff9800')  # Orange for medium inflation
            else:
                bar.set_color('#4caf50')  # Green for low inflation
        
        # 2. Weighted inflation over time
        if len(weighted_inflation) > 1:
            ax2.plot(weighted_inflation['year'], weighted_inflation['weighted_inflation'], 
                    marker='o', linewidth=2, markersize=6)
            ax2.set_xlabel('Year')
            ax2.set_ylabel('Weighted Inflation (%)')
            ax2.set_title('Weighted Average Inflation Over Time', fontweight='bold')
            ax2.grid(True, alpha=0.3)
        
        # 3. Allocation pie chart
        allocation_df = pd.DataFrame(list(self.allocation.items()), columns=['Category', 'Weight'])
        allocation_df = allocation_df.sort_values('Weight', ascending=False)
        
        colors = plt.cm.Set3(np.linspace(0, 1, len(allocation_df)))
        wedges, texts, autotexts = ax3.pie(allocation_df['Weight'], labels=None, autopct='%1.0f%%',
                                          colors=colors, startangle=90)
        ax3.set_title('Spending Allocation by Category', fontweight='bold')
        
        # Add legend
        ax3.legend(wedges, [cat.replace('_', ' ').title() for cat in allocation_df['Category']], 
                  loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
        
        # 4. Price evolution for top categories
        top_categories = cagr_data.nlargest(5, 'weight')['category'].tolist()
        
        for category in top_categories:
            cat_data = self.processed_data[self.processed_data['category'] == category]
            if len(cat_data) > 1:
                ax4.plot(cat_data['year'], cat_data['price'], 
                        marker='o', label=category.replace('_', ' ').title(), linewidth=2)
        
        ax4.set_xlabel('Year')
        ax4.set_ylabel('Price (INR)')
        ax4.set_title('Price Evolution - Major Categories', fontweight='bold')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"✓ Chart saved to {save_path}")
        
        plt.show()
    
    def export_results(self, output_file: str = 'inflation_analysis.json'):
        """Export analysis results to JSON file."""
        report = self.generate_inflation_report()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Analysis results exported to {output_file}")
        return output_file


def main():
    """Example usage of the BangaloreInflationCalculator."""
    
    # Initialize calculator
    calculator = BangaloreInflationCalculator('bangalore_cost_of_living.json')
    
    # Generate and print summary report
    calculator.print_summary_report(2011, 2024)
    
    # Create visualizations
    calculator.plot_inflation_trends('bangalore_inflation_analysis.png')
    
    # Export detailed results
    calculator.export_results('bangalore_inflation_results.json')
    
    # Calculate custom period inflation
    print(f"\nCustom Analysis: 2020-2024 (Post-COVID)")
    calculator.print_summary_report(2020, 2024)


if __name__ == "__main__":
    main()