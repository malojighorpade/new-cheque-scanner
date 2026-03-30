import os
import sys
import tempfile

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
# PAGE CONFIG
# ──────────────────────────────────────────────────
st.set_page_config(page_title="Cheque Scanner", layout="wide")

st.title("🏦 Cheque Scanner & Data Extractor")
st.write(
    "Upload a cheque PDF → extract structured data via Gemini AI → "
    "validate every field → download Excel output."
)

# ──────────────────────────────────────────────────
# API KEY
# ──────────────────────────────────────────────────
api_key = st.text_input("🔑 Enter your Gemini API Key", type="password")

if not api_key:
    st.warning("⚠️ Please enter your Gemini API key to continue.")
    st.stop()

# ──────────────────────────────────────────────────
# FILE UPLOAD
# ──────────────────────────────────────────────────
uploaded_file = st.file_uploader("📄 Upload Cheque PDF", type=["pdf"])

if uploaded_file is None:
    st.info("Please upload a PDF file to begin.")
    st.stop()

st.success(f"✅ File received: **{uploaded_file.name}**")

if not st.button("🚀 Process PDF"):
    st.stop()

# ──────────────────────────────────────────────────
# PROCESSING
# ──────────────────────────────────────────────────
with tempfile.TemporaryDirectory() as temp_dir:

    # Save uploaded PDF to disk
    pdf_path = os.path.join(temp_dir, uploaded_file.name)
    with open(pdf_path, "wb") as f:
        f.write(uploaded_file.read())

    progress = st.progress(0)
    status   = st.empty()

    # ── STEP 1: PDF → images ──────────────────────
    status.text("Step 1/5 — Converting PDF pages to images…")
    raw_folder   = os.path.join(temp_dir, "raw_images")
    image_files  = convert_pdf_to_images(pdf_path, raw_folder)
    image_files  = sorted(image_files)

    if not image_files:
        st.error("❌ No pages found in the PDF. Please check the file and try again.")
        st.stop()

    st.info(f"📑 Pages detected: **{len(image_files)}**")
    progress.progress(20)

    # ── STEP 2: Preprocessing ─────────────────────
    status.text("Step 2/5 — Preprocessing images (contrast / blur / resize)…")
    processed_folder = os.path.join(temp_dir, "processed_images")
    processed_files  = preprocess_images(raw_folder, processed_folder)
    progress.progress(40)

    # ── STEP 3: Crop regions ──────────────────────
    status.text("Step 3/5 — Detecting & cropping text regions…")
    crop_folder  = os.path.join(temp_dir, "cropped_regions")
    cropped_map  = crop_regions(processed_folder, crop_folder)
    progress.progress(55)

    # ── STEP 4: Extract + Validate ────────────────
    status.text("Step 4/5 — Extracting cheque data via Gemini AI…")
    all_rows = []

    for i, img_path in enumerate(processed_files):

        base_name = os.path.basename(img_path)
        st.write(f"📄 **Processing page:** `{base_name}`")

        regions = cropped_map.get(img_path, [])[:2]   # max 2 regions

        # If no regions detected, still run on full image (region=None)
        if not regions:
            regions = [None]

        st.write(f"🔍 Regions to analyse: **{len(regions)}**")

        for region_path in regions:

            region_label = os.path.basename(region_path) if region_path else "full image"
            st.write(f"  ➡️  Sending to Gemini: `{region_label}`")

            try:
                with st.spinner("🤖 Gemini is analysing the cheque…"):
                    extracted_data = extract_cheque_data(
                        img_path,
                        api_key,
                        region_path
                    )
            except Exception as e:
                st.error(f"❌ Unexpected error calling Gemini: {e}")
                extracted_data = {"error": str(e)}

            # ── Build row ──
            if "error" in extracted_data:
                st.warning(f"⚠️ Extraction error: {extracted_data['error']}")
                row = {
                    "source_file":       base_name,
                    "bank_name":         None,
                    "date":              None,
                    "payee_name":        None,
                    "amount_numeric":    None,
                    "amount_words":      None,
                    "cheque_number":     None,
                    "account_number":    None,
                    "ifsc_code":         None,
                    "micr_code":         None,
                    "signature_present": None,
                    "is_valid":          False,
                    "confidence_score":  0,
                    "confidence_level":  "Low",
                    "error_flags":       extracted_data.get("error"),
                }
            else:
                validation_result = validate_cheque_data(extracted_data)
                row = build_final_row(
                    extracted_data,
                    validation_result,
                    base_name
                )

                # Show inline validation badge
                if row["is_valid"]:
                    st.success("  ✅ Cheque is **VALID**")
                else:
                    st.warning(f"  ⚠️ Cheque is **INVALID** — {row['error_flags']}")

            all_rows.append(row)

        # Update progress proportionally across pages
        progress.progress(55 + int((i + 1) / len(processed_files) * 35))

    # ── STEP 5: Export to Excel ───────────────────
    status.text("Step 5/5 — Building Excel output…")

    df = pd.DataFrame(all_rows)

    # Reorder columns for readability
    col_order = [
        "source_file", "bank_name", "date", "payee_name",
        "amount_numeric", "amount_words", "cheque_number", "account_number",
        "ifsc_code", "micr_code", "signature_present",
        "is_valid", "confidence_score", "confidence_level", "error_flags",
    ]
    df = df.reindex(columns=col_order)

    output_excel = os.path.join(temp_dir, "cheque_output.xlsx")
    df.to_excel(output_excel, index=False)

    progress.progress(100)
    status.text("✅ All done!")

    # ── RESULTS ───────────────────────────────────
    st.subheader("📊 Extracted Results")
    st.dataframe(df, use_container_width=True)

    total   = len(df)
    valid   = int(df["is_valid"].sum())
    invalid = total - valid

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Cheques", total)
    col2.metric("✅ Valid",   valid)
    col3.metric("❌ Invalid", invalid)

    # ── DOWNLOAD ──────────────────────────────────
    with open(output_excel, "rb") as f:
        st.download_button(
            label="⬇️ Download Excel Report",
            data=f,
            file_name="cheque_output.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
