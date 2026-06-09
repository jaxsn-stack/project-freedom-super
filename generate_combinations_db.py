import os
import sys
import csv
import logging
from datetime import datetime
from pathlib import Path
import itertools
import pyodbc
from dotenv import load_dotenv

# Load variables from .env
load_dotenv()

# Force standard output/error to UTF-8 on Windows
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
    log_file = log_dir / f"generate_combinations_{timestamp}.log"
    
    logger = logging.getLogger("CombinationGenerator")
    logger.setLevel(logging.INFO)
    
    formatter = logging.Formatter('[%(asctime)s] [%(levelname)-8s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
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

def load_past_draws(file_path):
    past_draws = set()
    if not Path(file_path).exists():
        return past_draws
    with open(file_path, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if (row['NUMBER_1'] and row['NUMBER_2'] and 
                row['NUMBER_3'] and row['NUMBER_4'] and 
                row['NUMBER_5'] and row['BONUS_BALL']):
                try:
                    past_draws.add((
                        int(row['NUMBER_1']),
                        int(row['NUMBER_2']),
                        int(row['NUMBER_3']),
                        int(row['NUMBER_4']),
                        int(row['NUMBER_5']),
                        int(row['BONUS_BALL'])
                    ))
                except ValueError:
                    continue
    return past_draws

def main():
    logger, log_file = setup_logging()
    logger.info("╔══════════════════════════════════════════════════════════════╗")
    logger.info("║          All Possible Results Generator — Starting           ║")
    logger.info("╚══════════════════════════════════════════════════════════════╝")
    logger.info(f"Log file: {log_file}")
    
    past_file = "outputs/cleaned_lottery_data.csv"
    logger.info(f"Loading past draws from '{past_file}' to exclude...")
    past_draws = load_past_draws(past_file)
    logger.info(f"Loaded {len(past_draws)} past draw(s) to exclude.")
    
    # 1. Generate combinations
    logger.info("Generating all combinations of 5 main numbers (1..35)...")
    mains = list(itertools.combinations(range(1, 36), 5))
    logger.info(f"Total combinations of 5 main numbers: {len(mains):,}")
    
    # 2. Filter out sequential main numbers (e.g. 1-2-3-4-5)
    logger.info("Filtering out sequential series (e.g., 1-2-3-4-5)...")
    filtered_mains = []
    for c in mains:
        if (c[1] - c[0] == 1 and 
            c[2] - c[1] == 1 and 
            c[3] - c[2] == 1 and 
            c[4] - c[3] == 1):
            continue
        filtered_mains.append(c)
    
    logger.info(f"Main number combinations after sequential filtering: {len(filtered_mains):,}")
    
    # 3. Add bonus balls and exclude past draws
    logger.info("Adding bonus balls (1..10) and filtering out past draws...")
    final_combinations = []
    for c in filtered_mains:
        for bonus in range(1, 11):
            comb = c + (bonus,)
            if comb not in past_draws:
                final_combinations.append(comb)
                
    total_combinations = len(final_combinations)
    logger.info(f"Total allowable combinations to insert: {total_combinations:,}")
    
    # 4. Connect to database and insert in batches
    logger.info("Connecting to SQL Server database...")
    conn = get_connection()
    cursor = conn.cursor()
    
    table_name = "all_possible_results"
    try:
        # Create table
        logger.info(f"Creating table '{table_name}' if it does not exist (will drop existing table)...")
        create_sql = f"""
        IF OBJECT_ID('dbo.{table_name}', 'U') IS NOT NULL
            DROP TABLE dbo.{table_name};
            
        CREATE TABLE dbo.{table_name} (
            combination_id INT IDENTITY(1,1) PRIMARY KEY,
            number_1 TINYINT NOT NULL,
            number_2 TINYINT NOT NULL,
            number_3 TINYINT NOT NULL,
            number_4 TINYINT NOT NULL,
            number_5 TINYINT NOT NULL,
            bonus_ball TINYINT NOT NULL,
            formatted_numbers VARCHAR(30) NOT NULL
        );
        """
        cursor.execute(create_sql)
        conn.commit()
        logger.info(f"Table '{table_name}' created successfully.")
        
        # Insert data
        logger.info("Starting batch insertions...")
        insert_query = f"""
        INSERT INTO dbo.{table_name} (
            number_1, number_2, number_3, number_4, number_5, bonus_ball, formatted_numbers
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        
        try:
            cursor.fast_executemany = True
            logger.info("Enabled fast_executemany for bulk insertion.")
        except Exception as e:
            logger.warning(f"fast_executemany not supported: {e}")
            
        batch_size = 50000
        batch = []
        
        start_time = datetime.now()
        
        for idx, comb in enumerate(final_combinations):
            formatted = f"{comb[0]:02d}-{comb[1]:02d}-{comb[2]:02d}-{comb[3]:02d}-{comb[4]:02d} + {comb[5]}"
            batch.append((
                comb[0],
                comb[1],
                comb[2],
                comb[3],
                comb[4],
                comb[5],
                formatted
            ))
            
            if len(batch) == batch_size or idx == total_combinations - 1:
                cursor.executemany(insert_query, batch)
                conn.commit()
                elapsed = (datetime.now() - start_time).total_seconds()
                logger.info(f"Inserted {idx + 1:,} / {total_combinations:,} rows... ({elapsed:.1f}s elapsed)")
                batch = []
                
        logger.info("╔══════════════════════════════════════════════════════════════╗")
        logger.info(f"║   Successfully inserted all {total_combinations:,} combinations!  ║")
        logger.info("╚══════════════════════════════════════════════════════════════╝")
        
    except Exception as e:
        conn.rollback()
        logger.critical(f"Generation failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        cursor.close()
        conn.close()
        logger.info("Database connection closed.")

if __name__ == "__main__":
    main()
