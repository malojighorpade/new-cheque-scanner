import os
import json
import re
import cv2
from google import genai


def compress_image(path, width=1200, height=600):
    """
    Read an image, resize it for API efficiency, and return PNG bytes.
    """
    img = cv2.imread(path)

    if img is None:
        raise ValueError(f"Could not read image: {path}")

    img = cv2.resize(img, (width, height))
    _, buffer = cv2.imencode(".png", img)
    return buffer.tobytes()


def clean_json_response(text):
    """
    Strip markdown code fences and extract the JSON object from model response.
    """
    # Remove ```json ... ``` or ``` ... ``` wrappers
    text = re.sub(r"```(?:json)?", "", text).strip()
    text = text.rstrip("`").strip()

    # Try to find the first {...} block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return match.group(0)

    return text


def extract_cheque_data(original_image_path, api_key, crop_image_path=None):
    """
    Call Gemini API with the full cheque image (and optionally a cropped region).
    Returns a dict with extracted cheque fields, or {"error": "..."} on failure.
    """
    try:
        print(f"🚀 Calling Gemini API for: {os.path.basename(original_image_path)}")

        client = genai.Client(api_key=api_key)

        prompt = """
You are a cheque data extraction expert.
Carefully analyze the provided cheque image(s) and extract the following fields.

Return ONLY a valid JSON object with exactly these keys (no extra text, no markdown):
{
  "bank_name": "...",
  "date": "DD/MM/YYYY",
  "payee_name": "...",
  "amount_numeric": "...",
  "amount_words": "...",
  "cheque_number": "...",
  "account_number": "...",
  "ifsc_code": "...",
  "micr_code": "...",
  "signature_present": true or false
}

Rules:
- date must be in DD/MM/YYYY format
- cheque_number is 6-10 digits
- ifsc_code must match pattern: 4 letters + 0 + 6 alphanumeric
- micr_code is exactly 9 digits
- signature_present must be boolean true or false
- If a field is not visible or unclear, set it to null
"""

        contents = [
            prompt,
            genai.types.Part.from_bytes(
                data=compress_image(original_image_path),
                mime_type="image/png"
            )
        ]

        # Include crop image if available for better accuracy
        if crop_image_path and os.path.exists(crop_image_path):
            contents.append(
                genai.types.Part.from_bytes(
                    data=compress_image(crop_image_path),
                    mime_type="image/png"
                )
            )

        response = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=contents
        )

        print("✅ Gemini API call completed")

        if not hasattr(response, "text") or not response.text:
            return {"error": "Empty response from Gemini"}

        cleaned = clean_json_response(response.text)
        extracted = json.loads(cleaned)

        # Ensure signature_present is always a bool
        sig = extracted.get("signature_present")
        if isinstance(sig, str):
            extracted["signature_present"] = sig.lower() in ("true", "yes", "1")
        elif sig is None:
            extracted["signature_present"] = False

        return extracted

    except json.JSONDecodeError as e:
        return {"error": f"JSON parse error: {str(e)} | Raw: {response.text[:200]}"}
    except Exception as e:
        return {"error": str(e)}
