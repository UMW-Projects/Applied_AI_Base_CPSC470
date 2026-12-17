import os
import csv
import json
import re
from pathlib import Path
from PyPDF2 import PdfReader


# -------- CONFIG --------
ROOT_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = ROOT_DIR / "data" / "pdf"
OUTPUT_FILE = ROOT_DIR / "data" / "critical_infra_corpus.jsonl"
METADATA_FILE = BASE_DIR / "document_metadata.csv"

SECTOR = "Telecommunications"

SOURCE_FAMILIES = {
    "Regulatory",
    "Administrative",
    "Industry",
    "Academia"
}

REQUIRED_METADATA_FIELDS = (
    "source_file",
    "document_title",
    "source_family",
    "organization",
    "document_type"
)

CHUNK_SIZE = 800  # characters per chunk
# ------------------------


def load_document_metadata():
    if not METADATA_FILE.is_file():
        raise ValueError(f"Metadata manifest not found: {METADATA_FILE}")

    metadata = {}

    with METADATA_FILE.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        reader = csv.DictReader(f)

        expected_fields = set(REQUIRED_METADATA_FIELDS) | {
            "regulation_family"
        }

        if (
            set(reader.fieldnames or []) != expected_fields
            or len(reader.fieldnames or []) != len(expected_fields)
        ):
            raise ValueError("Invalid metadata manifest column headings.")

        for line_number, row in enumerate(reader, start=2):
            if None in row or any(v is None for v in row.values()):
                raise ValueError(
                    f"Invalid CSV structure on line {line_number}."
                )

            row = {key: value.strip() for key, value in row.items()}

            for field in REQUIRED_METADATA_FIELDS:
                if not row[field]:
                    raise ValueError(
                        f"Missing {field} on line {line_number}."
                    )

            filename = row["source_file"]

            if filename in metadata:
                raise ValueError(
                    f"Duplicate metadata entry: {filename}"
                )

            if row["source_family"] not in SOURCE_FAMILIES:
                raise ValueError(
                    f"Invalid source family for {filename}: "
                    f"{row['source_family']}"
                )

            metadata[filename] = row

    pdf_names = {p.name for p in BASE_DIR.glob("*.pdf")}

    missing = pdf_names - metadata.keys()
    extra = metadata.keys() - pdf_names

    errors = []

    if missing:
        errors.append(
            "PDFs missing metadata: " + ", ".join(sorted(missing))
        )

    if extra:
        errors.append(
            "Metadata entries without PDFs: " + ", ".join(sorted(extra))
        )

    if errors:
        raise ValueError("\n".join(errors))

    if not pdf_names:
        raise ValueError("No PDF source documents found.")

    return metadata


def clean_text(text):
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def chunk_text(text, chunk_size=800):
    # naive sentence split on period, question mark, exclamation
    import re
    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""

    for sent in sentences:
        if len(current) + len(sent) <= chunk_size:
            current += " " + sent
        else:
            if current.strip():
                chunks.append(current.strip())
            current = sent

    if current.strip():
        chunks.append(current.strip())

    return chunks



def extract_keywords(text):
    words = re.findall(r'\b[a-zA-Z]{6,}\b', text.lower())
    freq = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1

    sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [w for w, _ in sorted_words[:5]]


def process_pdf(pdf_path, chunk_id_start, metadata):
    reader = PdfReader(pdf_path)
    pdf_name = os.path.basename(pdf_path)
    document_title = metadata["document_title"]

    entries = []
    chunk_counter = chunk_id_start

    for page_num, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = clean_text(raw_text)

        if not cleaned:
            continue

        chunks = chunk_text(cleaned, CHUNK_SIZE)

        for idx, chunk in enumerate(chunks):
            entry = {
                "chunk_id": f"telecom-{chunk_counter:06d}",
                "source_file": pdf_name,
                "document_title": document_title,
                "source_family": metadata["source_family"],
                "organization": metadata["organization"],
                "sector": SECTOR,
                "document_type": metadata["document_type"],
                "regulation_family": metadata["regulation_family"],
                "topic": document_title,
                "page_number": page_num,
                "chunk_index": idx,
                "text": chunk,
                "keywords": extract_keywords(chunk)
            }
            entries.append(entry)
            chunk_counter += 1

    return entries, chunk_counter


def main():
    try:
        metadata = load_document_metadata()
    except ValueError as exc:
        raise SystemExit(f"Metadata validation failed: {exc}")

    pdf_files = sorted(BASE_DIR.glob("*.pdf"))
    all_entries = []
    chunk_id_counter = 1

    for pdf in pdf_files:
        print(f"Processing: {pdf.name}")
        entries, chunk_id_counter = process_pdf(
            pdf, chunk_id_counter, metadata[pdf.name]
        )
        all_entries.extend(entries)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for entry in all_entries:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"\nDone! JSONL corpus saved to:\n{OUTPUT_FILE}")


if __name__ == "__main__":
    main()

