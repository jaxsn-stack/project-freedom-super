import os
import sys
import csv
import logging
from datetime import datetime
from pathlib import Path
import pyodbc
from dotenv import load_dotenv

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
    log_file = log_dir / f"db_loader_{timestamp}.log"
    
    # Configure logger
    logger = logging.getLogger("DBLoader")
    logger.setLevel(logging.DEBUG)
    
    # Formatter matching existing logs
    formatter = logging.Formatter('[%(asctime)s] [%(levelname)-8s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler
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

def create_table_if_not_exists(cursor, logger):
    table_name = "past_results"
    
    # Check if table exists in the database
    check_query = """
    SELECT COUNT(*) 
    FROM sys.tables t
    JOIN sys.schemas s ON t.schema_id = s.schema_id
    WHERE t.name = ?
    """
    cursor.execute(check_query, table_name)
    exists = cursor.fetchone()[0] > 0
    
    if not exists:
        logger.info(f"Table '{table_name}' does not exist. Creating table...")
        create_query = f"""
        CREATE TABLE {table_name} (
            date DATE NOT NULL,
            game VARCHAR(50) NOT NULL,
            name VARCHAR(100) NOT NULL,
            numbers VARCHAR(100) NOT NULL,
            jackpot VARCHAR(50),
            event INT PRIMARY KEY
        );
        """
        cursor.execute(create_query)
        logger.info(f"Table '{table_name}' created successfully.")
    else:
        logger.info(f"Table '{table_name}' already exists.")

def load_csv_files(folder_path, logger):
    folder = Path(folder_path)
    if not folder.exists():
        logger.error(f"Folder '{folder_path}' does not exist.")
        return []
        
    csv_files = list(folder.glob("*.csv"))
    logger.info(f"Found {len(csv_files)} CSV file(s) in '{folder_path}'.")
    
    all_rows = []
    seen_events_in_csv = set()
    
    for csv_file in csv_files:
        logger.info(f"Reading file: {csv_file.name}")
        try:
            with open(csv_file, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                
                # Check for standard headers
                required_headers = {'date', 'game', 'name', 'numbers', 'jackpot', 'event'}
                if not required_headers.issubset(set(reader.fieldnames or [])):
                    logger.warning(f"File {csv_file.name} is missing some required headers. Skipping.")
                    continue
                
                row_count = 0
                for row in reader:
                    try:
                        event_val = int(row['event'].strip())
                        date_val = row['date'].strip()
                        
                        # Basic validation of date format YYYY-MM-DD
                        datetime.strptime(date_val, "%Y-%m-%d")
                        
                        game_val = row['game'].strip()
                        name_val = row['name'].strip()
                        numbers_val = row['numbers'].strip()
                        jackpot_val = row['jackpot'].strip() if row['jackpot'] else None
                        
                        # Deduplicate within the CSV files
                        if event_val in seen_events_in_csv:
                            logger.debug(f"Duplicate event {event_val} found in CSV files. Skipping duplicate row.")
                            continue
                        
                        seen_events_in_csv.add(event_val)
                        
                        all_rows.append((
                            date_val,
                            game_val,
                            name_val,
                            numbers_val,
                            jackpot_val,
                            event_val
                        ))
                        row_count += 1
                    except ValueError as ve:
                        logger.warning(f"Skipping row with invalid data in {csv_file.name}: {row}. Error: {ve}")
                        
                logger.info(f"Loaded {row_count} valid row(s) from {csv_file.name}")
        except Exception as e:
            logger.error(f"Error reading file {csv_file.name}: {e}")
            
    return all_rows

def insert_data_to_db(conn, data_rows, logger):
    if not data_rows:
        logger.info("No data loaded from CSVs. Nothing to insert.")
        return 0
        
    cursor = conn.cursor()
    try:
        # Get existing event IDs to prevent duplicates
        logger.info("Fetching existing event IDs from database...")
        cursor.execute("SELECT event FROM past_results")
        existing_events = {row[0] for row in cursor.fetchall()}
        logger.info(f"Found {len(existing_events)} existing event(s) in database.")
        
        # Filter rows to only insert new ones
        rows_to_insert = [r for r in data_rows if r[5] not in existing_events]
        
        if not rows_to_insert:
            logger.info("All records from CSVs already exist in the database. No new inserts needed.")
            return 0
            
        logger.info(f"Preparing to insert {len(rows_to_insert)} new row(s) into database...")
        
        try:
            cursor.fast_executemany = True
            logger.debug("Enabled fast_executemany for bulk insert.")
        except Exception as e:
            logger.debug(f"fast_executemany not supported or failed to set: {e}")
            
        insert_query = """
        INSERT INTO past_results (date, game, name, numbers, jackpot, event)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        
        # Batch insert
        batch_size = 1000
        for i in range(0, len(rows_to_insert), batch_size):
            batch = rows_to_insert[i:i+batch_size]
            cursor.executemany(insert_query, batch)
            logger.info(f"Inserted batch {i // batch_size + 1} ({len(batch)} rows)...")
            
        conn.commit()
        logger.info(f"Successfully committed {len(rows_to_insert)} new row(s) to the database.")
        return len(rows_to_insert)
        
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error during insertion: {e}")
        raise e
    finally:
        cursor.close()

def main():
    logger, log_file = setup_logging()
    
    logger.info("╔══════════════════════════════════════════════════════════════╗")
    logger.info("║          Lottery Data DB Loader  — Starting                  ║")
    logger.info("╚══════════════════════════════════════════════════════════════╝")
    logger.info(f"Log file: {log_file}")
    
    conn = None
    try:
        # Step 1: Connect to DB
        logger.info("STEP 1 — Connecting to SQL Server...")
        conn = get_connection()
        logger.info("Connected successfully ✓")
        
        # Step 2: Ensure table exists
        logger.info("STEP 2 — Checking table structure...")
        with conn.cursor() as cursor:
            create_table_if_not_exists(cursor, logger)
        conn.commit()
        
        # Step 3: Load data from CSV files
        logger.info("STEP 3 — Reading CSV files from 'past-results'...")
        data_rows = load_csv_files("past-results", logger)
        logger.info(f"Total unique rows loaded from CSV files: {len(data_rows)}")
        
        # Step 4: Insert data into DB
        logger.info("STEP 4 — Writing data to database...")
        inserted_count = insert_data_to_db(conn, data_rows, logger)
        
        logger.info("╔══════════════════════════════════════════════════════════════╗")
        logger.info(f"║   Pipeline complete! {inserted_count:<3} records inserted.                  ║")
        logger.info("╚══════════════════════════════════════════════════════════════╝")
        
    except Exception as e:
        logger.critical(f"Pipeline failed due to unexpected error: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if conn:
            conn.close()
            logger.info("Database connection closed.")

if __name__ == "__main__":
    main()