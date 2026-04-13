import os
import sys
import tempfile
import io

import pandas as pd
import streamlit as st

# ── Make sure the scripts/ folder is importable ──
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))

from scripts.pdf_to_image      import convert_pdf_to_images
from image_preprocessing import preprocess_images
from crop_regions      import crop_regions
from gemini_extract    import extract_cheque_data
from validate_cheque   import validate_cheque_data
from export_cheque_data import build_final_row


# ──────────────────────────────────────────────────
# PAGE CONFIG & SESSION STATE
# ──────────────────────────────────────────────────
st.set_page_config(page_title="Cheque Scanner", layout="wide")

st.title("🏦 Cheque Scanner & Data Extractor")
st.write(
    "Upload a cheque PDF → extract structured data via Gemini AI → "
    "validate every field → download Excel output."
)

# Initialize Session State variables to prevent re-running
if "extraction_complete" not in st.session_state:
    st.session_state.extraction_complete = False
if "df" not in st.session_state:
    st.session_state.df = pd.DataFrame()

# ──────────────────────────────────────────────────
# API KEY & FILE UPLOAD
# ──────────────────────────────────────────────────
api_key = st.text_input("🔑 Enter your Gemini API Key", type="password")

if not api_key:
    st.warning("⚠️ Please enter your Gemini API key to continue.")
    st.stop()

uploaded_file = st.file_uploader("📄 Upload Cheque PDF", type=["pdf"])

if uploaded_file is None:
    st.info("Please upload a PDF file to begin.")
    st.stop()
else:
    st.success(f"✅ File received: **{uploaded_file.name}**")

# ──────────────────────────────────────────────────
# PROCESSING (Only runs once when button is clicked)
# ──────────────────────────────────────────────────
if st.button("🚀 Process PDF"):
    with tempfile.TemporaryDirectory() as temp_dir:
        # Save uploaded PDF
        pdf_path = os.path.join(temp_dir, uploaded_file.name)
        with open(pdf_path, "wb") as f:
            f.write(uploaded_file.read())

        progress = st.progress(0)
        status   = st.empty()

        # ── STEP 1
        status.text("Step 1/5 — Converting PDF pages to images…")
        raw_folder   = os.path.join(temp_dir, "raw_images")
        image_files  = sorted(convert_pdf_to_images(pdf_path, raw_folder))

        if not image_files:
            st.error("❌ No pages found in the PDF.")
            st.stop()
        progress.progress(20)

        # ── STEP 2
        status.text("Step 2/5 — Preprocessing images…")
        processed_folder = os.path.join(temp_dir, "processed_images")
        processed_files  = preprocess_images(raw_folder, processed_folder)
        progress.progress(40)

        # ── STEP 3
        status.text("Step 3/5 — Cropping regions…")
        crop_folder  = os.path.join(temp_dir, "cropped_regions")
        cropped_map  = crop_regions(processed_folder, crop_folder)
        progress.progress(55)

        # ── STEP 4
        status.text("Step 4/5 — Extracting data via Gemini…")
        all_rows = []

        for i, img_path in enumerate(processed_files):
            base_name = os.path.basename(img_path)
            
            # Only ONE region per page
            regions = cropped_map.get(img_path, [])
            region_path = regions[0] if regions else None

            try:
                extracted_data = extract_cheque_data(
                    img_path,
                    api_key,
                    region_path
                )
            except Exception as e:
                extracted_data = {"error": str(e)}

            # ── Build row ──
            if "error" in extracted_data:
                row = {
                    "source_file": base_name, "bank_name": None, "date": None,
                    "payee_name": None, "amount_numeric": None, "amount_words": None,
                    "cheque_number": None, "account_number": None, "ifsc_code": None,
                    "signature_above_name": None,
                    "signature_present": None, "is_valid": False, "confidence_score": 0,
                    "confidence_level": "Low", "error_flags": extracted_data.get("error"),
                }
            else:
                validation_result = validate_cheque_data(extracted_data)
                row = build_final_row(extracted_data, validation_result, base_name)

            all_rows.append(row)
            progress.progress(55 + int((i + 1) / len(processed_files) * 35))

        # ── STEP 5
        status.text("Step 5/5 — Formatting Data…")
        df = pd.DataFrame(all_rows)

        col_order = [
            "source_file", "bank_name", "date", "payee_name",
            "amount_numeric", "amount_words", "cheque_number", "account_number",
            "ifsc_code", "signature_above_name", "signature_present",
            "is_valid", "confidence_score", "confidence_level", "error_flags",
        ]
        
        # Ensure columns exist before reindexing
        existing_cols = [col for col in col_order if col in df.columns]
        df = df[existing_cols]

        # Save to session state so it survives app re-runs
        st.session_state.df = df
        st.session_state.extraction_complete = True
        
        progress.progress(100)
        status.text("✅ Done!")


# ─────────────────────────────────────────────
# RESULTS + EDIT FEATURE (Displays if extraction is done)
# ─────────────────────────────────────────────
if st.session_state.extraction_complete:
    st.subheader("📊 Extracted Results")
    st.info("💡 **Tip:** Double-click any cell below to edit the data directly. Changes save automatically when you press Enter.")

    edited_df = st.data_editor(
        st.session_state.df,
        use_container_width=True,
        num_rows="dynamic",
        key="editor"
    )

    # Sync user edits back to session state
    st.session_state.df = edited_df

    total   = len(edited_df)
    valid   = int(edited_df["is_valid"].sum()) if "is_valid" in edited_df.columns else 0
    invalid = total - valid

    col1, col2, col3 = st.columns(3)
    col1.metric("Total", total)
    col2.metric("Valid", valid)
    col3.metric("Invalid", invalid)

    # ── Excel Export (Using your original pandas method) ──
    output = io.BytesIO()
    
    # This uses pandas default engine (which worked for you before) instead of forcing xlsxwriter
    edited_df.to_excel(output, index=False)
    
    excel_data = output.getvalue()

    st.download_button(
        label="⬇️ Download Corrected Excel",
        data=excel_data,
        file_name="corrected_cheque_data.xlsx"
    )