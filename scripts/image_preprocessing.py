import cv2
import os


def preprocess_images(input_folder, output_folder):
    """
    Preprocess PNG images: grayscale → CLAHE contrast → Gaussian blur → resize.
    Returns list of output image paths.
    """
    os.makedirs(output_folder, exist_ok=True)

    processed_paths = []

    for file in os.listdir(input_folder):
        if file.lower().endswith(".png"):

            path = os.path.join(input_folder, file)
            img = cv2.imread(path)

            if img is None:
                print(f"⚠️ Could not read image: {path}")
                continue

            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # CLAHE contrast enhancement
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            contrast = clahe.apply(gray)

            # Gaussian blur to reduce noise
            blur = cv2.GaussianBlur(contrast, (3, 3), 0)

            # Resize to fixed size for consistent processing
            resized = cv2.resize(blur, (1200, 600))

            out = os.path.join(output_folder, file)
            cv2.imwrite(out, resized)

            processed_paths.append(out)

    return processed_paths
