import os
import csv
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime
import re

class DataParser:
    """Parse CSV files for predictions and historical data"""
    
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.outputs_dir = self.base_path / "outputs"
        self.past_results_dir = self.base_path / "past-results"
    
    def get_latest_predictions(self) -> Tuple[List[Dict], str]:
        """Load the most recent predictions CSV"""
        if not self.outputs_dir.exists():
            return [], None
        
        # Prefer top_24_predictions.csv as it has the correct format
        top_24_path = self.outputs_dir / "top_24_predictions.csv"
        if top_24_path.exists():
            return self._parse_predictions_csv(top_24_path), "top_24_predictions.csv"

        top_12_path = self.outputs_dir / "top_12_predictions.csv"
        if top_12_path.exists():
            return self._parse_predictions_csv(top_12_path), "top_12_predictions.csv"
        
        # Alternatively check for top_10_predictions.csv
        top_10_path = self.outputs_dir / "top_10_predictions.csv"
        if top_10_path.exists():
            return self._parse_predictions_csv(top_10_path), "top_10_predictions.csv"
        
        # Fall back to timestamped prediction files
        prediction_files = sorted(
            self.outputs_dir.glob("predictions_*.csv"),
            key=lambda x: x.stat().st_mtime,
            reverse=True
        )
        
        if prediction_files:
            return self._parse_predictions_csv(prediction_files[0]), prediction_files[0].name
        
        return [], None
    
    def _parse_predictions_csv(self, filepath: Path) -> List[Dict]:
        """Parse a predictions CSV file - supports multiple formats"""
        predictions = []
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    try:
                        # Determine which format the CSV uses
                        is_new_format = 'NUMBER_1' in row  # top_12_predictions.csv format
                        
                        if is_new_format:
                            # Format: RANK, NUMBER_1-5, BONUS_BALL, DISTANCE
                            distance = float(row.get('DISTANCE', 0.0)) if row.get('DISTANCE', '').strip() else 0.0
                            pred = {
                                'rank': int(row.get('RANK', 0)) if row.get('RANK', '').strip() else 0,
                                'combination_id': int(row.get('COMBINATION_ID', 0)) if row.get('COMBINATION_ID', '').strip() else 0,
                                'number_1': int(row.get('NUMBER_1', 0)) if row.get('NUMBER_1', '').strip() else 0,
                                'number_2': int(row.get('NUMBER_2', 0)) if row.get('NUMBER_2', '').strip() else 0,
                                'number_3': int(row.get('NUMBER_3', 0)) if row.get('NUMBER_3', '').strip() else 0,
                                'number_4': int(row.get('NUMBER_4', 0)) if row.get('NUMBER_4', '').strip() else 0,
                                'number_5': int(row.get('NUMBER_5', 0)) if row.get('NUMBER_5', '').strip() else 0,
                                'bonus_ball': int(row.get('BONUS_BALL', 0)) if row.get('BONUS_BALL', '').strip() else 0,
                                'formatted_numbers': row.get('FORMATTED_NUMBERS', ''),
                                'distance': distance,
                                'confidence_interval': self._calculate_confidence(distance, i)
                            }
                        else:
                            # Format: model, draw_number, n1-n5, bonus, numbers_str
                            pred = {
                                'rank': int(row.get('draw_number', i+1)) if row.get('draw_number', '').strip() else i+1,
                                'combination_id': i + 1,
                                'number_1': int(row.get('n1', 0)) if row.get('n1', '').strip() else 0,
                                'number_2': int(row.get('n2', 0)) if row.get('n2', '').strip() else 0,
                                'number_3': int(row.get('n3', 0)) if row.get('n3', '').strip() else 0,
                                'number_4': int(row.get('n4', 0)) if row.get('n4', '').strip() else 0,
                                'number_5': int(row.get('n5', 0)) if row.get('n5', '').strip() else 0,
                                'bonus_ball': int(row.get('bonus', 0)) if row.get('bonus', '').strip() else 0,
                                'formatted_numbers': row.get('numbers_str', ''),
                                'distance': 0.0,  # No distance in this format
                                'confidence_interval': 0.5  # Default confidence
                            }
                        
                        predictions.append(pred)
                        if i == 0:  # Debug first row
                            print(f"First row parsed from {filepath.name}: {pred}")
                    except Exception as row_err:
                        print(f"Error parsing row {i} in {filepath.name}: {row_err}, row data: {dict(row)}")
        except Exception as e:
            print(f"Error parsing {filepath}: {e}")
        
        print(f"Parsed {len(predictions)} predictions from {filepath.name}")
        return predictions
    
    @staticmethod
    def _calculate_confidence(distance: float, rank: int) -> float:
        """Calculate confidence interval based on distance and rank
        
        Distance closer to 0 = higher confidence
        Better rank (lower number) = higher confidence
        Range: 0.0 to 1.0
        """
        # Inverse distance confidence: smaller distance = higher confidence
        distance_confidence = max(0.0, 1.0 - (distance / 100.0)) if distance > 0 else 1.0
        
        # Rank confidence: better ranks get higher confidence
        rank_confidence = max(0.5, 1.0 - (rank / 50.0))
        
        # Combine: weight distance more (60%) than rank (40%)
        combined_confidence = (distance_confidence * 0.6) + (rank_confidence * 0.4)
        
        return round(min(1.0, combined_confidence), 4)
    
    def get_prediction_history(self) -> List[Tuple[str, str]]:
        """Get list of all prediction files with timestamps"""
        history = []
        
        if not self.outputs_dir.exists():
            return history
        
        # Parse timestamped prediction files
        for f in self.outputs_dir.glob("predictions_*.csv"):
            try:
                # Extract timestamp from filename (predictions_YYYYMMDD_HHMMSS.csv)
                match = re.search(r'predictions_(\d{8})_(\d{6})', f.name)
                if match:
                    date_str = match.group(1)
                    time_str = match.group(2)
                    formatted_time = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]} {time_str[:2]}:{time_str[2:4]}:{time_str[4:6]}"
                    history.append((f.name, formatted_time, str(f)))
            except Exception as e:
                print(f"Error processing {f.name}: {e}")
        
        # Sort by timestamp descending
        history.sort(key=lambda x: x[1], reverse=True)
        
        # Also add top_12_predictions.csv if it exists
        top_12_path = self.outputs_dir / "top_12_predictions.csv"
        if top_12_path.exists():
            stat_info = top_12_path.stat()
            mod_time = datetime.fromtimestamp(stat_info.st_mtime)
            formatted_time = mod_time.strftime("%Y-%m-%d %H:%M:%S")
            history.insert(0, ("top_12_predictions.csv", formatted_time, str(top_12_path)))
        
        return history
    
    def get_cleaned_data(self) -> List[Dict]:
        """Load historical lottery data for statistics"""
        cleaned_file = self.outputs_dir / "cleaned_lottery_data.csv"
        data = []
        
        if not cleaned_file.exists():
            return data
        
        try:
            with open(cleaned_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append({
                        'date': row.get('DATE', ''),
                        'number_1': int(row.get('NUMBER_1', 0)),
                        'number_2': int(row.get('NUMBER_2', 0)),
                        'number_3': int(row.get('NUMBER_3', 0)),
                        'number_4': int(row.get('NUMBER_4', 0)),
                        'number_5': int(row.get('NUMBER_5', 0)),
                        'bonus_ball': int(row.get('BONUS_BALL', 0))
                    })
        except Exception as e:
            print(f"Error parsing cleaned data: {e}")
        
        return data
    
    def get_past_results(self) -> List[Dict]:
        """Load all historical past lottery results"""
        results = []
        
        if not self.past_results_dir.exists():
            return results
        
        for csv_file in sorted(self.past_results_dir.glob("*.csv")):
            try:
                with open(csv_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        results.append({
                            'date': row.get('DATE', ''),
                            'number_1': int(row.get('NUMBER_1', 0)),
                            'number_2': int(row.get('NUMBER_2', 0)),
                            'number_3': int(row.get('NUMBER_3', 0)),
                            'number_4': int(row.get('NUMBER_4', 0)),
                            'number_5': int(row.get('NUMBER_5', 0)),
                            'bonus_ball': int(row.get('BONUS_BALL', 0))
                        })
            except Exception as e:
                print(f"Error parsing {csv_file.name}: {e}")
        
        return results
    
    @staticmethod
    def calculate_statistics(data: List[Dict]) -> Tuple[Dict, Dict]:
        """Calculate frequency statistics for numbers"""
        main_freq = {}
        bonus_freq = {}
        
        for record in data:
            # Main numbers
            for i in range(1, 6):
                num = record.get(f'number_{i}', 0)
                main_freq[num] = main_freq.get(num, 0) + 1
            
            # Bonus ball
            bonus = record.get('bonus_ball', 0)
            bonus_freq[bonus] = bonus_freq.get(bonus, 0) + 1
        
        # Calculate percentages
        total_main_draws = len(data)
        total_bonus_draws = len(data)
        
        main_stats = sorted(
            [
                {
                    'number': num,
                    'frequency': freq,
                    'percentage': round((freq / total_main_draws * 100), 2) if total_main_draws > 0 else 0
                }
                for num, freq in main_freq.items()
            ],
            key=lambda x: x['frequency'],
            reverse=True
        )
        
        bonus_stats = sorted(
            [
                {
                    'number': num,
                    'frequency': freq,
                    'percentage': round((freq / total_bonus_draws * 100), 2) if total_bonus_draws > 0 else 0
                }
                for num, freq in bonus_freq.items()
            ],
            key=lambda x: x['frequency'],
            reverse=True
        )
        
        return main_stats, bonus_stats
    
    @staticmethod
    def compare_numbers(actual: List[int], predicted: List[int]) -> int:
        """Compare actual vs predicted numbers and return match count"""
        return len(set(actual) & set(predicted))
