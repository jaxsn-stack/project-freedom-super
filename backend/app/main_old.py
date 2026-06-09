from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from pathlib import Path
import os
from .models import (
    PredictionsResponse, PredictionNumber, 
    HistoryResponse, HistoryRecord,
    StatisticsResponse, StatisticItem,
    ComparisonResponse, ComparisonRecord
)
from .data_parser import DataParser

# Initialize FastAPI app
app = FastAPI(
    title="Lottery Prediction API",
    description="API for visualizing lottery predictions",
    version="1.0.0"
)

# Add CORS middleware for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize data parser
BASE_PATH = str(Path(__file__).parent.parent.parent)
parser = DataParser(BASE_PATH)

# Debug: print paths on startup
import sys
print(f"BASE_PATH: {BASE_PATH}", file=sys.stderr)
print(f"Outputs dir exists: {(Path(BASE_PATH) / 'outputs').exists()}", file=sys.stderr)
print(f"Output files: {list((Path(BASE_PATH) / 'outputs').glob('*.csv')) if (Path(BASE_PATH) / 'outputs').exists() else 'NO OUTPUTS DIR'}", file=sys.stderr)

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}

@app.get("/api/predictions/latest", response_model=PredictionsResponse)
async def get_latest_predictions():
    """Get the latest predictions"""
    try:
        predictions_data, filename = parser.get_latest_predictions()
        
        # Convert to PredictionNumber objects
        predictions = [
            PredictionNumber(
                rank=p['rank'],
                combination_id=p['combination_id'],
                number_1=p['number_1'],
                number_2=p['number_2'],
                number_3=p['number_3'],
                number_4=p['number_4'],
                number_5=p['number_5'],
                bonus_ball=p['bonus_ball'],
                formatted_numbers=p['formatted_numbers'],
                distance=p['distance']
            )
            for p in predictions_data
        ]
        
        return PredictionsResponse(
            timestamp=datetime.now().isoformat(),
            predictions=predictions,
            total_count=len(predictions)
        )
    except Exception as e:
        print(f"Error fetching predictions: {e}")
        return PredictionsResponse(
            timestamp=datetime.now().isoformat(),
            predictions=[],
            total_count=0
        )

@app.get("/api/predictions/history", response_model=HistoryResponse)
async def get_predictions_history():
    """Get history of all predictions"""
    try:
        history_data = parser.get_prediction_history()
        
        records = [
            HistoryRecord(
                filename=h[0],
                timestamp=h[1],
                file_path=h[2]
            )
            for h in history_data
        ]
        
        return HistoryResponse(
            records=records,
            total_count=len(records)
        )
    except Exception as e:
        print(f"Error fetching history: {e}")
        return HistoryResponse(
            records=[],
            total_count=0
        )

@app.get("/api/predictions/{filename}", response_model=PredictionsResponse)
async def get_predictions_by_file(filename: str):
    """Get predictions from a specific file"""
    try:
        outputs_dir = Path(BASE_PATH) / "outputs"
        file_path = outputs_dir / filename
        
        if not file_path.exists():
            return PredictionsResponse(
                timestamp=datetime.now().isoformat(),
                predictions=[],
                total_count=0
            )
        
        predictions_data = parser._parse_predictions_csv(file_path)
        predictions = [
            PredictionNumber(
                rank=p['rank'],
                combination_id=p['combination_id'],
                number_1=p['number_1'],
                number_2=p['number_2'],
                number_3=p['number_3'],
                number_4=p['number_4'],
                number_5=p['number_5'],
                bonus_ball=p['bonus_ball'],
                formatted_numbers=p['formatted_numbers'],
                distance=p['distance']
            )
            for p in predictions_data
        ]
        
        return PredictionsResponse(
            timestamp=datetime.now().isoformat(),
            predictions=predictions,
            total_count=len(predictions)
        )
    except Exception as e:
        print(f"Error fetching predictions from {filename}: {e}")
        return PredictionsResponse(
            timestamp=datetime.now().isoformat(),
            predictions=[],
            total_count=0
        )

@app.get("/api/statistics", response_model=StatisticsResponse)
async def get_statistics():
    """Get number frequency statistics from historical data"""
    try:
        cleaned_data = parser.get_cleaned_data()
        
        if not cleaned_data:
            return StatisticsResponse(
                main_numbers=[],
                bonus_numbers=[],
                total_draws=0
            )
        
        main_stats, bonus_stats = parser.calculate_statistics(cleaned_data)
        
        main_items = [
            StatisticItem(
                number=s['number'],
                frequency=s['frequency'],
                percentage=s['percentage']
            )
            for s in main_stats[:15]  # Top 15
        ]
        
        bonus_items = [
            StatisticItem(
                number=s['number'],
                frequency=s['frequency'],
                percentage=s['percentage']
            )
            for s in bonus_stats[:15]  # Top 15
        ]
        
        return StatisticsResponse(
            main_numbers=main_items,
            bonus_numbers=bonus_items,
            total_draws=len(cleaned_data)
        )
    except Exception as e:
        print(f"Error calculating statistics: {e}")
        return StatisticsResponse(
            main_numbers=[],
            bonus_numbers=[],
            total_draws=0
        )

@app.get("/api/comparison", response_model=ComparisonResponse)
async def get_comparison():
    """Compare predictions against actual results"""
    try:
        predictions_data, _ = parser.get_latest_predictions()
        past_results = parser.get_past_results()
        
        comparisons = []
        
        # For each actual result, find closest prediction
        for actual in past_results[-10:]:  # Last 10 actual results
            actual_numbers = [
                actual['number_1'], actual['number_2'], actual['number_3'],
                actual['number_4'], actual['number_5']
            ]
            actual_bonus = actual['bonus_ball']
            
            # Try to find matching prediction
            best_match = None
            best_distance = float('inf')
            
            for pred in predictions_data:
                pred_numbers = [
                    pred['number_1'], pred['number_2'], pred['number_3'],
                    pred['number_4'], pred['number_5']
                ]
                
                # Calculate match score
                matched = parser.compare_numbers(actual_numbers, pred_numbers)
                bonus_matched = actual_bonus == pred['bonus_ball']
                
                if pred['distance'] < best_distance:
                    best_distance = pred['distance']
                    best_match = {
                        'formatted': pred['formatted_numbers'],
                        'matched': matched,
                        'bonus_matched': bonus_matched,
                        'distance': pred['distance']
                    }
            
            actual_formatted = "-".join([str(n).zfill(2) for n in actual_numbers]) + f" + {actual_bonus}"
            
            comparisons.append(
                ComparisonRecord(
                    actual_date=actual['date'],
                    actual_numbers=actual_formatted,
                    actual_bonus=actual_bonus,
                    matched_count=best_match['matched'] if best_match else 0,
                    bonus_matched=best_match['bonus_matched'] if best_match else False,
                    closest_prediction=best_match['formatted'] if best_match else None,
                    distance=best_match['distance'] if best_match else None
                )
            )
        
        return ComparisonResponse(
            comparisons=comparisons,
            total_comparisons=len(comparisons)
        )
    except Exception as e:
        print(f"Error comparing predictions: {e}")
        return ComparisonResponse(
            comparisons=[],
            total_comparisons=0
        )

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Lottery Prediction API",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }
