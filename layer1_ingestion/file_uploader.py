"""Multi-format resume file upload handlers (PDF, DOCX, CSV)."""

import io
import re
import pandas as pd
from pypdf import PdfReader
from docx import Document


class FileUploader:
    """Extracts resume text from PDF, DOCX, and CSV files."""

    @staticmethod
    def extract_from_pdf(file_bytes: bytes) -> str:
        reader = PdfReader(io.BytesIO(file_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    @staticmethod
    def extract_from_docx(file_bytes: bytes) -> str:
        doc = Document(io.BytesIO(file_bytes))
        return "\n".join(para.text for para in doc.paragraphs)

    @staticmethod
    def extract_from_csv(file_bytes: bytes) -> pd.DataFrame:
        df = pd.read_csv(io.BytesIO(file_bytes))
        if "Resume" not in df.columns or "ID" not in df.columns:
            raise ValueError("CSV must contain 'Resume' and 'ID' columns.")
        return df

    def process_files(self, files: list) -> list[dict]:
        """Process uploaded files into a list of resume records.

        Args:
            files: List of file-like objects with .name and .read() attributes.

        Returns:
            List of dicts with keys: original_id, raw_text, source, filename
        """
        records = []
        for idx, f in enumerate(files):
            name = f.name.lower()
            raw_bytes = f.read() if hasattr(f, "read") else f

            if name.endswith(".pdf"):
                text = self.extract_from_pdf(raw_bytes)
                records.append({
                    "original_id": str(idx),
                    "raw_text": text,
                    "source": "pdf_upload",
                    "filename": f.name,
                })
            elif name.endswith(".docx"):
                text = self.extract_from_docx(raw_bytes)
                records.append({
                    "original_id": str(idx),
                    "raw_text": text,
                    "source": "docx_upload",
                    "filename": f.name,
                })
            elif name.endswith(".csv"):
                df = self.extract_from_csv(raw_bytes)
                for _, row in df.iterrows():
                    records.append({
                        "original_id": str(row["ID"]),
                        "raw_text": str(row["Resume"]),
                        "source": "csv_upload",
                        "filename": f.name,
                    })
            else:
                raise ValueError(f"Unsupported file type: {f.name}")

        return records
