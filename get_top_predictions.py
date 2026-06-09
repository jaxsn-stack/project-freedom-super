import os
import sys
import csv
import logging
from datetime import datetime
from pathlib import Path
import pyodbc
from dotenv import load_dotenv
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
    print("\nConnecting to SQL Server database to fetch 12 closest combinations...")
    conn = get_connection()
    cursor = conn.cursor()
    
    # SQL Query to calculate Euclidean distance on the fly
    query = """
    SELECT TOP 12 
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
        
        print("\nTop 12 Most Likely Results (Closest to Machine Learning Predictions):")
        print("="*80)
        print(f"{'Rank':<6} | {'ID':<8} | {'Combination':<20} | {'Distance (MSE)':<15}")
        print("-"*80)
        for idx, row in enumerate(rows):
            print(f"{idx+1:<6} | {row[0]:<8} | {row[7]:<20} | {row[8]:.4f}")
        print("="*80)
        
        # Ensure outputs directory exists
        output_dir = Path("outputs")
        output_dir.mkdir(exist_ok=True)
        csv_file = output_dir / "top_12_predictions.csv"
        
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
        print(f"Successfully saved top 12 predictions to '{csv_file}' ✓")
        
    except Exception as e:
        print(f"Error querying database: {e}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    main()
