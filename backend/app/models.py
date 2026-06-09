from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class PredictionNumber(BaseModel):
    """Single prediction record"""
    rank: int
    combination_id: int
    number_1: int
    number_2: int
    number_3: int
    number_4: int
    number_5: int
    bonus_ball: int
    formatted_numbers: str
    distance: float
    confidence_interval: Optional[float] = None  # Confidence score (0.0-1.0)

class PredictionsResponse(BaseModel):
    """Response for predictions endpoint"""
    timestamp: str
    predictions: List[PredictionNumber]
    total_count: int

class HistoryRecord(BaseModel):
    """Single history record"""
    filename: str
    timestamp: str
    file_path: str

class HistoryResponse(BaseModel):
    """Response for history endpoint"""
    records: List[HistoryRecord]
    total_count: int

class StatisticItem(BaseModel):
    """Single statistic item"""
    number: int
    frequency: int
    percentage: float

class StatisticsResponse(BaseModel):
    """Response for statistics endpoint"""
    main_numbers: List[StatisticItem]
    bonus_numbers: List[StatisticItem]
    total_draws: int

class ComparisonRecord(BaseModel):
    """Single comparison record"""
    actual_date: str
    actual_numbers: str
    actual_bonus: int
    matched_count: int
    bonus_matched: bool
    closest_prediction: Optional[str] = None
    distance: Optional[float] = None

class ComparisonResponse(BaseModel):
    """Response for comparison endpoint"""
    comparisons: List[ComparisonRecord]
    total_comparisons: int


# Authentication Models
class UserRegister(BaseModel):
    """User registration model"""
    username: str
    email: str
    password: str


class UserLogin(BaseModel):
    """User login model"""
    username: str
    password: str


class TokenResponse(BaseModel):
    """Token response"""
    access_token: str
    token_type: str
    user_id: int
    username: str


class UserResponse(BaseModel):
    """User response (no password)"""
    id: int
    username: str
    email: str
    created_at: str


# Export Models
class ExportRequest(BaseModel):
    """Request to export predictions"""
    export_type: str  # 'pdf' or 'excel'
    prediction_run_id: Optional[int] = None
    include_stats: bool = False


class ExportResponse(BaseModel):
    """Export response"""
    export_id: int
    filename: str
    export_type: str
    created_at: str


# Prediction Generation Models
class GeneratePredictionRequest(BaseModel):
    """Request to generate new predictions"""
    algorithm: str = "ensemble"  # prediction algorithm to use
    num_predictions: int = 24


class GeneratePredictionResponse(BaseModel):
    """Response from prediction generation"""
    run_id: int
    run_name: str
    predictions: List[PredictionNumber]
    total_count: int
    generated_at: str
