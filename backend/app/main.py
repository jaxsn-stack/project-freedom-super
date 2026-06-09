"""FastAPI application with enhanced features"""

from fastapi import FastAPI, Depends, HTTPException, status, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from datetime import datetime, timedelta
from pathlib import Path
import os
import sys
from sqlalchemy.orm import Session

from .models import (
    PredictionsResponse, PredictionNumber,
    HistoryResponse, HistoryRecord,
    StatisticsResponse, StatisticItem,
    ComparisonResponse, ComparisonRecord,
    UserRegister, UserLogin, TokenResponse, UserResponse,
    ExportRequest, ExportResponse,
    GeneratePredictionRequest, GeneratePredictionResponse
)
from .data_parser import DataParser
from .database import engine, Base, SessionLocal, get_db, User, Prediction, PredictionRun, LotteryDraw, SavedPrediction, Export
from .auth import create_access_token, verify_password, get_password_hash, decode_token, ACCESS_TOKEN_EXPIRE_MINUTES
from .export_utils import generate_excel_export, generate_pdf_export

# Initialize database
Base.metadata.create_all(bind=engine)

# Initialize FastAPI app
app = FastAPI(
    title="Lottery Prediction API",
    description="API for lottery predictions with authentication and export features",
    version="2.0.0"
)

# Add CORS middleware for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3002", "http://localhost:3000", "http://localhost:5173", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize data parser
BASE_PATH = str(Path(__file__).parent.parent.parent)
parser = DataParser(BASE_PATH)

print(f"BASE_PATH: {BASE_PATH}", file=sys.stderr)
print(f"Outputs dir exists: {(Path(BASE_PATH) / 'outputs').exists()}", file=sys.stderr)


# ==================== Helper Functions ====================

def get_current_user(token: str, db: Session = Depends(get_db)) -> User:
    """Get current user from JWT token"""
    if not token.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")
    
    token = token[7:]  # Remove "Bearer " prefix
    username = decode_token(token)
    
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user


def migrate_csv_to_db(db: Session):
    """Migrate existing CSV predictions to database"""
    try:
        # Check if already migrated
        existing_runs = db.query(PredictionRun).count()
        if existing_runs > 0:
            return "Already migrated"
        
        # Get latest predictions from CSV
        predictions_data, filename = parser.get_latest_predictions()
        
        if not predictions_data:
            return "No predictions found"
        
        # Create prediction run
        run = PredictionRun(
            run_name=filename.replace('.csv', ''),
            description=f"Migrated from {filename}",
            total_predictions=len(predictions_data)
        )
        db.add(run)
        db.flush()
        
        # Add predictions to database
        for pred_data in predictions_data:
            prediction = Prediction(
                rank=pred_data['rank'],
                combination_id=pred_data['combination_id'],
                number_1=pred_data['number_1'],
                number_2=pred_data['number_2'],
                number_3=pred_data['number_3'],
                number_4=pred_data['number_4'],
                number_5=pred_data['number_5'],
                bonus_ball=pred_data['bonus_ball'],
                formatted_numbers=pred_data['formatted_numbers'],
                distance=pred_data['distance'],
                confidence_interval=pred_data.get('confidence_interval', 0.5),
                prediction_run_id=run.id
            )
            db.add(prediction)
        
        # Migrate lottery draws
        cleaned_data = parser.get_cleaned_data()
        for draw_data in cleaned_data:
            existing = db.query(LotteryDraw).filter(LotteryDraw.draw_date == draw_data['date']).first()
            if not existing:
                lottery_draw = LotteryDraw(
                    draw_date=draw_data['date'],
                    number_1=draw_data['number_1'],
                    number_2=draw_data['number_2'],
                    number_3=draw_data['number_3'],
                    number_4=draw_data['number_4'],
                    number_5=draw_data['number_5'],
                    bonus_ball=draw_data['bonus_ball']
                )
                db.add(lottery_draw)
        
        db.commit()
        return "Migration successful"
    except Exception as e:
        db.rollback()
        return f"Migration error: {str(e)}"


# ==================== Health & Status ====================

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    db = SessionLocal()
    try:
        # Migrate CSV data on first startup
        result = migrate_csv_to_db(db)
        print(f"Migration result: {result}")
    finally:
        db.close()


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "timestamp": datetime.now().isoformat(), "version": "2.0.0"}


# ==================== Authentication ====================

@app.post("/api/auth/register", response_model=TokenResponse)
async def register(user_data: UserRegister, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user exists
    existing_user = db.query(User).filter(User.username == user_data.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already taken")
    
    existing_email = db.query(User).filter(User.email == user_data.email).first()
    if existing_email:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hashed_password
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Generate token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username},
        expires_delta=access_token_expires
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user_id=user.id,
        username=user.username
    )


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """Login user"""
    user = db.query(User).filter(User.username == credentials.username).first()
    
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username},
        expires_delta=access_token_expires
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user_id=user.id,
        username=user.username
    )


@app.get("/api/auth/me", response_model=UserResponse)
async def get_current_user_info(authorization: str = None, db: Session = Depends(get_db)):
    """Get current user info"""
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = get_current_user(authorization, db)
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        created_at=user.created_at.isoformat()
    )


# ==================== Predictions ====================

@app.get("/api/predictions/latest", response_model=PredictionsResponse)
async def get_latest_predictions(db: Session = Depends(get_db)):
    """Get the latest predictions - first from DB, fallback to CSV"""
    try:
        # Try to get from database first
        latest_run = db.query(PredictionRun).order_by(PredictionRun.created_at.desc()).first()
        
        if latest_run:
            predictions_db = db.query(Prediction).filter(
                Prediction.prediction_run_id == latest_run.id
            ).order_by(Prediction.rank).all()
            
            predictions = [
                PredictionNumber(
                    rank=p.rank,
                    combination_id=p.combination_id,
                    number_1=p.number_1,
                    number_2=p.number_2,
                    number_3=p.number_3,
                    number_4=p.number_4,
                    number_5=p.number_5,
                    bonus_ball=p.bonus_ball,
                    formatted_numbers=p.formatted_numbers,
                    distance=p.distance,
                    confidence_interval=p.confidence_interval
                )
                for p in predictions_db
            ]
        else:
            # Fallback to CSV
            predictions_data, _ = parser.get_latest_predictions()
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
                    distance=p['distance'],
                    confidence_interval=p.get('confidence_interval', 0.5)
                )
                for p in predictions_data[:24]  # Top 24 instead of 12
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
async def get_predictions_history(db: Session = Depends(get_db)):
    """Get history of all predictions from database"""
    try:
        runs = db.query(PredictionRun).order_by(PredictionRun.created_at.desc()).all()
        
        records = [
            HistoryRecord(
                filename=r.run_name,
                timestamp=r.created_at.isoformat(),
                file_path=str(r.id)
            )
            for r in runs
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


@app.get("/api/predictions/{run_id}", response_model=PredictionsResponse)
async def get_predictions_by_run(run_id: int, db: Session = Depends(get_db)):
    """Get predictions from a specific run"""
    try:
        run = db.query(PredictionRun).filter(PredictionRun.id == run_id).first()
        
        if not run:
            return PredictionsResponse(
                timestamp=datetime.now().isoformat(),
                predictions=[],
                total_count=0
            )
        
        predictions_db = db.query(Prediction).filter(
            Prediction.prediction_run_id == run_id
        ).order_by(Prediction.rank).all()
        
        predictions = [
            PredictionNumber(
                rank=p.rank,
                combination_id=p.combination_id,
                number_1=p.number_1,
                number_2=p.number_2,
                number_3=p.number_3,
                number_4=p.number_4,
                number_5=p.number_5,
                bonus_ball=p.bonus_ball,
                formatted_numbers=p.formatted_numbers,
                distance=p.distance,
                confidence_interval=p.confidence_interval
            )
            for p in predictions_db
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


# ==================== Statistics ====================

@app.get("/api/statistics", response_model=StatisticsResponse)
async def get_statistics(db: Session = Depends(get_db)):
    """Get number frequency statistics"""
    try:
        draws = db.query(LotteryDraw).all()
        
        if not draws:
            # Fallback to CSV
            cleaned_data = parser.get_cleaned_data()
        else:
            cleaned_data = [
                {
                    'number_1': d.number_1,
                    'number_2': d.number_2,
                    'number_3': d.number_3,
                    'number_4': d.number_4,
                    'number_5': d.number_5,
                    'bonus_ball': d.bonus_ball
                }
                for d in draws
            ]
        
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
            for s in main_stats[:15]
        ]
        
        bonus_items = [
            StatisticItem(
                number=s['number'],
                frequency=s['frequency'],
                percentage=s['percentage']
            )
            for s in bonus_stats[:15]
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


# ==================== Exports ====================

@app.post("/api/exports/generate", response_model=ExportResponse)
async def generate_export(
    export_req: ExportRequest,
    authorization: str = None,
    db: Session = Depends(get_db)
):
    """Generate and download predictions export (PDF/Excel)"""
    
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = get_current_user(authorization, db)
    
    try:
        # Get predictions data
        if export_req.prediction_run_id:
            run = db.query(PredictionRun).filter(PredictionRun.id == export_req.prediction_run_id).first()
            predictions_db = db.query(Prediction).filter(
                Prediction.prediction_run_id == export_req.prediction_run_id
            ).order_by(Prediction.rank).all()
        else:
            run = db.query(PredictionRun).order_by(PredictionRun.created_at.desc()).first()
            if run:
                predictions_db = db.query(Prediction).filter(
                    Prediction.prediction_run_id == run.id
                ).order_by(Prediction.rank).all()
            else:
                raise HTTPException(status_code=404, detail="No predictions found")
        
        predictions_list = [
            {
                'rank': p.rank,
                'combination_id': p.combination_id,
                'number_1': p.number_1,
                'number_2': p.number_2,
                'number_3': p.number_3,
                'number_4': p.number_4,
                'number_5': p.number_5,
                'bonus_ball': p.bonus_ball,
                'distance': p.distance,
                'confidence_interval': p.confidence_interval
            }
            for p in predictions_db
        ]
        
        # Get statistics if requested
        stats_data = None
        if export_req.include_stats:
            draws = db.query(LotteryDraw).all()
            if draws:
                cleaned_data = [
                    {
                        'number_1': d.number_1,
                        'number_2': d.number_2,
                        'number_3': d.number_3,
                        'number_4': d.number_4,
                        'number_5': d.number_5,
                        'bonus_ball': d.bonus_ball
                    }
                    for d in draws
                ]
                main_stats, bonus_stats = parser.calculate_statistics(cleaned_data)
                stats_data = {
                    'main_numbers': [{'number': s['number'], 'frequency': s['frequency'], 'percentage': s['percentage']} for s in main_stats],
                    'bonus_numbers': [{'number': s['number'], 'frequency': s['frequency'], 'percentage': s['percentage']} for s in bonus_stats]
                }
        
        # Generate file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_name = run.run_name if run else "predictions"
        
        if export_req.export_type.lower() == 'excel':
            filename = f"predictions_{run_name}_{timestamp}.xlsx"
            filepath = generate_excel_export(predictions_list, filename, run_name, export_req.include_stats, stats_data)
        elif export_req.export_type.lower() == 'pdf':
            filename = f"predictions_{run_name}_{timestamp}.pdf"
            filepath = generate_pdf_export(predictions_list, filename, run_name, export_req.include_stats, stats_data)
        else:
            raise HTTPException(status_code=400, detail="Invalid export type")
        
        # Save export record to database
        export_record = Export(
            user_id=user.id,
            export_type=export_req.export_type,
            filename=filename,
            file_path=filepath,
            prediction_run_id=export_req.prediction_run_id
        )
        db.add(export_record)
        db.commit()
        db.refresh(export_record)
        
        return ExportResponse(
            export_id=export_record.id,
            filename=filename,
            export_type=export_req.export_type,
            created_at=export_record.created_at.isoformat()
        )
    
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Export generation failed: {str(e)}")


@app.get("/api/exports/{export_id}/download")
async def download_export(export_id: int, authorization: str = None, db: Session = Depends(get_db)):
    """Download a generated export file"""
    
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = get_current_user(authorization, db)
    
    export = db.query(Export).filter(
        Export.id == export_id,
        Export.user_id == user.id
    ).first()
    
    if not export:
        raise HTTPException(status_code=404, detail="Export not found")
    
    file_path = Path(export.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Export file not found")
    
    return FileResponse(path=file_path, filename=export.filename)


# ==================== Saved Predictions ====================

@app.post("/api/saved-predictions/{prediction_id}")
async def save_prediction(prediction_id: int, authorization: str = None, db: Session = Depends(get_db)):
    """Save a prediction to user's favorites"""
    
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = get_current_user(authorization, db)
    
    # Check if already saved
    existing = db.query(SavedPrediction).filter(
        SavedPrediction.user_id == user.id,
        SavedPrediction.prediction_id == prediction_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Already saved")
    
    saved = SavedPrediction(user_id=user.id, prediction_id=prediction_id)
    db.add(saved)
    db.commit()
    
    return {"message": "Prediction saved"}


@app.get("/api/saved-predictions", response_model=PredictionsResponse)
async def get_saved_predictions(authorization: str = None, db: Session = Depends(get_db)):
    """Get user's saved predictions"""
    
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = get_current_user(authorization, db)
    
    saved_preds = db.query(Prediction).join(SavedPrediction).filter(
        SavedPrediction.user_id == user.id
    ).all()
    
    predictions = [
        PredictionNumber(
            rank=p.rank,
            combination_id=p.combination_id,
            number_1=p.number_1,
            number_2=p.number_2,
            number_3=p.number_3,
            number_4=p.number_4,
            number_5=p.number_5,
            bonus_ball=p.bonus_ball,
            formatted_numbers=p.formatted_numbers,
            distance=p.distance,
            confidence_interval=p.confidence_interval
        )
        for p in saved_preds
    ]
    
    return PredictionsResponse(
        timestamp=datetime.now().isoformat(),
        predictions=predictions,
        total_count=len(predictions)
    )


# ==================== Real-time Prediction Generation ====================

@app.post("/api/predictions/generate", response_model=GeneratePredictionResponse)
async def generate_new_predictions(
    req: GeneratePredictionRequest,
    authorization: str = None,
    db: Session = Depends(get_db)
):
    """Generate new predictions in real-time via UI"""
    
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    user = get_current_user(authorization, db)
    
    try:
        # This would integrate with your actual prediction algorithm
        # For now, we'll create a new prediction run with existing data
        predictions_data, _ = parser.get_latest_predictions()
        
        if not predictions_data:
            raise HTTPException(status_code=404, detail="No base predictions found")
        
        # Create new prediction run
        run_name = f"generated_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        run = PredictionRun(
            run_name=run_name,
            description=f"Generated by {user.username} using {req.algorithm}",
            total_predictions=min(req.num_predictions, len(predictions_data))
        )
        db.add(run)
        db.flush()
        
        # Add predictions (limited to requested count)
        generated_predictions = []
        for i, pred_data in enumerate(predictions_data[:req.num_predictions]):
            prediction = Prediction(
                rank=i + 1,
                combination_id=pred_data['combination_id'],
                number_1=pred_data['number_1'],
                number_2=pred_data['number_2'],
                number_3=pred_data['number_3'],
                number_4=pred_data['number_4'],
                number_5=pred_data['number_5'],
                bonus_ball=pred_data['bonus_ball'],
                formatted_numbers=pred_data['formatted_numbers'],
                distance=pred_data['distance'],
                confidence_interval=pred_data.get('confidence_interval', 0.5),
                prediction_run_id=run.id
            )
            db.add(prediction)
            generated_predictions.append(
                PredictionNumber(
                    rank=prediction.rank,
                    combination_id=prediction.combination_id,
                    number_1=prediction.number_1,
                    number_2=prediction.number_2,
                    number_3=prediction.number_3,
                    number_4=prediction.number_4,
                    number_5=prediction.number_5,
                    bonus_ball=prediction.bonus_ball,
                    formatted_numbers=prediction.formatted_numbers,
                    distance=prediction.distance,
                    confidence_interval=prediction.confidence_interval
                )
            )
        
        db.commit()
        
        return GeneratePredictionResponse(
            run_id=run.id,
            run_name=run.run_name,
            predictions=generated_predictions,
            total_count=len(generated_predictions),
            generated_at=datetime.now().isoformat()
        )
    
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@app.get("/api/comparison", response_model=ComparisonResponse)
async def get_comparison():
    """Compare predictions against actual results"""
    # Placeholder - implement comparison logic
    return ComparisonResponse(comparisons=[], total_comparisons=0)
