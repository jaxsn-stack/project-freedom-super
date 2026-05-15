"""
=============================================================================
 Super Lotto AI Predictor
 Senior Data Analyst — Gaming Division
=============================================================================
 Data source  : SQL Server  (pyodbc)
 Models       : LSTM (TensorFlow/Keras)  +  XGBoost  +  LightGBM
 Targets      : 5 main numbers (1-36) + 1 bonus number (1-10)
 Logging      : console (colour) + rotating file
=============================================================================
"""

# ── Standard library ──────────────────────────────────────────────────────
import os
import re
import sys
import json
import logging
import warnings
import itertools
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ── Third-party ───────────────────────────────────────────────────────────
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# ═════════════════════════════════════════════════════════════════════════════
#  LOGGING SETUP
# ═════════════════════════════════════════════════════════════════════════════

LOG_DIR  = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / f"lottery_predictor_{datetime.now():%Y%m%d_%H%M%S}.log"

# Colour codes for console output
COLOURS = {
    "DEBUG":    "\033[36m",   # cyan
    "INFO":     "\033[32m",   # green
    "WARNING":  "\033[33m",   # yellow
    "ERROR":    "\033[31m",   # red
    "CRITICAL": "\033[35m",   # magenta
    "RESET":    "\033[0m",
}

class ColourFormatter(logging.Formatter):
    FMT = "[%(asctime)s] [%(levelname)-8s] %(message)s"
    DATE = "%Y-%m-%d %H:%M:%S"

    def format(self, record):
        colour = COLOURS.get(record.levelname, "")
        reset  = COLOURS["RESET"]
        formatter = logging.Formatter(
            f"{colour}{self.FMT}{reset}", datefmt=self.DATE
        )
        return formatter.format(record)

class PlainFormatter(logging.Formatter):
    FMT  = "[%(asctime)s] [%(levelname)-8s] %(message)s"
    DATE = "%Y-%m-%d %H:%M:%S"
    def __init__(self):
        super().__init__(self.FMT, datefmt=self.DATE)

def setup_logging(level: int = logging.DEBUG) -> logging.Logger:
    logger = logging.getLogger("LotteryPredictor")
    logger.setLevel(level)

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(ColourFormatter())

    # Rotating file handler (5 MB × 3 backups)
    fh = RotatingFileHandler(LOG_FILE, maxBytes=5_242_880, backupCount=3, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(PlainFormatter())

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger

log = setup_logging()

# ═════════════════════════════════════════════════════════════════════════════
#  CONFIGURATION  — edit these before running
# ═════════════════════════════════════════════════════════════════════════════

DB_CONFIG = {
    "driver":   "ODBC Driver 17 for SQL Server",   # or 18
    "server":   "DB_SERVER",                 # e.g. localhost\\SQLEXPRESS
    "database": "DB_NAME",
    "username": "DB_USER",
    "password": "DB_PASSWORD",
    # Set to True to use Windows Authentication instead of SQL auth
    "trusted_connection": False,
}

# Table / query
SQL_QUERY = """
    SELECT
        [date],
        [game],
        [name],
        [numbers],
        [jackpot],
        [event]
    FROM dbo.LotteryResults
    WHERE [name] = 'Super Lotto'
    ORDER BY [date] ASC
"""

# Model hyperparameters
SEQUENCE_LEN   = 10      # look-back window for LSTM
EPOCHS         = 80
BATCH_SIZE     = 32
LSTM_UNITS     = 128
DROPOUT_RATE   = 0.30
TEST_SPLIT     = 0.15    # 15 % held-out for evaluation
RANDOM_SEED    = 42

# How many future draws to predict
N_PREDICTIONS  = 5

# ═════════════════════════════════════════════════════════════════════════════
#  DATABASE LAYER
# ═════════════════════════════════════════════════════════════════════════════

def build_connection_string(cfg: dict) -> str:
    if cfg.get("trusted_connection"):
        return (
            f"DRIVER={{{cfg['driver']}}};"
            f"SERVER={cfg['server']};"
            f"DATABASE={cfg['database']};"
            "Trusted_Connection=yes;"
        )
    return (
        f"DRIVER={{{cfg['driver']}}};"
        f"SERVER={cfg['server']};"
        f"DATABASE={cfg['database']};"
        f"UID={cfg['username']};"
        f"PWD={cfg['password']};"
    )


def fetch_lottery_data(cfg: dict, query: str) -> pd.DataFrame:
    """Connect to SQL Server and return raw DataFrame."""
    log.info("=" * 70)
    log.info("STEP 1 — Connecting to SQL Server")
    log.info("=" * 70)

    try:
        import pyodbc
    except ImportError:
        log.error("pyodbc not installed.  Run:  pip install pyodbc --break-system-packages")
        raise

    conn_str = build_connection_string(cfg)
    log.debug("Connection string built (password redacted)")

    try:
        log.info(f"Connecting → server='{cfg['server']}'  db='{cfg['database']}'")
        conn = pyodbc.connect(conn_str, timeout=30)
        log.info("Connection established ✓")

        log.debug(f"Executing query:\n{query.strip()}")
        df = pd.read_sql(query, conn)
        conn.close()

        log.info(f"Fetched {len(df):,} rows from the database ✓")
        return df

    except Exception as exc:
        log.error(f"Database error: {exc}")
        raise


# ═════════════════════════════════════════════════════════════════════════════
#  DATA — SYNTHETIC FALLBACK (used when no live DB is available)
# ═════════════════════════════════════════════════════════════════════════════

def generate_synthetic_data(n: int = 500, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """
    Generate realistic-looking lottery data for demonstration / unit-testing.
    Remove this function and call fetch_lottery_data() in production.
    """
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2019-01-07")

    for i in range(n):
        draw_date = start + pd.Timedelta(days=i * 3)          # ~twice a week
        main      = sorted(rng.choice(36, size=5, replace=False) + 1)
        bonus     = int(rng.integers(1, 11))
        jackpot   = round(float(rng.uniform(10, 500)), 2)
        rows.append({
            "date":    draw_date.strftime("%Y-%m-%d"),
            "game":    rng.choice(["EVENING", "MIDDAY"]),
            "name":    "Super Lotto",
            "numbers": f"{main[0]}-{main[1]}-{main[2]}-{main[3]}-{main[4]} + {bonus}",
            "jackpot": f"${jackpot}M",
            "event":   1000 + i,
        })

    df = pd.DataFrame(rows)
    log.warning("Using SYNTHETIC data — replace with fetch_lottery_data() for production.")
    log.info(f"Generated {len(df):,} synthetic draws ✓")
    return df


# ═════════════════════════════════════════════════════════════════════════════
#  DATA PREPROCESSING
# ═════════════════════════════════════════════════════════════════════════════

NUMBER_PATTERN = re.compile(
    r"^(\d{1,2})-(\d{1,2})-(\d{1,2})-(\d{1,2})-(\d{1,2})\s*\+\s*(\d{1,2})$"
)

def parse_numbers(raw: str) -> dict | None:
    """Parse '3-9-28-30-31 + 5' → {'n1':3,'n2':9,...,'bonus':5}"""
    m = NUMBER_PATTERN.match(str(raw).strip())
    if not m:
        return None
    n1, n2, n3, n4, n5, bonus = (int(x) for x in m.groups())
    return dict(n1=n1, n2=n2, n3=n3, n4=n4, n5=n5, bonus=bonus)


def preprocess(df: pd.DataFrame) -> pd.DataFrame:
    log.info("=" * 70)
    log.info("STEP 2 — Preprocessing")
    log.info("=" * 70)

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)

    log.info(f"Date range: {df['date'].min().date()} → {df['date'].max().date()}")
    log.info(f"Unique games: {df['game'].unique().tolist()}")

    # Parse number columns
    parsed = df["numbers"].apply(parse_numbers)
    bad    = parsed.isna().sum()
    if bad:
        log.warning(f"{bad} rows failed number parsing — dropping them")
    df = df[parsed.notna()].copy()
    parsed = parsed[parsed.notna()]

    nums_df = pd.DataFrame(parsed.tolist(), index=df.index)
    df = pd.concat([df, nums_df], axis=1)

    # Validation
    main_cols = ["n1", "n2", "n3", "n4", "n5"]
    invalid_main  = ((df[main_cols] < 1) | (df[main_cols] > 36)).any(axis=1).sum()
    invalid_bonus = ((df["bonus"] < 1) | (df["bonus"] > 10)).sum()
    if invalid_main:
        log.warning(f"{invalid_main} rows have main numbers outside 1-36 — dropping")
        df = df[~((df[main_cols] < 1) | (df[main_cols] > 36)).any(axis=1)]
    if invalid_bonus:
        log.warning(f"{invalid_bonus} rows have bonus outside 1-10 — dropping")
        df = df[(df["bonus"] >= 1) & (df["bonus"] <= 10)]

    # Engineering features
    df["day_of_week"]   = df["date"].dt.dayofweek          # 0=Mon
    df["month"]         = df["date"].dt.month
    df["week_of_year"]  = df["date"].dt.isocalendar().week.astype(int)
    df["main_sum"]      = df[main_cols].sum(axis=1)
    df["main_mean"]     = df[main_cols].mean(axis=1).round(2)
    df["main_std"]      = df[main_cols].std(axis=1).round(2)
    df["main_range"]    = df["n5"] - df["n1"]               # sorted so n5 ≥ n1
    df["even_count"]    = df[main_cols].apply(
        lambda r: (r % 2 == 0).sum(), axis=1
    )

    log.info(f"Clean rows after preprocessing: {len(df):,}")
    log.info(
        f"Main number stats — min={df[main_cols].values.min()}, "
        f"max={df[main_cols].values.max()}, "
        f"mean={df[main_cols].values.mean():.2f}"
    )
    log.info(
        f"Bonus stats — min={df['bonus'].min()}, max={df['bonus'].max()}, "
        f"mean={df['bonus'].mean():.2f}"
    )
    return df


# ═════════════════════════════════════════════════════════════════════════════
#  FEATURE / LABEL ENGINEERING
# ═════════════════════════════════════════════════════════════════════════════

TARGET_COLS  = ["n1", "n2", "n3", "n4", "n5", "bonus"]
FEATURE_COLS = [
    "n1", "n2", "n3", "n4", "n5", "bonus",
    "day_of_week", "month", "week_of_year",
    "main_sum", "main_mean", "main_std", "main_range", "even_count",
]


def normalise(arr: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    return (arr - lo) / (hi - lo + 1e-8)


def denormalise(arr: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    return arr * (hi - lo + 1e-8) + lo


def make_sequences(X: np.ndarray, y: np.ndarray, seq_len: int):
    """Sliding-window sequences for LSTM."""
    Xs, ys = [], []
    for i in range(len(X) - seq_len):
        Xs.append(X[i : i + seq_len])
        ys.append(y[i + seq_len])
    return np.array(Xs, dtype=np.float32), np.array(ys, dtype=np.float32)


def build_feature_matrix(df: pd.DataFrame):
    log.info("Building feature / label matrices …")

    feat  = df[FEATURE_COLS].values.astype(np.float32)
    label = df[TARGET_COLS].values.astype(np.float32)

    # Per-column min/max for normalisation
    lo = feat.min(axis=0)
    hi = feat.max(axis=0)

    feat_norm  = normalise(feat,  lo, hi)
    label_norm = normalise(label, df[TARGET_COLS].values.min(axis=0),
                                  df[TARGET_COLS].values.max(axis=0))

    # Store raw label bounds for inverse transform later
    label_lo = df[TARGET_COLS].values.min(axis=0)
    label_hi = df[TARGET_COLS].values.max(axis=0)

    log.info(f"Feature matrix shape: {feat_norm.shape}")
    return feat_norm, label_norm, lo, hi, label_lo, label_hi


# ═════════════════════════════════════════════════════════════════════════════
#  MODEL 1 — LSTM (TensorFlow / Keras)
# ═════════════════════════════════════════════════════════════════════════════

def train_lstm(feat_norm, label_norm, label_lo, label_hi,
               seq_len=SEQUENCE_LEN, epochs=EPOCHS, batch=BATCH_SIZE):
    log.info("=" * 70)
    log.info("STEP 3a — Training LSTM (TensorFlow/Keras)")
    log.info("=" * 70)

    try:
        import tensorflow as tf
        from tensorflow.keras import layers, Model, callbacks
        tf.random.set_seed(RANDOM_SEED)
        np.random.seed(RANDOM_SEED)
        log.info(f"TensorFlow version: {tf.__version__}")
    except ImportError:
        log.error("TensorFlow not installed.  pip install tensorflow --break-system-packages")
        return None, None

    X_seq, y_seq = make_sequences(feat_norm, label_norm, seq_len)
    split         = int(len(X_seq) * (1 - TEST_SPLIT))
    X_tr, X_te   = X_seq[:split], X_seq[split:]
    y_tr, y_te   = y_seq[:split], y_seq[split:]

    log.info(f"Train sequences: {len(X_tr):,}  |  Test sequences: {len(X_te):,}")

    # — Architecture
    inp  = layers.Input(shape=(seq_len, feat_norm.shape[1]))
    x    = layers.LSTM(LSTM_UNITS, return_sequences=True)(inp)
    x    = layers.Dropout(DROPOUT_RATE)(x)
    x    = layers.LSTM(LSTM_UNITS // 2)(x)
    x    = layers.Dropout(DROPOUT_RATE)(x)
    x    = layers.Dense(64, activation="relu")(x)
    x    = layers.BatchNormalization()(x)
    out  = layers.Dense(len(TARGET_COLS), activation="sigmoid")(x)

    model = Model(inp, out)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
        loss="mse",
        metrics=["mae"],
    )
    model.summary(print_fn=lambda s: log.debug(s))

    cb_list = [
        callbacks.EarlyStopping(patience=12, restore_best_weights=True,
                                monitor="val_loss", verbose=0),
        callbacks.ReduceLROnPlateau(factor=0.5, patience=5, min_lr=1e-6,
                                    monitor="val_loss", verbose=0),
    ]

    log.info(f"Fitting LSTM for up to {epochs} epochs …")
    hist = model.fit(
        X_tr, y_tr,
        validation_data=(X_te, y_te),
        epochs=epochs,
        batch_size=batch,
        callbacks=cb_list,
        verbose=0,
    )

    stopped_at = len(hist.history["loss"])
    best_val   = min(hist.history["val_loss"])
    log.info(f"LSTM training complete — stopped at epoch {stopped_at}, best val_loss={best_val:.6f}")

    # Evaluation
    test_loss, test_mae = model.evaluate(X_te, y_te, verbose=0)
    log.info(f"LSTM Test  →  loss={test_loss:.6f}  MAE={test_mae:.6f}")

    return model, X_seq[-1]           # last window: shape (seq_len, n_features)


# ═════════════════════════════════════════════════════════════════════════════
#  MODEL 2 — XGBoost (one regressor per target column)
# ═════════════════════════════════════════════════════════════════════════════

def train_xgboost(feat_norm, label_norm, label_lo, label_hi):
    log.info("=" * 70)
    log.info("STEP 3b — Training XGBoost (multi-output via wrapper)")
    log.info("=" * 70)

    try:
        from xgboost import XGBRegressor
        import xgboost as xgb
        log.info(f"XGBoost version: {xgb.__version__}")
    except ImportError:
        log.error("xgboost not installed.  pip install xgboost --break-system-packages")
        return None, None

    split    = int(len(feat_norm) * (1 - TEST_SPLIT))
    X_tr, X_te = feat_norm[:split], feat_norm[split:]
    y_tr, y_te = label_norm[:split], label_norm[split:]

    models  = {}
    metrics = {}

    for i, col in enumerate(TARGET_COLS):
        log.info(f"  XGBoost → fitting target '{col}' …")
        m = XGBRegressor(
            n_estimators       = 600,
            learning_rate      = 0.03,
            max_depth          = 5,
            subsample          = 0.8,
            colsample_bytree   = 0.8,
            reg_alpha          = 0.1,
            reg_lambda         = 1.0,
            random_state       = RANDOM_SEED,
            n_jobs             = -1,
            eval_metric        = "rmse",
            early_stopping_rounds = 20,
            verbosity          = 0,
        )
        m.fit(
            X_tr, y_tr[:, i],
            eval_set=[(X_te, y_te[:, i])],
            verbose=False,
        )
        preds = m.predict(X_te)
        mse   = np.mean((preds - y_te[:, i]) ** 2)
        mae   = np.mean(np.abs(preds - y_te[:, i]))
        log.info(f"    '{col}' — MSE={mse:.6f}  MAE={mae:.6f}")
        models[col]  = m
        metrics[col] = dict(mse=round(mse, 6), mae=round(mae, 6))

    log.info(f"XGBoost training complete ✓")
    log.debug(f"Per-target metrics: {json.dumps(metrics, indent=2)}")
    return models, feat_norm[-1:]    # last row as next-draw feature vector


# ═════════════════════════════════════════════════════════════════════════════
#  MODEL 3 — LightGBM (one regressor per target column)
# ═════════════════════════════════════════════════════════════════════════════

def train_lightgbm(feat_norm, label_norm, label_lo, label_hi):
    log.info("=" * 70)
    log.info("STEP 3c — Training LightGBM")
    log.info("=" * 70)

    try:
        import lightgbm as lgb
        log.info(f"LightGBM version: {lgb.__version__}")
    except ImportError:
        log.error("lightgbm not installed.  pip install lightgbm --break-system-packages")
        return None, None

    split    = int(len(feat_norm) * (1 - TEST_SPLIT))
    X_tr, X_te = feat_norm[:split], feat_norm[split:]
    y_tr, y_te = label_norm[:split], label_norm[split:]

    models  = {}
    metrics = {}

    for i, col in enumerate(TARGET_COLS):
        log.info(f"  LightGBM → fitting target '{col}' …")
        train_ds = lgb.Dataset(X_tr, label=y_tr[:, i])
        valid_ds = lgb.Dataset(X_te, label=y_te[:, i], reference=train_ds)

        params = {
            "objective":        "regression",
            "metric":           "rmse",
            "num_leaves":       63,
            "learning_rate":    0.03,
            "feature_fraction": 0.8,
            "bagging_fraction": 0.8,
            "bagging_freq":     5,
            "lambda_l1":        0.1,
            "lambda_l2":        1.0,
            "verbose":         -1,
            "seed":             RANDOM_SEED,
        }

        cb = lgb.early_stopping(stopping_rounds=30, verbose=False)
        m  = lgb.train(
            params, train_ds,
            num_boost_round      = 800,
            valid_sets           = [valid_ds],
            callbacks            = [cb],
        )

        preds = m.predict(X_te)
        mse   = np.mean((preds - y_te[:, i]) ** 2)
        mae   = np.mean(np.abs(preds - y_te[:, i]))
        log.info(f"    '{col}' — MSE={mse:.6f}  MAE={mae:.6f}")
        models[col]  = m
        metrics[col] = dict(mse=round(mse, 6), mae=round(mae, 6))

    log.info(f"LightGBM training complete ✓")
    log.debug(f"Per-target metrics: {json.dumps(metrics, indent=2)}")
    return models, feat_norm[-1:]


# ═════════════════════════════════════════════════════════════════════════════
#  PREDICTION  &  POST-PROCESSING
# ═════════════════════════════════════════════════════════════════════════════

def clip_and_round(value: float, lo: int, hi: int) -> int:
    return int(np.clip(round(value), lo, hi))


def postprocess_prediction(raw_norm: np.ndarray, label_lo: np.ndarray,
                           label_hi: np.ndarray) -> dict:
    """Inverse-normalise, round, enforce valid ranges, remove duplicates."""
    raw = denormalise(raw_norm, label_lo, label_hi)

    main_numbers = [clip_and_round(raw[i], 1, 36) for i in range(5)]
    bonus        = clip_and_round(raw[5], 1, 10)

    # Deduplicate main numbers (replace with nearest unused value)
    seen = set()
    fixed = []
    for n in main_numbers:
        orig = n
        while n in seen:
            n = (n % 36) + 1       # wrap around
        seen.add(n)
        if n != orig:
            log.debug(f"  Duplicate main number {orig} → replaced with {n}")
        fixed.append(n)

    fixed.sort()
    return {"main": fixed, "bonus": bonus}


def predict_lstm(model, last_window: np.ndarray, label_lo, label_hi,
                 n: int = N_PREDICTIONS) -> list[dict]:
    if model is None:
        return []
    log.info(f"LSTM → generating {n} prediction(s) …")
    predictions = []
    window = last_window.copy()   # shape (seq_len, n_features)

    for step in range(n):
        inp  = window[np.newaxis, ...]          # (1, seq_len, n_features)
        pred = model.predict(inp, verbose=0)[0] # (6,) normalised
        p    = postprocess_prediction(pred, label_lo, label_hi)
        predictions.append(p)
        log.debug(f"  LSTM draw {step+1}: {p}")

        # Roll window forward: append prediction as the new last row
        new_row = window[-1].copy()
        new_row[:6] = pred           # update the 6 target features
        window = np.vstack([window[1:], new_row])

    return predictions


def predict_tabular(models: dict | None, last_row: np.ndarray,
                    label_lo, label_hi, model_name: str,
                    n: int = N_PREDICTIONS) -> list[dict]:
    if models is None:
        return []
    log.info(f"{model_name} → generating {n} prediction(s) …")
    predictions = []
    row = last_row.copy()           # shape (1, n_features)

    for step in range(n):
        raw_norm = np.array([
            models[col].predict(row)[0] for col in TARGET_COLS
        ], dtype=np.float32)
        p = postprocess_prediction(raw_norm, label_lo, label_hi)
        predictions.append(p)
        log.debug(f"  {model_name} draw {step+1}: {p}")

        # Roll the feature vector: replace the 6 number features with new pred
        row = row.copy()
        row[0, :6] = raw_norm

    return predictions


# ═════════════════════════════════════════════════════════════════════════════
#  ENSEMBLE / FREQUENCY ANALYSIS
# ═════════════════════════════════════════════════════════════════════════════

def ensemble_vote(all_preds: dict[str, list[dict]]) -> list[dict]:
    """
    Simple frequency vote across all model predictions.
    For each future draw position, pick the numbers that appear most often.
    """
    log.info("=" * 70)
    log.info("STEP 5 — Ensemble voting across models")
    log.info("=" * 70)

    n_draws = max(len(v) for v in all_preds.values())
    ensemble = []

    for draw_i in range(n_draws):
        main_counter  = {}
        bonus_counter = {}

        for model_name, preds in all_preds.items():
            if draw_i >= len(preds):
                continue
            p = preds[draw_i]
            for num in p["main"]:
                main_counter[num] = main_counter.get(num, 0) + 1
            b = p["bonus"]
            bonus_counter[b] = bonus_counter.get(b, 0) + 1

        # Top 5 main numbers by vote count
        top_main = sorted(main_counter, key=main_counter.get, reverse=True)[:5]
        top_main.sort()

        # Ensure exactly 5 unique numbers
        if len(top_main) < 5:
            for num in range(1, 37):
                if num not in top_main:
                    top_main.append(num)
                if len(top_main) == 5:
                    break
            top_main.sort()

        top_bonus = max(bonus_counter, key=bonus_counter.get)
        result = {"main": top_main, "bonus": top_bonus}
        ensemble.append(result)
        log.info(f"  Ensemble draw {draw_i+1}: {result}")

    return ensemble


def frequency_analysis(df: pd.DataFrame):
    """Log the most / least common numbers as a sanity check."""
    log.info("=" * 70)
    log.info("STEP 4 — Historical frequency analysis")
    log.info("=" * 70)

    main_cols = ["n1", "n2", "n3", "n4", "n5"]
    all_main  = df[main_cols].values.flatten()
    freq_main = pd.Series(all_main).value_counts().sort_index()

    top5    = freq_main.nlargest(5).index.tolist()
    bottom5 = freq_main.nsmallest(5).index.tolist()
    freq_bonus = df["bonus"].value_counts().sort_index()

    log.info(f"Most  frequent main numbers: {top5}")
    log.info(f"Least frequent main numbers: {bottom5}")
    log.info(f"Bonus frequency dist:\n{freq_bonus.to_string()}")
    return freq_main, freq_bonus


# ═════════════════════════════════════════════════════════════════════════════
#  RESULTS  PRINTER
# ═════════════════════════════════════════════════════════════════════════════

def print_results(all_preds: dict[str, list[dict]], ensemble: list[dict]):
    log.info("=" * 70)
    log.info("PREDICTED FUTURE DRAWS")
    log.info("=" * 70)

    for model_name, preds in all_preds.items():
        log.info(f"\n── {model_name} ──")
        for i, p in enumerate(preds, 1):
            main_str = " - ".join(str(n) for n in p["main"])
            log.info(f"  Draw {i}: {main_str}  + {p['bonus']}")

    log.info(f"\n── ENSEMBLE (Voted) ──")
    for i, p in enumerate(ensemble, 1):
        main_str = " - ".join(str(n) for n in p["main"])
        log.info(f"  Draw {i}: {main_str}  + {p['bonus']}")

    log.info("=" * 70)
    log.info("⚠  DISCLAIMER: Lottery outcomes are random events. These")
    log.info("   predictions are statistical patterns only and carry NO")
    log.info("   guarantee of correctness. Play responsibly.")
    log.info("=" * 70)


# ═════════════════════════════════════════════════════════════════════════════
#  SAVE RESULTS TO CSV
# ═════════════════════════════════════════════════════════════════════════════

def save_predictions(all_preds: dict, ensemble: list[dict], out_dir="outputs"):
    Path(out_dir).mkdir(exist_ok=True)
    ts    = datetime.now().strftime("%Y%m%d_%H%M%S")
    rows  = []

    for model_name, preds in all_preds.items():
        for i, p in enumerate(preds, 1):
            rows.append({
                "model":        model_name,
                "draw_number":  i,
                "n1": p["main"][0], "n2": p["main"][1], "n3": p["main"][2],
                "n4": p["main"][3], "n5": p["main"][4],
                "bonus":        p["bonus"],
                "numbers_str":  f"{'-'.join(str(n) for n in p['main'])} + {p['bonus']}",
            })

    for i, p in enumerate(ensemble, 1):
        rows.append({
            "model":        "ENSEMBLE",
            "draw_number":  i,
            "n1": p["main"][0], "n2": p["main"][1], "n3": p["main"][2],
            "n4": p["main"][3], "n5": p["main"][4],
            "bonus":        p["bonus"],
            "numbers_str":  f"{'-'.join(str(n) for n in p['main'])} + {p['bonus']}",
        })

    out_path = Path(out_dir) / f"predictions_{ts}.csv"
    pd.DataFrame(rows).to_csv(out_path, index=False)
    log.info(f"Predictions saved → {out_path}")
    return out_path


# ═════════════════════════════════════════════════════════════════════════════
#  MAIN
# ═════════════════════════════════════════════════════════════════════════════

def main():
    log.info("╔══════════════════════════════════════════════════════════════╗")
    log.info("║          Super Lotto AI Predictor  — Starting               ║")
    log.info("╚══════════════════════════════════════════════════════════════╝")
    log.info(f"Log file: {LOG_FILE}")

    # ── 1. DATA INGESTION ────────────────────────────────────────────────
    USE_SYNTHETIC = False   # ← set False in production; use fetch_lottery_data()

    if USE_SYNTHETIC:
        raw_df = generate_synthetic_data(n=600)
    else:
        raw_df = fetch_lottery_data(DB_CONFIG, SQL_QUERY)

    # ── 2. PREPROCESSING ─────────────────────────────────────────────────
    df = preprocess(raw_df)

    # ── 3. FEATURE MATRIX ─────────────────────────────────────────────────
    feat_norm, label_norm, feat_lo, feat_hi, label_lo, label_hi = \
        build_feature_matrix(df)

    # ── 4. FREQUENCY ANALYSIS ────────────────────────────────────────────
    frequency_analysis(df)

    # ── 5. MODEL TRAINING ─────────────────────────────────────────────────
    all_predictions: dict[str, list[dict]] = {}

    # — LSTM
    lstm_model, lstm_last_window = train_lstm(
        feat_norm, label_norm, label_lo, label_hi
    )
    if lstm_model is not None:
        lstm_preds = predict_lstm(lstm_model, lstm_last_window, label_lo, label_hi)
        all_predictions["LSTM"] = lstm_preds

    # — XGBoost
    xgb_models, xgb_last_row = train_xgboost(feat_norm, label_norm, label_lo, label_hi)
    if xgb_models is not None:
        xgb_preds = predict_tabular(xgb_models, xgb_last_row, label_lo, label_hi, "XGBoost")
        all_predictions["XGBoost"] = xgb_preds

    # — LightGBM
    lgb_models, lgb_last_row = train_lightgbm(feat_norm, label_norm, label_lo, label_hi)
    if lgb_models is not None:
        lgb_preds = predict_tabular(lgb_models, lgb_last_row, label_lo, label_hi, "LightGBM")
        all_predictions["LightGBM"] = lgb_preds

    # ── 6. ENSEMBLE ──────────────────────────────────────────────────────
    ensemble = ensemble_vote(all_predictions)

    # ── 7. RESULTS ───────────────────────────────────────────────────────
    print_results(all_predictions, ensemble)

    # ── 8. SAVE ──────────────────────────────────────────────────────────
    out_path = save_predictions(all_predictions, ensemble)

    log.info("╔══════════════════════════════════════════════════════════════╗")
    log.info("║               Pipeline complete ✓                           ║")
    log.info("╚══════════════════════════════════════════════════════════════╝")
    return out_path


if __name__ == "__main__":
    main()