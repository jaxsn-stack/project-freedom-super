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
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping

# Load variables from .env
load_dotenv()

# Force standard output/error to UTF-8 on Windows to support box-drawing characters
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

def setup_logging():
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"predictions_pipeline_{timestamp}.log"
    
    logger = logging.getLogger("PredictorPipeline")
    logger.setLevel(logging.DEBUG)
    
    formatter = logging.Formatter('[%(asctime)s] [%(levelname)-8s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger, log_file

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
            # Skip rows where any required column is empty or missing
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
        # Features: K previous draws flattened
        X.append(data[i-K:i].flatten())
        # Target: current draw
        y.append(data[i])
    return np.array(X), np.array(y)

def post_process_prediction(raw_pred, past_draws_set):
    """
    Applies the following rules to the prediction:
    1. First 5 numbers must be integers between 1 and 35 inclusive.
    2. Main numbers must be unique and in consecutive order (smallest to largest).
    3. The 6th number (bonus ball) must be between 1 and 10 inclusive.
    4. The combination cannot match any past results.
    """
    # Round and extract
    main_nums = [round(x) for x in raw_pred[:5]]
    bonus = round(raw_pred[5])
    
    # Enforce bounds on bonus
    bonus = max(1, min(10, bonus))
    
    # Map main numbers into range [1, 35]
    main_nums = [max(1, min(35, n)) for n in main_nums]
    
    # Ensure 5 unique main numbers
    unique_mains = []
    for n in main_nums:
        if n not in unique_mains:
            unique_mains.append(n)
        else:
            # Find closest unused integer in [1, 35]
            for offset in [1, -1, 2, -2, 3, -3, 4, -4, 5, -5]:
                candidate = n + offset
                if 1 <= candidate <= 35 and candidate not in unique_mains:
                    unique_mains.append(candidate)
                    break
            else:
                # Fallback: select first unused number in range
                for candidate in range(1, 36):
                    if candidate not in unique_mains:
                        unique_mains.append(candidate)
                        break
                        
    # Sort the unique main numbers
    unique_mains.sort()
    
    # Check uniqueness against past draws
    combination = tuple(unique_mains + [bonus])
    
    if combination not in past_draws_set:
        return list(combination)
        
    # If duplicate of past draw, perturb bonus ball
    for b_candidate in range(1, 11):
        if b_candidate != bonus:
            cand_comb = tuple(unique_mains + [b_candidate])
            if cand_comb not in past_draws_set:
                return list(cand_comb)
                
    # If still duplicate, perturb main numbers
    for attempt in range(100):
        temp_mains = list(unique_mains)
        idx = attempt % 5
        direction = 1 if (attempt // 5) % 2 == 0 else -1
        candidate_num = temp_mains[idx] + direction
        if 1 <= candidate_num <= 35 and candidate_num not in temp_mains:
            temp_mains[idx] = candidate_num
            temp_mains.sort()
            cand_comb = tuple(temp_mains + [bonus])
            if cand_comb not in past_draws_set:
                return list(cand_comb)
                
    # Ultimate fallback: return random unplayed draw
    import random
    while True:
        temp_mains = sorted(random.sample(range(1, 36), 5))
        temp_bonus = random.randint(1, 10)
        cand_comb = tuple(temp_mains + [temp_bonus])
        if cand_comb not in past_draws_set:
            return list(cand_comb)

def train_lstm(X_train, y_train, X_val, y_val, epochs=100):
    X_train_reshaped = X_train.reshape(-1, 10, 6)
    X_val_reshaped = X_val.reshape(-1, 10, 6) if X_val is not None else None
    
    # Force CPU execution to prevent GPU initialization overhead/issues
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
        
        callbacks = []
        if X_val_reshaped is not None:
            callbacks.append(EarlyStopping(monitor='val_loss', patience=15, restore_best_weights=True))
            
        model.fit(
            X_train_reshaped, y_train,
            validation_data=(X_val_reshaped, y_val) if X_val_reshaped is not None else None,
            epochs=epochs,
            batch_size=16,
            callbacks=callbacks,
            verbose=0
        )
    return model

def save_predictions_to_db(predictions, logger):
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # Create table if not exists
        create_table_sql = """
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='predicted_results' and xtype='U')
        CREATE TABLE predicted_results (
            prediction_id INT IDENTITY(1,1) PRIMARY KEY,
            prediction_date DATE NOT NULL,
            model_name VARCHAR(50) NOT NULL,
            number_1 INT NOT NULL,
            number_2 INT NOT NULL,
            number_3 INT NOT NULL,
            number_4 INT NOT NULL,
            number_5 INT NOT NULL,
            bonus_ball INT NOT NULL,
            formatted_numbers VARCHAR(100) NOT NULL
        );
        """
        cursor.execute(create_table_sql)
        conn.commit()
        
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Prepare batch insert
        insert_query = """
        INSERT INTO predicted_results (
            prediction_date, model_name, number_1, number_2, number_3, number_4, number_5, bonus_ball, formatted_numbers
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        insert_data = []
        for model_name, nums in predictions.items():
            formatted = f"{nums[0]:02d}-{nums[1]:02d}-{nums[2]:02d}-{nums[3]:02d}-{nums[4]:02d} + {nums[5]}"
            insert_data.append((
                today,
                model_name,
                nums[0],
                nums[1],
                nums[2],
                nums[3],
                nums[4],
                nums[5],
                formatted
            ))
            
        cursor.executemany(insert_query, insert_data)
        conn.commit()
        logger.info(f"Successfully wrote {len(insert_data)} predictions to table 'predicted_results'.")
        
    except Exception as e:
        conn.rollback()
        logger.error(f"Failed to save predictions to database: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()

def main():
    logger, log_file = setup_logging()
    
    logger.info("╔══════════════════════════════════════════════════════════════╗")
    logger.info("║          Lottery Prediction Model Pipeline — Starting        ║")
    logger.info("╚══════════════════════════════════════════════════════════════╝")
    logger.info(f"Log file: {log_file}")
    
    # 1. Load data
    data_file = "outputs/cleaned_lottery_data.csv"
    logger.info(f"Loading cleaned lottery data from '{data_file}'...")
    if not Path(data_file).exists():
        logger.error(f"Cleaned lottery data file '{data_file}' does not exist. Run export_data.py first.")
        sys.exit(1)
        
    raw_data = load_cleaned_data(data_file)
    logger.info(f"Loaded {len(raw_data)} draws successfully.")
    
    # Create past draws set for uniqueness validation
    past_draws_set = {tuple(row) for row in raw_data}
    
    # 2. Construct features and targets (K=10 lags)
    K = 10
    logger.info(f"Generating lagged datasets with window K = {K}...")
    X, y = create_dataset(raw_data, K)
    logger.info(f"Dataset shape - X: {X.shape}, y: {y.shape}")
    
    # 3. Train-Test Split (80% Train, 20% Test) for validation
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]
    logger.info(f"Validation Split - Train samples: {len(X_train)}, Test samples: {len(X_test)}")
    
    # Fit scaler on train features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Dict to hold validation evaluations
    evaluations = {}
    
    # --- MODEL 1: Random Forest ---
    logger.info("Validating Random Forest...")
    rf_val = RandomForestRegressor(n_estimators=150, random_state=42)
    rf_val.fit(X_train_scaled, y_train)
    rf_pred = rf_val.predict(X_test_scaled)
    evaluations['RandomForest'] = mean_absolute_error(y_test, rf_pred)
    
    # --- MODEL 2: XGBoost ---
    logger.info("Validating XGBoost...")
    xgb_val = MultiOutputRegressor(XGBRegressor(n_estimators=100, learning_rate=0.05, max_depth=4, random_state=42))
    xgb_val.fit(X_train_scaled, y_train)
    xgb_pred = xgb_val.predict(X_test_scaled)
    evaluations['XGBoost'] = mean_absolute_error(y_test, xgb_pred)
    
    # --- MODEL 3: LightGBM ---
    logger.info("Validating LightGBM...")
    lgb_val = MultiOutputRegressor(LGBMRegressor(n_estimators=100, learning_rate=0.05, max_depth=4, random_state=42, verbose=-1))
    lgb_val.fit(X_train_scaled, y_train)
    lgb_pred = lgb_val.predict(X_test_scaled)
    evaluations['LightGBM'] = mean_absolute_error(y_test, lgb_pred)
    
    # --- MODEL 4: LSTM (TensorFlow) ---
    logger.info("Validating LSTM (TensorFlow)...")
    lstm_val_model = train_lstm(X_train_scaled, y_train, X_test_scaled, y_test, epochs=80)
    with tf.device('/CPU:0'):
        lstm_pred = lstm_val_model.predict(X_test_scaled.reshape(-1, 10, 6), verbose=0)
    evaluations['LSTM'] = mean_absolute_error(y_test, lstm_pred)
    
    logger.info("======================================================================")
    logger.info("Validation Results — Mean Absolute Error (MAE) per number position:")
    for model_name, mae in evaluations.items():
        logger.info(f" - {model_name:<15}: MAE = {mae:.4f}")
    logger.info("======================================================================")
    
    # 4. Production Phase (Retraining on ALL data)
    logger.info("Retraining models on entire dataset for final predictions...")
    scaler_full = StandardScaler()
    X_scaled = scaler_full.fit_transform(X)
    
    # Final models
    rf_final = RandomForestRegressor(n_estimators=150, random_state=42)
    rf_final.fit(X_scaled, y)
    
    xgb_final = MultiOutputRegressor(XGBRegressor(n_estimators=100, learning_rate=0.05, max_depth=4, random_state=42))
    xgb_final.fit(X_scaled, y)
    
    lgb_final = MultiOutputRegressor(LGBMRegressor(n_estimators=100, learning_rate=0.05, max_depth=4, random_state=42, verbose=-1))
    lgb_final.fit(X_scaled, y)
    
    lstm_final = train_lstm(X_scaled, y, None, None, epochs=80)
    
    # Construct input features for the next upcoming draw (T+1)
    X_next = raw_data[-10:].flatten()
    X_next_scaled = scaler_full.transform(X_next.reshape(1, -1))
    
    # Predict raw outputs
    raw_predictions = {}
    
    raw_predictions['RandomForest'] = rf_final.predict(X_next_scaled)[0]
    raw_predictions['XGBoost'] = xgb_final.predict(X_next_scaled)[0]
    raw_predictions['LightGBM'] = lgb_final.predict(X_next_scaled)[0]
    with tf.device('/CPU:0'):
        raw_predictions['LSTM'] = lstm_final.predict(X_next_scaled.reshape(1, 10, 6), verbose=0)[0]
        
    # Ensemble (average of the four models)
    raw_predictions['Ensemble'] = np.mean(list(raw_predictions.values()), axis=0)
    
    # 5. Clean, constrain and validate predictions
    logger.info("Applying physical constraints and checking uniqueness against past draws...")
    final_predictions = {}
    for model_name, raw_pred in raw_predictions.items():
        processed_pred = post_process_prediction(raw_pred, past_draws_set)
        final_predictions[model_name] = processed_pred
        formatted = f"{processed_pred[0]:02d}-{processed_pred[1]:02d}-{processed_pred[2]:02d}-{processed_pred[3]:02d}-{processed_pred[4]:02d} + {processed_pred[5]}"
        logger.info(f"Final Prediction ({model_name}): {formatted}")
        
    # 6. Save final predictions to SQL Server database
    logger.info("Writing predictions to SQL Server database table 'predicted_results'...")
    save_predictions_to_db(final_predictions, logger)
    
    logger.info("╔══════════════════════════════════════════════════════════════╗")
    logger.info("║        Prediction Pipeline Completed Successfully! ✓         ║")
    logger.info("╚══════════════════════════════════════════════════════════════╝")

if __name__ == "__main__":
    main()
