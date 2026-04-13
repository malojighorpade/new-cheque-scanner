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

        prompt = """You are an expert cheque data extraction system with high accuracy in OCR and document understanding.

Carefully analyze the provided cheque image and extract the required fields. Use positional understanding and typical cheque layout knowledge to improve accuracy.

Return ONLY a valid JSON object with exactly these keys (no explanation, no markdown, no extra text):

{
  "bank_name": "...",
  "date": "DD/MM/YYYY",
  "payee_name": "...",
  "amount_numeric": "...",
  "amount_words": "...",
  "cheque_number": "...",
  "account_number": "...",
  "ifsc_code": "...",
  "signature_above_name": "...",  # Optional: Name above signature if present
  "signature_present": true or false
}

------------------------
EXTRACTION GUIDELINES:
------------------------

1. Bank Name:
   - Usually located at the top (left or center).
   - Often printed in bold or logo area.

2. Date:
   - Usually in the top-right corner.
   - Convert to strictly DD/MM/YYYY format.
   - If partially visible, infer cautiously; otherwise return null.

3. Payee Name:
   - Found after "Pay" or "Pay to".
   - Ignore prefixes like Mr., Ms., etc.

4. Amount (Numeric):
   - Located inside a box on the right side.
   - Remove currency symbols and commas if needed.

5. Amount (Words):
   - Written in a sentence line (e.g., "Rupees Five Thousand Only").
   - Do not modify wording.

6. Cheque Number:
   - First 6 digits from the MICR line at the bottom.
   - Must extract only the first 6 digits.

7. Account Number:
   - May appear near MICR or printed area.
   - If unclear, return null.

8. IFSC Code:
   - Must match pattern: 4 letters + 0 + 6 alphanumeric characters (e.g., SBIN0123456).
   - Usually printed near bank details.

9. Signature:
   - Located at the bottom-right area.
   - If any handwritten signature is visible → true
   - Otherwise → false
10 Name above signature id it present
   -it may at bottom right corner above signature

------------------------
IMPORTANT RULES:
------------------------


- Do NOT hallucinate values.
- If any field is missing or unclear → set it to null.
- Maintain strict formatting.
- Ensure IFSC format validation before returning.
- Ensure cheque_number is exactly first 6 digits only.



 and also maintain the sequence also cheques while giving the response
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
