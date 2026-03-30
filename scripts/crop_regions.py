import cv2
import os


def crop_regions(input_folder, output_folder):
    """
    Detect and crop significant text regions from preprocessed cheque images.
    Returns a dict mapping original image path → list of cropped region paths.
    Only keeps up to 2 regions per image to avoid over-segmentation.
    """
    os.makedirs(output_folder, exist_ok=True)

    cropped_map = {}

    for file in os.listdir(input_folder):
        if not file.lower().endswith(".png"):
            continue

        path = os.path.join(input_folder, file)
        img = cv2.imread(path)

        if img is None:
            print(f"⚠️ Could not read image: {path}")
            continue

        # If grayscale (single channel from preprocessing), convert back to BGR for saving
        if len(img.shape) == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Threshold to find dark text/content on light background
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)

        # Dilate to merge nearby text into larger blocks
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 10))
        dilated = cv2.dilate(thresh, kernel, iterations=2)

        contours, _ = cv2.findContours(
            dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        # Sort contours top-to-bottom
        contours = sorted(contours, key=lambda c: cv2.boundingRect(c)[1])

        regions = []
        count = 0

        for c in contours:
            x, y, w, h = cv2.boundingRect(c)

            # Only keep meaningful-sized regions
            if w > 150 and h > 40:
                # Add small padding around crop
                pad = 5
                x1 = max(0, x - pad)
                y1 = max(0, y - pad)
                x2 = min(img.shape[1], x + w + pad)
                y2 = min(img.shape[0], y + h + pad)

                crop = img[y1:y2, x1:x2]

                crop_path = os.path.join(
                    output_folder,
                    f"{os.path.splitext(file)[0]}_region_{count}.png"
                )

                cv2.imwrite(crop_path, crop)
                regions.append(crop_path)
                count += 1

        # Limit to top 2 most significant regions
        cropped_map[path] = regions[:2]

    return cropped_map
