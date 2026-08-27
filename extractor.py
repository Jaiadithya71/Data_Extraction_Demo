import base64
import io
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pandas as pd
import pdfplumber
import pymupdf as fitz  # PyMuPDF
from PIL import Image

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False


def parse_page_range(range_str: str, max_pages: int) -> List[int]:
    """Parses a page range string like '1, 3-5, 8' into a sorted list of 1-indexed page numbers."""
    if not range_str or not range_str.strip():
        return []

    pages = set()
    parts = [p.strip() for p in range_str.split(",") if p.strip()]

    for part in parts:
        if "-" in part:
            subparts = part.split("-")
            if len(subparts) == 2:
                try:
                    start = int(subparts[0].strip())
                    end = int(subparts[1].strip())
                    if start <= end:
                        for p in range(start, end + 1):
                            if 1 <= p <= max_pages:
                                pages.add(p)
                except ValueError:
                    continue
        else:
            try:
                p = int(part)
                if 1 <= p <= max_pages:
                    pages.add(p)
            except ValueError:
                continue

    return sorted(list(pages))


def get_pdf_page_count(pdf_bytes: bytes) -> int:
    """Returns total number of pages in the PDF."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return len(doc)


def render_page_image(pdf_bytes: bytes, page_num_1indexed: int, dpi: int = 100) -> Image.Image:
    """Renders a single PDF page into a PIL Image optimized for viewing."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page_idx = page_num_1indexed - 1
        if 0 <= page_idx < len(doc):
            page = doc[page_idx]
            pix = page.get_pixmap(dpi=dpi)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            max_dim = 1200
            if img.width > max_dim or img.height > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            return img.convert("RGB")
        else:
            raise ValueError(f"Page index {page_num_1indexed} out of bounds (Total: {len(doc)})")


def clean_json_response(raw_text: str) -> Any:
    """Safely extracts JSON object or list from LLM response text."""
    text = raw_text.strip()
    code_block_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if code_block_match:
        text = code_block_match.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start_bracket = text.find("[")
        start_brace = text.find("{")

        if start_bracket != -1 and (start_brace == -1 or start_bracket < start_brace):
            end_bracket = text.rfind("]")
            if end_bracket != -1:
                try:
                    return json.loads(text[start_bracket : end_bracket + 1])
                except json.JSONDecodeError:
                    pass
        elif start_brace != -1:
            end_brace = text.rfind("}")
            if end_brace != -1:
                try:
                    return json.loads(text[start_brace : end_brace + 1])
                except json.JSONDecodeError:
                    pass

    return {"raw_output": raw_text}


def extract_with_groq_ai(
    pdf_bytes: bytes,
    selected_pages: List[int],
    preset: str = "table",
    custom_prompt: str = "",
    api_key: Optional[str] = None,
    model: str = "openai/gpt-oss-120b",
) -> Dict[str, Any]:
    """
    Extracts structured data from selected slides using Groq Cloud high-speed LLM models.
    """
    if not GROQ_AVAILABLE:
        raise ImportError("The 'groq' package is not installed. Please install it via requirements.txt.")

    if not api_key:
        raise ValueError("Groq API Key is missing. Please provide a free Groq API key.")

    # Configure robust httpx client to handle Windows SSL environments seamlessly
    http_client = httpx.Client(verify=False, timeout=60.0)
    client = Groq(api_key=api_key, http_client=http_client)

    all_extracted_records = []

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_num in selected_pages:
            if page_num - 1 >= len(doc):
                continue
            slide_text = doc[page_num - 1].get_text()

            if preset == "table":
                system_msg = (
                    "You are an expert financial and presentation data extractor. "
                    "Extract all tables, metrics, and data points from the provided slide text into a flat JSON array of objects. "
                    "RULES:\n"
                    "1. Each object represents ONE table row or metric.\n"
                    "2. Include 'Slide': 'Slide X' for every row.\n"
                    "3. Keys MUST be concise column headers (e.g. 'Slide', 'Metric / Item', and period columns like 'Jun25', 'Sept25', 'Dec25', 'Mar26', 'Jun26' or 'Value').\n"
                    "4. Output strictly a JSON array of objects with no conversational text or markdown code formatting."
                )
            else:
                system_msg = (
                    f"You are an expert AI data extractor. User instruction: '{custom_prompt}'. "
                    "Extract the requested data from the provided slide text into a flat JSON array of objects. "
                    "Include 'Slide': 'Slide X' in each object. Output strictly valid JSON."
                )

            user_msg = f"--- Slide {page_num} Content ---\n{slide_text}"

            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": user_msg},
                    ],
                    temperature=0.1,
                    max_tokens=2048,
                )
                raw_content = response.choices[0].message.content or ""
                parsed = clean_json_response(raw_content)

                if isinstance(parsed, list):
                    all_extracted_records.extend(parsed)
                elif isinstance(parsed, dict) and "raw_output" not in parsed:
                    all_extracted_records.append(parsed)
            except Exception as e:
                # If specific model is unavailable, attempt fallback to qwen or compound
                fallback_models = ["qwen/qwen3.6-27b", "groq/compound"]
                success = False
                for fb_m in fallback_models:
                    if fb_m == model:
                        continue
                    try:
                        fb_resp = client.chat.completions.create(
                            model=fb_m,
                            messages=[
                                {"role": "system", "content": system_msg},
                                {"role": "user", "content": user_msg},
                            ],
                            temperature=0.1,
                        )
                        raw_content = fb_resp.choices[0].message.content or ""
                        parsed = clean_json_response(raw_content)
                        if isinstance(parsed, list):
                            all_extracted_records.extend(parsed)
                        elif isinstance(parsed, dict) and "raw_output" not in parsed:
                            all_extracted_records.append(parsed)
                        success = True
                        break
                    except Exception:
                        continue
                if not success:
                    raise e

    return {
        "success": True,
        "engine": f"Groq AI ({model})",
        "data": all_extracted_records,
        "raw_text": json.dumps(all_extracted_records, indent=2, ensure_ascii=False),
    }


def sanitize_header_name(header: Any, col_idx: int) -> str:
    """Cleans a column header name and removes newlines, excessive whitespace, and noise."""
    if not header:
        return f"Metric / Item" if col_idx == 0 else f"Column_{col_idx+1}"
    h = str(header).strip().replace("\n", " ")
    h = re.sub(r"\s+", " ", h)
    if len(h) > 50:
        return ""
    if h.lower() in ["unclassified", "www.", "column_1"]:
        return "Metric / Item"
    return h


def extract_with_local_parser(
    pdf_bytes: bytes,
    selected_pages: List[int],
    preset: str = "table",
    custom_prompt: str = ""
) -> Dict[str, Any]:
    """
    Extracts text and tables natively with zero API keys required.
    """
    extracted_records: List[Dict[str, Any]] = []

    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page_num in selected_pages:
            if page_num - 1 >= len(pdf.pages):
                continue

            page = pdf.pages[page_num - 1]
            slide_label = f"Slide {page_num}"
            tables = page.extract_tables()
            slide_has_valid_table = False

            if tables:
                for table in tables:
                    if not table or len(table) < 2:
                        continue

                    header_row_idx = 0
                    raw_headers = table[0]
                    if any(len(str(c or "")) > 50 for c in raw_headers):
                        if len(table) > 2 and not any(len(str(c or "")) > 50 for c in table[1]):
                            header_row_idx = 1
                            raw_headers = table[1]
                        else:
                            continue

                    headers = [sanitize_header_name(col, i) for i, col in enumerate(raw_headers)]
                    valid_header_count = sum(1 for h in headers if h and len(h) > 0)
                    if valid_header_count < 2:
                        continue

                    for row in table[header_row_idx + 1:]:
                        non_empty = [c for c in row if c and str(c).strip()]
                        if len(non_empty) < 2:
                            continue
                        if len(str(row[0] or "")) > 60:
                            continue

                        row_dict = {"Slide": slide_label}
                        for h, cell in zip(headers, row):
                            if h:
                                row_dict[h] = str(cell).strip().replace("\n", " ") if cell is not None else ""

                        if len(row_dict) > 1:
                            extracted_records.append(row_dict)
                            slide_has_valid_table = True

            if not slide_has_valid_table:
                raw_text = page.extract_text() or ""
                lines = [line.strip() for line in raw_text.split("\n") if line.strip()]

                clean_lines = []
                for line in lines:
                    low = line.lower()
                    if "unclassified" in low or "restricted" in low or "www." in low or "page " in low:
                        continue
                    clean_lines.append(line)

                current_section = "Overview"
                if clean_lines and len(clean_lines[0]) < 60:
                    current_section = clean_lines[0]

                for line in clean_lines:
                    if ":" in line:
                        k, v = line.split(":", 1)
                        if len(k.strip()) < 50 and v.strip():
                            extracted_records.append({
                                "Slide": slide_label,
                                "Section / Topic": current_section,
                                "Metric / Item": k.strip(),
                                "Value / Detail": v.strip(),
                            })
                    elif re.match(r"^\d+[\.\)]\s+", line):
                        extracted_records.append({
                            "Slide": slide_label,
                            "Section / Topic": "Agenda / Key Points",
                            "Metric / Item": line,
                            "Value / Detail": "Section Listed",
                        })
                    elif any(kw in line for kw in ["%", "₹", "$", "Cr", "Crore", "vs", "FY", "CAGR"]) and len(line) < 100:
                        extracted_records.append({
                            "Slide": slide_label,
                            "Section / Topic": current_section,
                            "Metric / Item": "Performance Metric",
                            "Value / Detail": line,
                        })
                    elif len(line) < 100 and line != current_section:
                        extracted_records.append({
                            "Slide": slide_label,
                            "Section / Topic": current_section,
                            "Metric / Item": "Key Takeaway",
                            "Value / Detail": line,
                        })

    return {
        "success": True,
        "engine": "Zero-Key Adaptive Local Parser",
        "data": extracted_records,
        "raw_text": json.dumps(extracted_records, indent=2, ensure_ascii=False),
    }


def normalize_to_dataframe(data: Any) -> pd.DataFrame:
    """Converts extracted JSON into a clean, standardized pandas DataFrame."""
    if isinstance(data, list):
        if len(data) > 0 and isinstance(data[0], dict):
            df = pd.DataFrame(data)
        elif len(data) > 0:
            df = pd.DataFrame({"Extracted Item": data})
        else:
            return pd.DataFrame()
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict):
                df = pd.DataFrame(v)
                break
        else:
            df = pd.DataFrame([data])
    else:
        df = pd.DataFrame({"Result": [str(data)]})

    if df.empty:
        return df

    valid_cols = []
    for col in df.columns:
        col_str = str(col).strip().replace("\n", " ")
        if len(col_str) > 60 or col_str.lower() in ["unclassified", "www.bankofmaharashtra.bank.in /mahabank"]:
            continue
        valid_cols.append(col)

    df = df[valid_cols]
    df.columns = [str(c).strip().replace("\n", " ") for c in df.columns]

    cols_to_keep = []
    for col in df.columns:
        non_empty_count = df[col].astype(str).str.strip().replace(["", "nan", "None", "-"], pd.NA).notna().sum()
        if non_empty_count > 0:
            cols_to_keep.append(col)

    if cols_to_keep:
        df = df[cols_to_keep]

    df = df.fillna("")

    priority_cols = ["Slide", "Slide_Number", "Category", "Section / Topic", "Metric / Item", "Metric_or_Topic", "Metric", "Description"]
    ordered_front = [c for c in priority_cols if c in df.columns]
    other_cols = [c for c in df.columns if c not in ordered_front]
    df = df[ordered_front + other_cols]

    return df


def create_excel_bytes(df: pd.DataFrame) -> bytes:
    """Generates an in-memory Excel (.xlsx) file with auto-adjusted columns."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Extracted Data")
        worksheet = writer.sheets["Extracted Data"]
        for col in worksheet.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                val = str(cell.value or "")
                if len(val) > max_len:
                    max_len = min(len(val), 50)
            worksheet.column_dimensions[col_letter].width = max(max_len + 3, 14)
    return output.getvalue()


def create_csv_bytes(df: pd.DataFrame) -> bytes:
    """Generates an in-memory CSV file."""
    return df.to_csv(index=False).encode("utf-8-sig")


def create_json_bytes(data: Any) -> bytes:
    """Generates formatted JSON bytes."""
    return json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
