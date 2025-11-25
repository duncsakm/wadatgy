from datetime import datetime
import os

FIELD_NAMES = [
    "CKTKOD", "CKTNEV", "CKTKSZ", "CKTKEM", "CKTAFA",
    "CKTBAR", "CKTFAR", "CKTAKC", "CKTXAR", "CKTCIK", "CKTKAR",
]

FIELD_SPECS = {
    "CKTKOD": ("C", 14, 0),
    "CKTNEV": ("C", 46, 0),
    "CKTKSZ": ("C", 3, 0),
    "CKTKEM": ("N", 12, 3),
    "CKTAFA": ("N", 2, 0),
    "CKTBAR": ("N", 12, 2),
    "CKTFAR": ("N", 12, 2),
    "CKTAKC": ("N", 12, 2),
    "CKTXAR": ("N", 12, 2),
    "CKTCIK": ("C", 13, 0),
    "CKTKAR": ("N", 6, 0),
}

FIELD_LENGTHS = [FIELD_SPECS[n][1] for n in FIELD_NAMES]
RECORD_WIDTH = sum(FIELD_LENGTHS)

PRODUCTS_BY_KOD = {}
PRODUCTS_BY_CIK = {}
WPLRAD_LAST_LOAD = None


def parse_wplrad_line(line: str):
    line = line.rstrip("\r\n")
    if len(line) < RECORD_WIDTH:
        return None

    pos = 0
    rec = {}
    for name, length in zip(FIELD_NAMES, FIELD_LENGTHS):
        raw = line[pos:pos + length]
        pos += length
        ftype, flen, fdec = FIELD_SPECS[name]
        raw = raw.strip()

        if ftype == "C":
            rec[name] = raw
        else:
            if raw == "":
                rec[name] = None
            else:
                try:
                    rec[name] = float(raw) if fdec else int(round(float(raw)))
                except (ValueError, TypeError):
                    rec[name] = None
    return rec


def load_wplrad(path: str):
    global PRODUCTS_BY_KOD, PRODUCTS_BY_CIK, WPLRAD_LAST_LOAD

    PRODUCTS_BY_KOD = {}
    PRODUCTS_BY_CIK = {}

    if not os.path.exists(path):
        print(f"WPLRAD.TXT nem található: {path}")
        return

    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("[") and stripped.endswith("]"):
                continue

            rec = parse_wplrad_line(line)
            if not rec:
                continue

            PRODUCTS_BY_KOD[rec["CKTKOD"]] = rec
            PRODUCTS_BY_CIK[rec["CKTCIK"]] = rec

    WPLRAD_LAST_LOAD = datetime.now()
    print(f"WPLRAD beolvasva: {len(PRODUCTS_BY_KOD)} rekord ({path})")
