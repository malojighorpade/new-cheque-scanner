"""
detect_regions.py  –  Standalone utility to visualise detected text regions.
Draws green bounding boxes on each image and saves to ../detected_regions/.
Run directly:  python detect_regions.py
"""

import cv2
import os

INPUT_FOLDER  = "../processed_images"
OUTPUT_FOLDER = "../detected_regions"

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

for file in os.listdir(INPUT_FOLDER):
    if not file.lower().endswith(".png"):
        continue

    path = os.path.join(INPUT_FOLDER, file)
    print("Processing:", path)

    img = cv2.imread(path)
    if img is None:
        print(f"  ⚠️  Could not read {path}, skipping.")
        continue

    # If single-channel (grayscale), convert to BGR for coloured boxes
    if len(img.shape) == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Threshold – find dark ink on light paper
    _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)

    # Dilate to merge nearby glyphs into word/line blobs
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 10))
    dilated = cv2.dilate(thresh, kernel, iterations=2)

    contours, _ = cv2.findContours(
        dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w > 100 and h > 30:
            cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)

    output_path = os.path.join(OUTPUT_FOLDER, file)
    cv2.imwrite(output_path, img)
    print("  Saved:", output_path)

print("\n✅ Text region detection complete.")
