# Implementation Plan - PDF Slide Data Extraction Prototype (100% Free Demo)

Build a clean, interactive prototype for extracting structured data from selective PDF slides. The application runs on **Streamlit**, uses **Groq (Llama 3.2 Vision / Llama 3.3)** as the default free AI engine, includes an in-app notice highlighting higher-performance production alternatives, and provides 1-click downloads (Excel, CSV, JSON).

## Core Architecture

```
AI_engineer_freelance_1/
├── app.py                 # Streamlit UI with visual slide picker, preview, & downloads
├── extractor.py           # Core extraction logic (Groq Vision + Local fallback)
├── requirements.txt       # Minimal, conflict-free Python dependencies
├── .env.example           # Template for GROQ_API_KEY
├── sample.pdf             # Existing sample document in workspace for testing
└── IMPLEMENTATION_PLAN.md # Saved copy of the architectural & implementation plan
```

---

## Component Details

### 1. Extraction Engine (`extractor.py`)
- **PDF Preprocessing**: Uses `PyMuPDF` (`fitz`) to render slide thumbnails (PNG) and slice selected pages in memory without disk clutter.
- **Groq Vision Extractor**: Encodes selected slide page images into Base64 and sends them to Groq's Vision model (`llama-3.2-11b-vision-preview` / `llama-3.2-90b-vision-preview`) with strict prompt templates for:
  - **Tabular Extraction**: Converts slide tables into structured JSON records.
  - **KPI & Executive Summary**: Extracts metrics, dates, and takeaways into key-value pairs.
  - **Custom Query**: Answers user-specified data extraction queries.
- **Local Fallback**: Uses `pdfplumber` and `PyMuPDF` for instant rule-based table and text extraction when offline or when no API key is set.

### 2. Streamlit Web UI (`app.py`)
- **Upload & Discovery**: Drag-and-drop PDF uploader, page count display, and file metadata.
- **Visual Slide Selector**:
  - Grid of rendered slide thumbnail images.
  - Dual selection modes: Interactive checkbox selection + direct page range input (e.g., `1, 3-5, 8`).
- **Engine & Preset Selection**:
  - Default: **Groq Vision (Free)**.
  - Performance banner highlighting production alternatives (Gemini Flash, Claude 3.5, GPT-4o).
  - Optional sidebar field for custom Groq API Key (or loaded automatically via `.env` / Streamlit secrets).
- **Interactive Live Preview**:
  - `st.data_editor` for tabular data (allows the client to double-click and edit cells directly before export).
  - Markdown view for executive summaries / key insights.
  - Raw JSON viewer for technical inspection.
- **Export & Download**:
  - 📥 **Excel (`.xlsx`)**: Formatted spreadsheet generated via `pandas` and `openpyxl`.
  - 📥 **CSV**: Clean delimited data.
  - 📥 **JSON**: Structured API payload.
