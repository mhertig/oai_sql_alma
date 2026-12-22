from sqlalchemy import create_engine
from harvest_manager import run_oai_harvest
from storage_logic import store_records_bulk  # your DB insert/update logic
from harvest_tar import run_tar_harvest
from pathlib import Path
import os
from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()

DB_URI = URL.create(
    drivername="postgresql+psycopg2",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
)

engine = create_engine(DB_URI)

folder = Path("ALMA_BIB_BKP_20250731")
tar_files = sorted(folder.glob("*.tar.gz"))

def main():
    engine = create_engine(DB_URI)

    # Choose mode (initial vs incremental)
    incremental = True # or True
    run_oai_harvest(engine, store_records_bulk, incremental=incremental)
    # run_tar_harvest(engine, store_records_bulk, tar_files)

if __name__ == "__main__":
    main()
