import re
import xml.etree.ElementTree as ET
from datetime import datetime

OAI_NS = "{http://www.openarchives.org/OAI/2.0/}"
MARC_NS = "{http://www.loc.gov/MARC21/slim}"

def local_name(tag: str) -> str:
    # tag is usually like "{namespace}local" in ElementTree
    if not isinstance(tag, str):
        return ""
    if tag and tag[0] == "{":
        return tag.split("}", 1)[1]
    return tag

def parse_record_oai(record_el):
    """
    Parse a single <record> element (OAI-PMH + MARCXML).
    Returns a dict with record metadata and field structures.
    """
    header = record_el.find(f"{OAI_NS}header")
    record_id = header.find(f"{OAI_NS}identifier").text
    m = re.search(r"\d{18}", record_id)
    identifier = m.group(0) if m else None

    # Default status
    status = header.attrib.get("status", "active")

    metadata_el = record_el.find(f"{OAI_NS}metadata")
    if metadata_el is None or status == "deleted":
        return {
            "identifier": identifier,
            "status": status,
            "leader": None,
            "creation_yymmdd": None,
            "creation_date": None,
            "last_modified": None,
            "fields": []
        }

    # Dig into MARCXML
    marc_record = metadata_el.find(f"{MARC_NS}record")

    # Leader
    leader = marc_record.find(f"{MARC_NS}leader")
    leader_text = leader.text if leader is not None else None

    # Controlfields dictionary (still useful for 005/008 etc.)
    controlfields = {
        cf.attrib["tag"]: cf.text for cf in marc_record.findall(f"{MARC_NS}controlfield")
    }

    # 008 = creation date (positions 0-5, yymmdd → we normalize)
    creation_raw = None
    creation_date = None
    if "008" in controlfields and controlfields["008"]:
        creation_raw = controlfields["008"][0:6]  # YYMMDD
        try:
            creation_date = datetime.strptime(creation_raw, "%y%m%d").date()
        except Exception:
            creation_date = None

    # 005 = last modified (yyyymmddhhmmss.s)
    last_modified = None
    if "005" in controlfields and controlfields["005"]:
        raw = controlfields["005"][:14]  # yyyymmddhhmmss
        try:
            last_modified = datetime.strptime(raw, "%Y%m%d%H%M%S")
        except Exception:
            last_modified = None

    # 035 $a (EXLNZ-41SLSP_NETWORK) → nz_id
    nz_id = None
    for df in marc_record.findall(f"{MARC_NS}datafield[@tag='035']"):
        for sfa in df.findall(f"{MARC_NS}subfield[@code='a']"):
            t = (sfa.text or "")
            m = re.search(r"\(EXLNZ-41SLSP_NETWORK\)(\d+)", t)
            if m:
                nz_id = int(m.group(1))
                break
        if nz_id:
            break

    # Fields (controlfields + datafields in document order)
    fields = []
    field_num = 1

    for el in marc_record.findall("./*"):  # all direct children of <record>
        tagname = local_name(el.tag)

        if tagname == "controlfield":
            tag = el.attrib.get("tag")
            data = el.text
            fields.append({
                "tag": tag,
                "num": field_num,
                "ind1": None,
                "ind2": None,
                "data": data,
                "subfields": []
            })
            field_num += 1

        elif tagname == "datafield":
            tag = el.attrib.get("tag")
            ind1 = (el.attrib.get("ind1") or None) or None
            ind2 = (el.attrib.get("ind2") or None) or None
            f_data = el.text

            subfields = []
            for sf_num, sf in enumerate(el.findall(f"{MARC_NS}subfield"), start=1):
                code = sf.attrib.get("code")
                data = sf.text
                subfields.append({
                    "field_num": field_num,
                    "num": sf_num,
                    "code": code,
                    "data": data
                })

            fields.append({
                "tag": tag,
                "num": field_num,
                "ind1": ind1,
                "ind2": ind2,
                "data": f_data,
                "subfields": subfields
            })
            field_num += 1

    return {
        "identifier": identifier,
        "status": status,
        "nz_id": nz_id,
        "leader": leader_text,
        "creation_yymmdd": creation_raw,
        "creation_date": creation_date,
        "last_modified": last_modified,
        "fields": fields,
    }

def parse_record_tar(record_el):
    """
    Parse a single <record> element (OAI-PMH + MARCXML).
    Returns a dict with record metadata and field structures.
    """

    # Dig into MARCXML
    marc_record = record_el

    # identifier
    identifier = marc_record.find("controlfield[@tag='001']").text

    # Leader
    leader = marc_record.find("leader")
    leader_text = leader.text if leader is not None else None

    # Controlfields dictionary (still useful for 005/008 etc.)
    controlfields = {
        cf.attrib["tag"]: cf.text for cf in marc_record.findall("controlfield")
    }

    # 008 = creation date (positions 0-5, yymmdd → we normalize)
    creation_raw = None
    creation_date = None
    if "008" in controlfields and controlfields["008"]:
        creation_raw = controlfields["008"][0:6]  # YYMMDD
        try:
            creation_date = datetime.strptime(creation_raw, "%y%m%d").date()
        except Exception:
            creation_date = None

    # 005 = last modified (yyyymmddhhmmss.s)
    last_modified = None
    if "005" in controlfields and controlfields["005"]:
        raw = controlfields["005"][:14]  # yyyymmddhhmmss
        try:
            last_modified = datetime.strptime(raw, "%Y%m%d%H%M%S")
        except Exception:
            last_modified = None

    # 035 $a (EXLNZ-41SLSP_NETWORK) → nz_id
    nz_id = None
    for df in marc_record.findall("datafield[@tag='035']"):
        for sfa in df.findall("subfield[@code='a']"):
            t = (sfa.text or "")
            m = re.search(r"\(EXLNZ-41SLSP_NETWORK\)(\d+)", t)
            if m:
                nz_id = int(m.group(1))
                break
        if nz_id:
            break

    # Fields (controlfields + datafields in document order)
    fields = []
    field_num = 1

    for el in marc_record.findall("./*"):  # all direct children of <record>
        tagname = local_name(el.tag)

        if tagname == "controlfield":
            tag = el.attrib.get("tag")
            data = el.text
            fields.append({
                "tag": tag,
                "num": field_num,
                "ind1": None,
                "ind2": None,
                "data": data,
                "subfields": []
            })
            field_num += 1

        elif tagname == "datafield":
            tag = el.attrib.get("tag")
            ind1 = (el.attrib.get("ind1") or None) or None
            ind2 = (el.attrib.get("ind2") or None) or None
            f_data = el.text

            subfields = []
            for sf_num, sf in enumerate(el.findall("subfield"), start=1):
                code = sf.attrib.get("code")
                data = sf.text
                subfields.append({
                    "field_num": field_num,
                    "num": sf_num,
                    "code": code,
                    "data": data
                })

            fields.append({
                "tag": tag,
                "num": field_num,
                "ind1": ind1,
                "ind2": ind2,
                "data": f_data,
                "subfields": subfields
            })
            field_num += 1

    return {
        "identifier": identifier,
        "status": "Active",
        "nz_id": nz_id,
        "leader": leader_text,
        "creation_yymmdd": creation_raw,
        "creation_date": creation_date,
        "last_modified": last_modified,
        "fields": fields,
    }