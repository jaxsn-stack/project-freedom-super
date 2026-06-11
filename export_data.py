import os
import csv
import logging
import sys
from pathlib import Path
import pyodbc
from dotenv import load_dotenv
import get_top_predictions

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
    
    logger = logging.getLogger("DataExporter")
    logger.setLevel(logging.INFO)
    
    formatter = logging.Formatter('[%(asctime)s] [%(levelname)-8s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    log_file = log_dir / "data_export.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger

def get_connection():
    conn_str = (
        f"DRIVER={{{os.getenv('DB_DRIVER')}}};"
        f"SERVER={os.getenv('DB_SERVER')};"
        f"DATABASE={os.getenv('DB_DATABASE')};"
        f"Trusted_Connection={os.getenv('DB_TRUSTED_CONNECTION')};"
    )
    return pyodbc.connect(conn_str)

def main():
    logger = setup_logging()
    logger.info("Starting clean data export from database...")
    
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)
    output_file = output_dir / "cleaned_lottery_data.csv"
    
    query = """
    SELECT [DATE]
          ,[NUMBER_1]
          ,[NUMBER_2]
          ,[NUMBER_3]
          ,[NUMBER_4]
          ,[NUMBER_5]
          ,[BONUS_BALL]
      FROM [dbo].[vw_LotteryResultsFormatted]
      ORDER BY DATE
    """
    
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        logger.info("Executing query on view [vw_LotteryResultsFormatted]...")
        cursor.execute(query)
        
        rows = cursor.fetchall()
        headers = [column[0] for column in cursor.description]
        
        logger.info(f"Retrieved {len(rows)} record(s) from database.")
        
        logger.info(f"Writing records to {output_file}...")
        with open(output_file, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for row in rows:
                writer.writerow(row)
                
        logger.info(f"Successfully exported data to {output_file} ✓")
        
        # Automatically trigger the prediction pipeline
        logger.info("Triggering Top 24 Prediction Pipeline...")
        get_top_predictions.main()
        
    except Exception as e:
        logger.critical(f"Export failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if conn:
            conn.close()
            logger.info("Database connection closed.")

if __name__ == "__main__":
    main()
