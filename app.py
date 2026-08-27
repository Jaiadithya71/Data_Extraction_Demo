import io
import os
import time
from typing import List

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import extractor

# Load environment variables (force reload if .env was updated)
load_dotenv(override=True)

# Streamlit Page Config
st.set_page_config(
    page_title="PDF Slide Data Extractor",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom Styling
st.markdown(
    """
    <style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.05rem;
        color: #64748B;
        margin-bottom: 1.5rem;
    }
    .info-banner {
        background-color: #F8FAFC;
        border-left: 4px solid #3B82F6;
        padding: 12px 16px;
        border-radius: 4px;
        margin-bottom: 20px;
        font-size: 0.92rem;
        color: #334155;
    }
    .card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 16px;
    }
    .stDownloadButton button {
        width: 100%;
        border-radius: 6px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def init_session_state():
    if "pdf_bytes" not in st.session_state:
        st.session_state.pdf_bytes = None
    if "pdf_name" not in st.session_state:
        st.session_state.pdf_name = None
    if "total_pages" not in st.session_state:
        st.session_state.total_pages = 0
    if "selected_pages" not in st.session_state:
        st.session_state.selected_pages = []
    if "page_range_input" not in st.session_state:
        st.session_state.page_range_input = ""
    if "extracted_result" not in st.session_state:
        st.session_state.extracted_result = None
    if "thumbnails_cache" not in st.session_state:
        st.session_state.thumbnails_cache = {}


init_session_state()

# ----------------- SIDEBAR -----------------
with st.sidebar:
    st.image("https://img.icons8.com/isometric/100/data-sheet.png", width=64)
    st.title("⚙️ Extraction Engine")

    # Engine Selection
    engine_choice = st.radio(
        "Select AI / Extraction Engine",
        options=["Free Groq Vision (Default)", "Zero-Key Local Parser"],
        index=0,
        help="Groq uses free Llama 3.2 Vision AI. The Local parser requires 0 API keys and runs 100% offline.",
    )

    groq_api_key = ""
    groq_model = "openai/gpt-oss-120b"

    if "Groq" in engine_choice:
        # Check environment or secrets
        env_key = os.environ.get("GROQ_API_KEY") or getattr(st, "secrets", {}).get("GROQ_API_KEY", "")
        has_server_key = bool(env_key and env_key.strip() and env_key.strip() != "your_groq_api_key_here")

        if has_server_key:
            groq_api_key = env_key.strip()
            st.success("🔒 **Groq AI Engine Ready**\n*(Server key pre-configured)*")
            with st.expander("⚙️ Advanced Settings"):
                user_key_input = st.text_input(
                    "Custom Groq Key (Optional Override)",
                    value="",
                    type="password",
                    placeholder="Leave blank to use server key",
                    help="Only fill this if you wish to use a different key than the pre-configured server key.",
                )
                if user_key_input and user_key_input.strip():
                    groq_api_key = user_key_input.strip()

                groq_model = st.selectbox(
                    "AI Model",
                    options=["openai/gpt-oss-120b", "qwen/qwen3.6-27b", "groq/compound"],
                    index=0,
                    help="High-speed structured document reasoning models on Groq.",
                )
        else:
            user_key_input = st.text_input(
                "Groq API Key (Free)",
                value="",
                type="password",
                help="Free instant key at https://console.groq.com/keys (no credit card needed).",
                placeholder="gsk_...",
            )
            groq_api_key = user_key_input.strip()
            st.markdown(
                """
                <div style='font-size: 0.8rem; color: #64748B; margin-top: -10px;'>
                    👉 <a href='https://console.groq.com/keys' target='_blank'>Get a free Groq API key</a> (30 req/min free)
                </div>
                """,
                unsafe_allow_html=True,
            )
            groq_model = st.selectbox(
                "AI Model",
                options=["openai/gpt-oss-120b", "qwen/qwen3.6-27b", "groq/compound"],
                index=0,
                help="High-speed structured document reasoning models on Groq.",
            )

    st.markdown("---")
    st.subheader("💡 Demo Shortcuts")
    if os.path.exists("sample.pdf"):
        if st.button("📄 Load Sample PDF Demo", use_container_width=True):
            with open("sample.pdf", "rb") as f:
                st.session_state.pdf_bytes = f.read()
                st.session_state.pdf_name = "sample.pdf"
                st.session_state.total_pages = extractor.get_pdf_page_count(st.session_state.pdf_bytes)
                st.session_state.selected_pages = [1] if st.session_state.total_pages >= 1 else []
                st.session_state.page_range_input = "1"
                st.session_state.extracted_result = None
                st.session_state.thumbnails_cache = {}
            st.rerun()

    if st.session_state.pdf_bytes is not None:
        if st.button("🗑️ Clear Uploaded File", use_container_width=True):
            st.session_state.pdf_bytes = None
            st.session_state.pdf_name = None
            st.session_state.total_pages = 0
            st.session_state.selected_pages = []
            st.session_state.page_range_input = ""
            st.session_state.extracted_result = None
            st.session_state.thumbnails_cache = {}
            st.rerun()


# ----------------- MAIN UI -----------------
st.markdown("<div class='main-header'>📊 PDF Slide Data Extractor</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='sub-header'>Extract structured tables, KPIs, and custom insights from selective presentation slides into Excel / CSV / JSON.</div>",
    unsafe_allow_html=True,
)

# Prominent Notice for Alternative High-Performance Production Engines
st.markdown(
    """
    <div class='info-banner'>
        <strong>⚡ Performance Notice:</strong> This interactive prototype is powered by the <strong>Free Groq Tier (Llama 3.2 Vision)</strong> with an automatic offline fallback. 
        For enterprise production environments requiring pixel-perfect extraction of complex multi-column infographics, charts, or handwritten scans, this pipeline seamlessly connects to 
        <strong>Google Gemini 2.5 Flash</strong>, <strong>Claude 3.5 Sonnet</strong>, or <strong>OpenAI GPT-4o</strong>.
    </div>
    """,
    unsafe_allow_html=True,
)

# ----------------- STEP 1: UPLOAD -----------------
st.markdown("### 📁 Step 1: Upload Presentation / PDF")

uploaded_file = st.file_uploader(
    "Choose a PDF file (e.g., Pitch Deck, Financial Report, Quarterly Review)",
    type=["pdf"],
    help="Upload any PDF presentation or multi-page report.",
)

if uploaded_file is not None:
    # If a new file is uploaded
    if st.session_state.pdf_name != uploaded_file.name:
        st.session_state.pdf_bytes = uploaded_file.getvalue()
        st.session_state.pdf_name = uploaded_file.name
        st.session_state.total_pages = extractor.get_pdf_page_count(st.session_state.pdf_bytes)
        st.session_state.selected_pages = [1] if st.session_state.total_pages >= 1 else []
        st.session_state.page_range_input = "1"
        st.session_state.extracted_result = None
        st.session_state.thumbnails_cache = {}
        st.rerun()

if st.session_state.pdf_bytes is None:
    st.info("👆 Please upload a PDF above or click **'📄 Load Sample PDF Demo'** in the sidebar to test.")
    st.stop()

# ----------------- STEP 2: SELECTIVE SLIDES PICKER -----------------
st.markdown("---")
st.markdown(f"### 🖼️ Step 2: Select Slides to Extract ({st.session_state.total_pages} Total Pages)")

col_range, col_actions = st.columns([3, 2])

with col_range:
    range_val = st.text_input(
        "Enter slide numbers / ranges (e.g. `1, 3-5, 8`):",
        value=st.session_state.page_range_input,
        placeholder="1, 2-4",
    )
    # Sync range input
    parsed_pages = extractor.parse_page_range(range_val, st.session_state.total_pages)
    if parsed_pages != st.session_state.selected_pages and range_val != st.session_state.page_range_input:
        st.session_state.selected_pages = parsed_pages
        st.session_state.page_range_input = range_val

with col_actions:
    st.write("<div style='height: 28px;'></div>", unsafe_allow_html=True)
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        if st.button("Select All", use_container_width=True):
            st.session_state.selected_pages = list(range(1, st.session_state.total_pages + 1))
            st.session_state.page_range_input = f"1-{st.session_state.total_pages}"
            st.rerun()
    with btn_col2:
        if st.button("Clear Selection", use_container_width=True):
            st.session_state.selected_pages = []
            st.session_state.page_range_input = ""
            st.rerun()

st.caption(
    f"📌 **Selected ({len(st.session_state.selected_pages)} pages):** "
    + (", ".join([f"Slide {p}" for p in st.session_state.selected_pages]) if st.session_state.selected_pages else "None selected")
)

# Visual Thumbnails Grid with Checkboxes
with st.expander("🔍 Visual Slide Grid (Click to toggle slides)", expanded=True):
    cols_per_row = 4
    for row_start in range(0, st.session_state.total_pages, cols_per_row):
        cols = st.columns(cols_per_row)
        for idx in range(cols_per_row):
            page_num = row_start + idx + 1
            if page_num <= st.session_state.total_pages:
                with cols[idx]:
                    # Render / get cached thumbnail
                    if page_num not in st.session_state.thumbnails_cache:
                        try:
                            thumb = extractor.render_page_image(st.session_state.pdf_bytes, page_num, dpi=72)
                            st.session_state.thumbnails_cache[page_num] = thumb
                        except Exception as e:
                            st.session_state.thumbnails_cache[page_num] = None

                    thumb_img = st.session_state.thumbnails_cache.get(page_num)
                    if thumb_img:
                        st.image(thumb_img, caption=f"Slide {page_num}", use_container_width=True)

                    is_checked = page_num in st.session_state.selected_pages
                    check_key = f"chk_page_{page_num}"
                    new_checked = st.checkbox(f"Select #{page_num}", value=is_checked, key=check_key)

                    if new_checked and page_num not in st.session_state.selected_pages:
                        st.session_state.selected_pages.append(page_num)
                        st.session_state.selected_pages.sort()
                        st.session_state.page_range_input = ", ".join(str(p) for p in st.session_state.selected_pages)
                        st.rerun()
                    elif not new_checked and page_num in st.session_state.selected_pages:
                        st.session_state.selected_pages.remove(page_num)
                        st.session_state.page_range_input = ", ".join(str(p) for p in st.session_state.selected_pages)
                        st.rerun()

# ----------------- STEP 3: PRESET & EXTRACTION -----------------
st.markdown("---")
st.markdown("### 🎯 Step 3: Configure Extraction Strategy")

opt_col1, opt_col2 = st.columns([1, 1])

with opt_col1:
    preset_mode = st.radio(
        "Extraction Mode:",
        options=[
            ("📊 Structured Data & Tables", "table"),
            ("💬 Custom Prompt Extraction", "custom"),
        ],
        format_func=lambda x: x[0],
        index=0,
    )
    preset_key = preset_mode[1]

with opt_col2:
    custom_prompt_text = ""
    if preset_key == "custom":
        custom_prompt_text = st.text_area(
            "Enter your custom extraction prompt:",
            value="Extract all pricing plans, product names, and feature comparisons from these slides.",
            placeholder="Specify exactly what fields or data points you want to extract...",
            height=100,
        )
    else:
        st.info("ℹ️ **Structured Data & Tables**: Extracts structured matrices, financial tables, and data metrics into clean spreadsheets.")

# Big Extraction Button
if st.button("🚀 Extract Data from Selected Slides", type="primary", use_container_width=True):
    if not st.session_state.selected_pages:
        st.warning("⚠️ Please select at least one slide to extract data from.")
    else:
        with st.spinner("Extracting structured data from selected slides..."):
            start_time = time.time()

            if "Groq" in engine_choice:
                if not groq_api_key:
                    st.warning("⚠️ No Groq API Key found. Falling back to the Zero-Key Local Parser...")
                    result = extractor.extract_with_local_parser(
                        st.session_state.pdf_bytes,
                        st.session_state.selected_pages,
                        preset=preset_key,
                        custom_prompt=custom_prompt_text,
                    )
                else:
                    result = extractor.extract_with_groq_ai(
                        st.session_state.pdf_bytes,
                        st.session_state.selected_pages,
                        preset=preset_key,
                        custom_prompt=custom_prompt_text,
                        api_key=groq_api_key,
                        model=groq_model,
                    )
                    # If Groq fails (e.g. invalid key), offer fallback
                    if not result.get("success"):
                        st.error(f"Groq API Error: {result.get('error')}. Falling back to Local Parser...")
                        result = extractor.extract_with_local_parser(
                            st.session_state.pdf_bytes,
                            st.session_state.selected_pages,
                            preset=preset_key,
                            custom_prompt=custom_prompt_text,
                        )
            else:
                # Zero-key Local Parser
                result = extractor.extract_with_local_parser(
                    st.session_state.pdf_bytes,
                    st.session_state.selected_pages,
                    preset=preset_key,
                    custom_prompt=custom_prompt_text,
                )

            elapsed = round(time.time() - start_time, 2)
            result["elapsed"] = elapsed
            st.session_state.extracted_result = result

# ----------------- STEP 4: PREVIEW & EDIT -----------------
if st.session_state.extracted_result is not None:
    res = st.session_state.extracted_result
    st.markdown("---")
    st.markdown("### 📋 Step 4: Interactive Data Preview & Verification")

    st.success(f"✅ Extracted successfully using **{res.get('engine')}** in **{res.get('elapsed', 0)}s**")

    data = res.get("data", [])
    df = extractor.normalize_to_dataframe(data)

    tab_table, tab_json = st.tabs(["📊 Interactive Table Editor", "🔍 Raw JSON"])

    with tab_table:
        if not df.empty:
            filter_col1, filter_col2 = st.columns([1, 2])
            with filter_col1:
                slide_options = ["All Selected Slides"] + sorted(list(df["Slide"].unique())) if "Slide" in df.columns else ["All Selected Slides"]
                selected_slide_filter = st.selectbox("🔍 Filter View by Slide:", options=slide_options, index=0)
            
            display_df = df if selected_slide_filter == "All Selected Slides" else df[df["Slide"] == selected_slide_filter]
            
            st.caption(f"✏️ Showing **{len(display_df)} rows** across **{len(display_df.columns)} columns**. Double-click any cell to edit:")
            edited_df = st.data_editor(
                display_df,
                use_container_width=True,
                num_rows="dynamic",
                key=f"table_editor_{selected_slide_filter}",
            )
        else:
            st.warning("No structured table rows found. Check the Raw JSON tab.")
            edited_df = df

    with tab_json:
        st.json(data)

    # ----------------- STEP 5: EXPORT & DOWNLOAD -----------------
    st.markdown("---")
    st.markdown("### 💾 Step 5: Export & Download")

    export_df = edited_df if not edited_df.empty else df

    down_col1, down_col2, down_col3 = st.columns(3)

    with down_col1:
        if not export_df.empty:
            excel_bytes = extractor.create_excel_bytes(export_df)
            st.download_button(
                label="📥 Download Excel (.xlsx)",
                data=excel_bytes,
                file_name=f"extracted_{st.session_state.pdf_name.replace('.pdf', '')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        else:
            st.button("📥 Download Excel (.xlsx)", disabled=True, use_container_width=True)

    with down_col2:
        if not export_df.empty:
            csv_bytes = extractor.create_csv_bytes(export_df)
            st.download_button(
                label="📥 Download CSV (.csv)",
                data=csv_bytes,
                file_name=f"extracted_{st.session_state.pdf_name.replace('.pdf', '')}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        else:
            st.button("📥 Download CSV (.csv)", disabled=True, use_container_width=True)

    with down_col3:
        json_bytes = extractor.create_json_bytes(data)
        st.download_button(
            label="📥 Download JSON (.json)",
            data=json_bytes,
            file_name=f"extracted_{st.session_state.pdf_name.replace('.pdf', '')}.json",
            mime="application/json",
            use_container_width=True,
        )
