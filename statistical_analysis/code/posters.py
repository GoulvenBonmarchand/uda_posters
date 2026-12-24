"""Measurement functions from C's 02_features_creation notebook, without display cells."""
import math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps

model_path = Path(__file__).resolve().parents[1] / "inputs/face_detection_yunet_2023mar.onnx"
WIDTH, HEIGHT = 300, 450
POSTER_AREA = WIDTH * HEIGHT
cv2.setNumThreads(2)
detector = cv2.FaceDetectorYN.create(str(model_path), "", (WIDTH, HEIGHT), 0.70, 0.30, 5000)
rows, columns = np.indices((9, 6))
centers = np.column_stack(((columns.ravel() + 0.5) / 6, (rows.ravel() + 0.5) / 9))
uniform_radius = np.sqrt(((centers - 0.5) ** 2).sum(axis=1).mean())


def load_poster(path):
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert('RGB')
        return np.asarray(image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS))


def detail_map(gray):
    brightness = gray.astype('float32') / 255
    fine = cv2.GaussianBlur(brightness, (0, 0), 0.8)
    coarse = cv2.GaussianBlur(brightness, (0, 0), 2.0)
    return np.abs(fine - coarse)


def tile_energy(detail):
    tiles = detail.reshape(9, 50, 6, 50)
    means = tiles.mean(axis=(1, 3))
    return np.maximum(means - 1 / 255, 0)


def box_area(box):
    left, top, right, bottom = box
    return (right - left) * (bottom - top)


def detect_faces(rgb):
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    _, detections = detector.detect(bgr)
    if detections is None:
        return []

    boxes = []
    for x, y, width, height in detections[:, :4]:
        left = max(0, math.floor(x))
        top = max(0, math.floor(y))
        right = min(WIDTH, math.ceil(x + width))
        bottom = min(HEIGHT, math.ceil(y + height))
        if right - left >= 12 and bottom - top >= 12:
            boxes.append((left, top, right, bottom))

    return sorted(boxes, key=box_area, reverse=True)


def hotspot_share(energy):
    total = energy.sum()
    if total == 0:
        return 0.0

    strongest = np.sort(energy.ravel())[-14:]
    share = strongest.sum() / total
    uniform_share = 14 / energy.size
    score = (share - uniform_share) / (1 - uniform_share)
    return float(np.clip(score, 0, 1))


def spatial_compactness(energy):
    weights = energy.ravel()
    if weights.sum() == 0:
        return 0.0

    center = np.average(centers, axis=0, weights=weights)
    squared_distances = ((centers - center) ** 2).sum(axis=1)
    radius = np.sqrt(np.average(squared_distances, weights=weights))
    return 1 - radius / uniform_radius


def face_area_gap(boxes):
    largest = box_area(boxes[0]) if boxes else 0
    second = box_area(boxes[1]) if len(boxes) > 1 else 0
    return (largest - second) / POSTER_AREA


def surrounding_band(boxes):
    left, top, right, bottom = boxes[0]
    pad_x = math.ceil((right - left) * 0.20)
    pad_y = math.ceil((bottom - top) * 0.20)

    band = np.zeros((HEIGHT, WIDTH), dtype=bool)
    band[max(0, top - pad_y):bottom + pad_y, max(0, left - pad_x):right + pad_x] = True
    for x0, y0, x1, y1 in boxes:
        band[y0:y1, x0:x1] = False
    return band


def face_contrast(detail, boxes):
    if not boxes:
        return np.nan

    band = surrounding_band(boxes)
    if band.sum() < 64:
        return np.nan

    left, top, right, bottom = boxes[0]
    face_mean = detail[top:bottom, left:right].mean()
    band_mean = detail[band].mean()
    return (face_mean - band_mean) / (face_mean + band_mean + 2 / 255)


def poster_features(path):
    rgb = load_poster(path)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    detail = detail_map(gray)
    energy = tile_energy(detail)
    boxes = detect_faces(rgb)

    return {
        'detail_concentration': hotspot_share(energy),
        'detail_spatial_compactness': spatial_compactness(energy),
        'face_area_gap': face_area_gap(boxes),
        'face_surround_detail_contrast': face_contrast(detail, boxes),
        'canny_edge_fraction': (cv2.Canny(gray, 100, 200) > 0).mean(),
        'dominant_face_area_share': box_area(boxes[0]) / POSTER_AREA if boxes else 0.0,
        'face_count': len(boxes)
    }
