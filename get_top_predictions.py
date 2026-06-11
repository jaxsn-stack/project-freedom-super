import os
import sys
import csv
import logging
from datetime import datetime
from pathlib import Path
import pyodbc
from dotenv import load_dotenv
import sqlite3
import numpy as np

from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.multioutput import MultiOutputRegressor
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout

# Load variables from .env
load_dotenv()

# Force standard output/error to UTF-8 on Windows
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

def get_connection():
    conn_str = (
        f"DRIVER={{{os.getenv('DB_DRIVER')}}};"
        f"SERVER={os.getenv('DB_SERVER')};"
        f"DATABASE={os.getenv('DB_DATABASE')};"
        f"Trusted_Connection={os.getenv('DB_TRUSTED_CONNECTION')};"
    )
    return pyodbc.connect(conn_str)

def load_cleaned_data(file_path):
    data = []
    with open(file_path, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if (not row['NUMBER_1'] or not row['NUMBER_2'] or not 
                row['NUMBER_3'] or not row['NUMBER_4'] or not 
                row['NUMBER_5'] or not row['BONUS_BALL']):
                continue
            try:
                data.append([
                    int(row['NUMBER_1']),
                    int(row['NUMBER_2']),
                    int(row['NUMBER_3']),
                    int(row['NUMBER_4']),
                    int(row['NUMBER_5']),
                    int(row['BONUS_BALL'])
                ])
            except ValueError:
                continue
    return np.array(data)

def create_dataset(data, K=10):
    X, y = [], []
    for i in range(K, len(data)):
        X.append(data[i-K:i].flatten())
        y.append(data[i])
    return np.array(X), np.array(y)

def train_lstm(X_train, y_train, epochs=80):
    X_train_reshaped = X_train.reshape(-1, 10, 6)
    with tf.device('/CPU:0'):
        model = Sequential([
            LSTM(64, activation='tanh', input_shape=(10, 6), return_sequences=True),
            Dropout(0.1),
            LSTM(32, activation='tanh', return_sequences=False),
            Dropout(0.1),
            Dense(32, activation='relu'),
            Dense(6)
        ])
        model.compile(optimizer='adam', loss='mse')
        model.fit(X_train_reshaped, y_train, epochs=epochs, batch_size=16, verbose=0)
    return model

def update_dashboard_db(csv_file):
    """Ingest the new predictions into the SQLite database for the dashboard"""
    db_path = Path("backend/lottery.db")
    if not db_path.exists():
        print(f"Dashboard database not found at {db_path}. Skipping auto-update.")
        return

    print(f"Updating dashboard database ({db_path})...")
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 1. Create a new Prediction Run
        run_name = f"auto_gen_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        now_iso = datetime.utcnow().isoformat()
        
        cursor.execute(
            "INSERT INTO prediction_runs (run_name, description, total_predictions, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (run_name, "Automated pipeline update", 24, now_iso, now_iso)
        )
        run_id = cursor.lastrowid
        
        # 2. Read CSV and Insert Predictions
        with open(csv_file, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Calculate a simple confidence interval (distance based)
                dist = float(row['DISTANCE'])
                conf = round(max(0.1, 1.0 - (dist / 500.0)), 4)
                
                cursor.execute(
                    """INSERT INTO predictions 
                       (rank, combination_id, number_1, number_2, number_3, number_4, number_5, bonus_ball, 
                        formatted_numbers, distance, confidence_interval, prediction_run_id, created_at) 
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (row['RANK'], row['COMBINATION_ID'], row['NUMBER_1'], row['NUMBER_2'], row['NUMBER_3'], 
                     row['NUMBER_4'], row['NUMBER_5'], row['BONUS_BALL'], row['FORMATTED_NUMBERS'], 
                     dist, conf, run_id, now_iso)
                )
        
        conn.commit()
        conn.close()
        print(f"Dashboard updated successfully with Run ID: {run_id} ✓")
    except Exception as e:
        print(f"Failed to update dashboard database: {e}")

def main():
    print("Training models on historical draws to obtain raw unconstrained predictions...")
    
    data_file = "outputs/cleaned_lottery_data.csv"
    if not Path(data_file).exists():
        print(f"Error: {data_file} not found.")
        sys.exit(1)
        
    raw_data = load_cleaned_data(data_file)
    K = 10
    X, y = create_dataset(raw_data, K)
    
    # Scale features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Train RandomForest
    rf = RandomForestRegressor(n_estimators=150, random_state=42)
    rf.fit(X_scaled, y)
    
    # Train XGBoost
    xgb = MultiOutputRegressor(XGBRegressor(n_estimators=100, learning_rate=0.05, max_depth=4, random_state=42))
    xgb.fit(X_scaled, y)
    
    # Train LightGBM
    lgb = MultiOutputRegressor(LGBMRegressor(n_estimators=100, learning_rate=0.05, max_depth=4, random_state=42, verbose=-1))
    lgb.fit(X_scaled, y)
    
    # Train LSTM
    lstm = train_lstm(X_scaled, y, epochs=80)
    
    # Input for next draw
    X_next = raw_data[-10:].flatten()
    X_next_scaled = scaler.transform(X_next.reshape(1, -1))
    
    # Predictions
    pred_rf = rf.predict(X_next_scaled)[0]
    pred_xgb = xgb.predict(X_next_scaled)[0]
    pred_lgb = lgb.predict(X_next_scaled)[0]
    with tf.device('/CPU:0'):
        pred_lstm = lstm.predict(X_next_scaled.reshape(1, 10, 6), verbose=0)[0]
        
    pred_ensemble = np.mean([pred_rf, pred_xgb, pred_lgb, pred_lstm], axis=0)
    
    print(f"\nRaw Ensemble Prediction: {pred_ensemble}")
    
    # Connect to DB and query closest combinations
    print("\nConnecting to SQL Server database to fetch 24 closest combinations...")
    conn = get_connection()
    cursor = conn.cursor()
    
    # SQL Query to calculate Euclidean distance on the fly
    query = """
    SELECT TOP 24 
        combination_id,
        number_1,
        number_2,
        number_3,
        number_4,
        number_5,
        bonus_ball,
        formatted_numbers,
        POWER(number_1 - ?, 2) +
        POWER(number_2 - ?, 2) +
        POWER(number_3 - ?, 2) +
        POWER(number_4 - ?, 2) +
        POWER(number_5 - ?, 2) +
        POWER(bonus_ball - ?, 2) AS distance
    FROM all_possible_results
    ORDER BY distance ASC;
    """
    
    try:
        p1, p2, p3, p4, p5, pb = pred_ensemble
        cursor.execute(query, (p1, p2, p3, p4, p5, pb))
        rows = cursor.fetchall()
        
        print("\nTop 24 Most Likely Results (Closest to Machine Learning Predictions):")
        print("="*80)
        print(f"{'Rank':<6} | {'ID':<8} | {'Combination':<20} | {'Distance (MSE)':<15}")
        print("-"*80)
        for idx, row in enumerate(rows):
            print(f"{idx+1:<6} | {row[0]:<8} | {row[7]:<20} | {row[8]:.4f}")
        print("="*80)
        
        # Ensure outputs directory exists
        output_dir = Path("outputs")
        output_dir.mkdir(exist_ok=True)
        csv_file = output_dir / "top_24_predictions.csv"
        
        # Write to CSV
        with open(csv_file, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['RANK', 'COMBINATION_ID', 'NUMBER_1', 'NUMBER_2', 'NUMBER_3', 'NUMBER_4', 'NUMBER_5', 'BONUS_BALL', 'FORMATTED_NUMBERS', 'DISTANCE'])
            for idx, row in enumerate(rows):
                writer.writerow([
                    idx + 1,       # Rank
                    row[0],        # ID
                    row[1],        # NUMBER_1
                    row[2],        # NUMBER_2
                    row[3],        # NUMBER_3
                    row[4],        # NUMBER_4
                    row[5],        # NUMBER_5
                    row[6],        # BONUS_BALL
                    row[7],        # FORMATTED_NUMBERS
                    round(row[8], 6) # DISTANCE
                ])
        print(f"Successfully saved top 24 predictions to '{csv_file}' ✓")
        
        # Sync with SQLite Dashboard
        update_dashboard_db(csv_file)

    except Exception as e:
        print(f"Error querying database: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    main()
