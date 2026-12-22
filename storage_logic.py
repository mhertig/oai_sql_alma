from models import Record, Field, Subfield
from sqlalchemy.orm import Session

def store_records_bulk(session: Session, parsed_records: list[dict]):
    if not parsed_records:
        return

    unique_by_id = {int(p["identifier"]): p for p in parsed_records}
    identifiers = list(unique_by_id.keys())

    existing = (
        session.query(Record)
        .filter(Record.id.in_(identifiers))
        .all()
    )
    existing_by_id = {int(r.id): r for r in existing}

    new_fields = []
    new_subfields = []

    for identifier, parsed in unique_by_id.items():
        rec = existing_by_id.get(identifier)

        if parsed["status"].lower() == "deleted":
            if rec and rec.status != "deleted":
                rec.status = "deleted"
                session.query(Field).filter_by(record_id=rec.id).delete()
                session.query(Subfield).filter_by(record_id=rec.id).delete()
            continue

        if not rec:
            rec = Record(
                id=identifier,
                status="active",
                nz_id=parsed["nz_id"],
                ldr=parsed["leader"],
                creation_date=parsed["creation_date"],
                last_modified=parsed["last_modified"],
            )
            session.add(rec)
            session.flush()  # to get rec.id
            existing_by_id[identifier] = rec
        else:
            if (
                parsed["last_modified"]
                and rec.last_modified
                and parsed["last_modified"] <= rec.last_modified
            ):
                continue
            rec.status = "active"
            rec.nz_id = parsed["nz_id"]
            rec.leader = parsed["leader"]
            rec.creation_date = parsed["creation_date"]
            rec.last_modified = parsed["last_modified"]

            session.query(Field).filter_by(record_id=rec.id).delete()
            session.query(Subfield).filter_by(record_id=rec.id).delete()

        # Collect fields/subfields for bulk insert
        for f in parsed["fields"]:
            field = Field(
                record_id=rec.id,
                num=f["num"],
                tag=f["tag"],
                i1=f["ind1"],
                i2=f["ind2"],
                data=f["data"],
            )
            new_fields.append(field)

            for sf in f["subfields"]:
                subf = Subfield(
                    record_id=rec.id,
                    field_num=f["num"],  # safe since num is unique per record
                    num=sf["num"],
                    code=sf["code"],
                    data=sf["data"],
                )
                new_subfields.append(subf)

    # 🔥 Bulk insert in one go
    if new_fields:
        session.bulk_save_objects(new_fields)
    if new_subfields:
        session.bulk_save_objects(new_subfields)

    session.commit()
