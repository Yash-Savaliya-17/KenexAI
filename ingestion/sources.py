import os
from pathlib import Path
from typing import Optional

import pandas as pd
from pypdf import PdfReader


def read_pdf(path: Path) -> str:
    """Extract text from a single PDF file."""
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def read_word(path: Path) -> str:
    """Extract text from a single Word (.docx) file."""
    from docx import Document
    doc = Document(str(path))
    return "\n".join(para.text for para in doc.paragraphs)


def read_csv_resumes(path: Path) -> pd.DataFrame:
    """Read a CSV file with ID and Resume columns."""
    df = pd.read_csv(str(path))
    if "Resume" not in df.columns:
        raise ValueError(f"CSV file must contain a 'Resume' column. Found: {list(df.columns)}")
    if "ID" not in df.columns:
        df["ID"] = range(len(df))
    return df


def scan_directory(dir_path: Path, extensions: Optional[list] = None) -> list:
    """Find all resume files in a directory."""
    if extensions is None:
        extensions = [".pdf", ".docx", ".doc"]
    files = []
    for ext in extensions:
        files.extend(dir_path.glob(f"*{ext}"))
    return sorted(files)


def load_all_resumes(dir_path: Path) -> pd.DataFrame:
    """Load all resumes from a directory into a DataFrame.

    Returns DataFrame with columns: [ID, Resume, source_file, file_type]
    """
    dir_path = Path(dir_path)
    records = []

    # Load CSV files
    for csv_file in dir_path.glob("*.csv"):
        try:
            df = read_csv_resumes(csv_file)
            for _, row in df.iterrows():
                records.append({
                    "ID": str(row.get("ID", len(records))),
                    "Resume": row["Resume"],
                    "source_file": csv_file.name,
                    "file_type": "csv",
                })
        except Exception:
            continue

    # Load PDF files
    for pdf_file in dir_path.glob("*.pdf"):
        try:
            text = read_pdf(pdf_file)
            if text.strip():
                records.append({
                    "ID": str(len(records)),
                    "Resume": text,
                    "source_file": pdf_file.name,
                    "file_type": "pdf",
                })
        except Exception:
            continue

    # Load Word files
    for docx_file in dir_path.glob("*.docx"):
        try:
            text = read_word(docx_file)
            if text.strip():
                records.append({
                    "ID": str(len(records)),
                    "Resume": text,
                    "source_file": docx_file.name,
                    "file_type": "docx",
                })
        except Exception:
            continue

    if not records:
        return pd.DataFrame(columns=["ID", "Resume", "source_file", "file_type"])

    return pd.DataFrame(records)


def load_uploaded_files(files: list) -> pd.DataFrame:
    """Load resumes from Streamlit uploaded files.

    Accepts a list of UploadedFile objects (PDF, CSV, or DOCX).
    Returns DataFrame with columns: [ID, Resume, source_file, file_type]
    """
    import io
    records = []

    for f in files:
        name = f.name.lower()
        try:
            if name.endswith(".pdf"):
                reader = PdfReader(io.BytesIO(f.read()))
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                f.seek(0)
                if text.strip():
                    records.append({
                        "ID": str(len(records)),
                        "Resume": text,
                        "source_file": f.name,
                        "file_type": "pdf",
                    })
            elif name.endswith(".csv"):
                df = pd.read_csv(f)
                f.seek(0)
                if "Resume" in df.columns:
                    for _, row in df.iterrows():
                        records.append({
                            "ID": str(row.get("ID", len(records))),
                            "Resume": row["Resume"],
                            "source_file": f.name,
                            "file_type": "csv",
                        })
            elif name.endswith(".docx"):
                from docx import Document
                doc = Document(io.BytesIO(f.read()))
                f.seek(0)
                text = "\n".join(para.text for para in doc.paragraphs)
                if text.strip():
                    records.append({
                        "ID": str(len(records)),
                        "Resume": text,
                        "source_file": f.name,
                        "file_type": "docx",
                    })
        except Exception:
            continue

    if not records:
        return pd.DataFrame(columns=["ID", "Resume", "source_file", "file_type"])

    return pd.DataFrame(records)
