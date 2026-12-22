import time
from datetime import datetime
import requests
import xml.etree.ElementTree as ET
from sqlalchemy.orm import Session
from xml_parsing import parse_record_oai
from models import HarvestState
import os
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv("OAI_BASE_URL")
OAI_SET = os.getenv("OAI_SET")

OAI_NS = "{http://www.openarchives.org/OAI/2.0/}"

def run_oai_harvest(engine, store_records_bulk, incremental=True):
    """
    Harvest records via OAI-PMH (initial or incremental).
    Uses batch-oriented storage and can resume if interrupted.
    """

    session = Session(engine)

    # === Check last run state ===
    last_state = session.query(HarvestState).order_by(HarvestState.id.desc()).first()

    if last_state and last_state.status == "interrupted":
        print("Resuming interrupted harvest...")
        start_time = last_state.start_time
        resumption_token = last_state.last_token
    else:
        print("Starting new harvest...")
        start_time = datetime.utcnow()
        resumption_token = None

        # Insert new state row
        last_state = HarvestState(
            start_time=start_time,
            status="running",
            last_token=None
        )
        session.add(last_state)
        session.commit()

    try:
        # === Main harvesting loop ===
        while True:
            if resumption_token:
                url = f"{BASE_URL}?verb=ListRecords&resumptionToken={resumption_token}"
            else:
                if incremental:
                    url = (
                        f"{BASE_URL}?verb=ListRecords"
                        f"&metadataPrefix=marc21"
                        f"&from={last_state.start_time.date()}"
                        f"&set=UNIGE_ALL"
                    )
                else:
                    url = (
                        f"{BASE_URL}?verb=ListRecords"
                        f"&metadataPrefix=marc21"
                        f"&set=UNIGE_ALL"
                    )

            response = requests.get(url, timeout=60)
            response.raise_for_status()

            root = ET.fromstring(response.content)

            # === Parse all records in this batch ===
            parsed_batch = []
            for record_el in root.findall(f".//{OAI_NS}record"):
                record_data = parse_record_oai(record_el)
                parsed_batch.append(record_data)

            # === Bulk insert/update ===
            if parsed_batch:
                store_records_bulk(session, parsed_batch)

            # === Handle resumption token ===
            rt_el = root.find(f".//{OAI_NS}resumptionToken")
            if rt_el is not None and rt_el.text:
                resumption_token = rt_el.text.strip()
                last_state.last_token = resumption_token
                session.commit()
                print("Continuing with next batch...")
            else:
                break

        # === Completed ===
        last_state.end_time = datetime.utcnow()
        last_state.status = "completed"
        last_state.last_token = None
        session.commit()

        elapsed = last_state.end_time - last_state.start_time
        print(f"OAI harvest completed in {elapsed}")

    except KeyboardInterrupt:
        print("Harvest interrupted manually (Ctrl+C)")
        last_state.status = "interrupted"
        last_state.last_token = resumption_token
        session.commit()

        elapsed = datetime.utcnow() - last_state.start_time
        print(f"Elapsed time so far: {elapsed}")

    except Exception as e:
        print(f"Harvest interrupted by error: {e}")
        last_state.status = "interrupted"
        last_state.last_token = resumption_token
        session.commit()

        elapsed = datetime.utcnow() - last_state.start_time
        print(f"Elapsed time so far: {elapsed}")
