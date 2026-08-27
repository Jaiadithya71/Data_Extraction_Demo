# 📊 PDF Slide Data Extractor (Free Client Demo)

A simple, interactive web application prototype that allows clients to upload PDF presentations, selectively choose slides/pages visually, extract structured data (tables, KPIs, custom queries) using **Free Groq Llama 3.2 Vision AI** or an offline zero-key parser, review/edit the data live, and download it as formatted **Excel (`.xlsx`)**, **CSV**, or **JSON**.

---

## 🌟 Key Features
- **Visual Slide Selector**: View slide thumbnails directly in the browser and select pages via checkboxes or text range (e.g. `1, 3-5, 8`).
- **Default Engine - Free Groq Vision API**: Powered by `llama-3.2-11b-vision-preview` (ultra-fast inference, 100% free tier, no credit card required).
- **In-App Performance Tier Notice**: Explains how the prototype can be swapped to Gemini 2.5 Flash, Claude 3.5 Sonnet, or GPT-4o for production.
- **Zero-Key Offline Fallback**: Gracefully extracts tables and text using `PyMuPDF` and `pdfplumber` even if no API key is supplied.
- **Interactive Live Preview**: Built-in data table editor (`st.data_editor`) allowing clients to double-click and tweak data before downloading.
- **1-Click Free Exports**: Instant download in **Excel (.xlsx)**, **CSV**, and **JSON**.

---

## 🚀 Quickstart (Local Run)

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. (Optional) Configure Free Groq API Key
1. Get a free API key at [https://console.groq.com/keys](https://console.groq.com/keys) (takes 30 seconds, no credit card).
2. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
3. Set your key: `GROQ_API_KEY=gsk_...`
*(Note: You can also enter the key directly in the web app sidebar or use the Zero-Key Local Parser).*

### 3. Run the App
```bash
streamlit run app.py
```
Open your browser at `http://localhost:8501`.

---

## 🌐 100% Free Cloud Deployment (Streamlit Community Cloud)

You can share a live HTTPS URL with your client for free in 3 minutes:

1. **Push to GitHub**:
   - Push this folder to a GitHub repository (public or private).
2. **Deploy on Streamlit Cloud**:
   - Visit [share.streamlit.io](https://share.streamlit.io) and log in with GitHub.
   - Click **"New App"** and select your repository.
   - Main file path: `app.py`.
3. **Add Secret (Optional)**:
   - In App Settings > **Secrets**, add:
     ```toml
     GROQ_API_KEY = "gsk_your_free_key"
     ```
   - This allows your client to use the AI Vision engine without entering any API key themselves!
4. **Share Public URL**: Send the generated link (`https://<your-app>.streamlit.app`) to your client.
