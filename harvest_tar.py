import tarfile
import xml.etree.ElementTree as ET
from datetime import datetime
from sqlalchemy.orm import Session
from xml_parsing import parse_record_tar
from models import HarvestState

def run_tar_harvest(engine, store_records_bulk, tar_paths, batch_size: int = 1000):
    """
    Initialize DB from a dump of .tar.gz files containing MARCXML.
    """
    session = Session(engine)

    # Track harvest state
    start_time = datetime.utcnow()
    state = HarvestState(
        start_time=start_time,
        status="running",
        last_token=None
    )
    session.add(state)
    session.commit()

    total_records = 0
    batch: list[dict] = []  # <-- only dicts go here!

    try:
        for tar_file in tar_paths:
            with tarfile.open(tar_file, "r:gz") as tar:
                for member in tar.getmembers():
                    if member.isfile() and member.name.endswith(".xml"):
                        print(f"found file: {member.name}")
                        with tar.extractfile(member) as f:
                            tree = ET.parse(f)
                            root = tree.getroot()
                            for record_elem in root.findall(".//record"):
                                parsed = parse_record_tar(record_elem)

                                # safety: only dicts can go into batch
                                if not isinstance(parsed, dict):
                                    raise TypeError(
                                        f"parse_record_tar must return dict, got {type(parsed)}"
                                    )

                                batch.append(parsed)

                                if len(batch) >= batch_size:
                                    store_records_bulk(session, batch)
                                    total_records += len(batch)
                                    batch.clear()

                # flush any leftovers after finishing one tar file
                if batch:
                    store_records_bulk(session, batch)
                    total_records += len(batch)
                    batch.clear()

            session.commit()

        # Finalize harvest state
        state.end_time = datetime.utcnow()
        state.status = "completed"
        session.commit()

        elapsed = state.end_time - state.start_time
        print(f"Tar.gz harvest completed in {elapsed}")
        print(f"Total records processed: {total_records}")

    except KeyboardInterrupt:
        print("Harvest interrupted manually (Ctrl+C)")
        state.status = "interrupted"
        session.commit()

        elapsed = datetime.utcnow() - state.start_time
        print(f"Elapsed time so far: {elapsed}")

    except Exception as e:
        print(f"Harvest interrupted by error: {e}")
        state.status = "interrupted"
        session.commit()

        elapsed = datetime.utcnow() - state.start_time
        print(f"Elapsed time so far: {elapsed}")
