import os
import json
from PIL import Image
from dotenv import load_dotenv
from google import genai

try:
    import streamlit as st
except Exception:
    st = None

load_dotenv()


def get_api_key():
    api_key = None

    if st is not None:
        try:
            api_key = st.secrets["GOOGLE_API_KEY"]
        except Exception:
            pass

    if not api_key:
        api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY not found in Streamlit secrets or .env")

    return api_key


CHEQUE_SCHEMA = {
    "type": "object",
    "properties": {
        "bank_name": {"type": ["string", "null"]},
        "date": {"type": ["string", "null"]},
        "payee_name": {"type": ["string", "null"]},
        "amount_numeric": {"type": ["string", "number", "integer", "null"]},
        "amount_words": {"type": ["string", "null"]},
        "cheque_number": {"type": ["string", "null"]},
        "account_number": {"type": ["string", "null"]},
        "ifsc_code": {"type": ["string", "null"]},
        "micr_code": {"type": ["string", "null"]},
        "signature_present": {"type": ["boolean", "null"]}
    },
    "required": [
        "bank_name",
        "date",
        "payee_name",
        "amount_numeric",
        "amount_words",
        "cheque_number",
        "account_number",
        "ifsc_code",
        "micr_code",
        "signature_present"
    ]
}


def extract_cheque_data(original_image_path, crop_image_path=None):
    try:
        api_key = get_api_key()
        client = genai.Client(api_key=api_key)

        original_img = Image.open(original_image_path)

        prompt = """
Extract cheque data from the image(s).

Return exactly these fields:
bank_name, date, payee_name, amount_numeric, amount_words,
cheque_number, account_number, ifsc_code, micr_code, signature_present

Rules:
- Return only structured data
- If a field is not visible, return null
- Do not add extra fields
"""

        contents = [prompt, original_img]

        if crop_image_path and os.path.exists(crop_image_path):
            crop_img = Image.open(crop_image_path)
            contents.append(crop_img)

        response = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=contents,
            config={
                "response_mime_type": "application/json",
                "response_json_schema": CHEQUE_SCHEMA,
            },
        )

        text_output = None

        if hasattr(response, "text") and response.text:
            text_output = response.text
        else:
            try:
                text_output = response.candidates[0].content.parts[0].text
            except Exception:
                text_output = None

        if not text_output:
            return {
                "error": "Empty response from Gemini"
            }

        try:
            return json.loads(text_output)
        except Exception:
            return {
                "error": "Invalid JSON returned by Gemini",
                "raw_output": text_output
            }

    except Exception as e:
        return {
            "error": f"Gemini API call failed: {type(e).__name__}: {str(e)}"
        }


if __name__ == "__main__":
    original_path = r"C:\Users\Saurabh\Desktop\cheque_scanner_project\processed_images\page_1.png"
    crop_path = None

    result = extract_cheque_data(original_path, crop_path)
    print(json.dumps(result, indent=4))