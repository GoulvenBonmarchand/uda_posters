"""Compute prespecified poster features. Run inside the extracted data package."""
import csv
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
INPUT_CSV = ROOT / "film_sample.csv"
MODEL = ROOT / "face_detection_yunet_2023mar.onnx"
OUTPUT_CSV = ROOT / "poster_features.csv"
WIDTH = 300
HEIGHT = 450
MISSING_FACE = {"face_mean_luminance": "", "face_mean_saturation": "", "face_center_offset": ""}


def brightness_and_saturation(rgb):
    luminance = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype("float32") / 255
    saturation = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[:, :, 1].astype("float32") / 255
    return luminance, saturation


def detail_spatial_compactness(energy):
    """Compare weighted detail radius with its uniform-grid reference."""
    if energy.sum() <= 0:
        return 0.0
    y, x = np.indices((9, 6))
    points = np.column_stack(((x.ravel() + 0.5) / 6, (y.ravel() + 0.5) / 9))
    center = np.average(points, axis=0, weights=energy)
    distance_sq = ((points - center) ** 2).sum(axis=1)
    radius = np.sqrt(np.average(distance_sq, weights=energy))
    uniform_radius = np.sqrt(((points - 0.5) ** 2).sum(axis=1).mean())
    return float(1 - radius / uniform_radius)


def face_surround_detail_contrast(detail, face, other_faces):
    """Contrast the selected face with the band immediately around it."""
    left, top, right, bottom = face
    pad_x = math.ceil((right - left) * 0.20)
    pad_y = math.ceil((bottom - top) * 0.20)
    x0, x1 = max(0, left - pad_x), min(WIDTH, right + pad_x)
    y0, y1 = max(0, top - pad_y), min(HEIGHT, bottom + pad_y)
    ring = np.ones((y1 - y0, x1 - x0), dtype=bool)
    for x_left, y_top, x_right, y_bottom in (face, *other_faces):
        a, b = max(x0, x_left), min(x1, x_right)
        c, d = max(y0, y_top), min(y1, y_bottom)
        if a < b and c < d:
            ring[c - y0 : d - y0, a - x0 : b - x0] = False
    if ring.sum() < 64:
        return ""
    face_energy = detail[top:bottom, left:right].mean()
    ring_energy = detail[y0:y1, x0:x1][ring].mean()
    return float((face_energy - ring_energy) / (face_energy + ring_energy + 2 / 255))


def describe_poster(path, detector):
    with Image.open(path) as file:
        rgb_img = ImageOps.exif_transpose(file).convert("RGB").resize(
            (WIDTH, HEIGHT), Image.Resampling.LANCZOS
        )
    rgb = np.asarray(rgb_img)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    luminance, saturation = brightness_and_saturation(rgb)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    _, detections = detector.detect(bgr)

    boxes = []
    if detections is not None:
        for x, y, width, height in detections[:, :4]:
            left, top = max(0, math.floor(x)), max(0, math.floor(y))
            right, bottom = min(WIDTH, math.ceil(x + width)), min(HEIGHT, math.ceil(y + height))
            if right - left >= 12 and bottom - top >= 12:
                boxes.append((left, top, right, bottom))

    fine = cv2.GaussianBlur(luminance, (0, 0), 0.8)
    coarse = cv2.GaussianBlur(luminance, (0, 0), 2.0)
    detail = np.abs(fine - coarse)
    tile_detail = detail.reshape(9, 50, 6, 50).mean(axis=(1, 3)).flatten()
    energy = np.maximum(tile_detail - 1.0 / 255, 0)
    count = 14
    uniform = count / len(energy)
    concentration = (
        (np.sort(energy)[-count:].sum() / energy.sum() - uniform) / (1 - uniform)
        if energy.sum() > 0 else 0.0
    )
    features = {
        "detail_concentration": float(np.clip(concentration, 0, 1)),
        "detail_spatial_compactness": detail_spatial_compactness(energy),
        "face_surround_detail_contrast": "",
        "canny_edge_fraction": float((cv2.Canny(gray, 100, 200) > 0).mean()),
        "face_count": len(boxes),
        "face_area_gap": 0.0,
        "dominant_face_area_share": 0.0,
        "whole_mean_luminance": float(luminance.mean()),
        "whole_mean_saturation": float(saturation.mean()),
        **MISSING_FACE,
    }
    if boxes:
        def area(box):
            left, top, right, bottom = box
            return (right - left) * (bottom - top)

        ordered = sorted(boxes, key=area, reverse=True)
        left, top, right, bottom = ordered[0]
        largest = area(ordered[0])
        second = area(ordered[1]) if len(ordered) > 1 else 0
        face_luma = luminance[top:bottom, left:right]
        face_sat = saturation[top:bottom, left:right]
        dx = (left + right) / 2 - WIDTH / 2
        dy = (top + bottom) / 2 - HEIGHT / 2
        features.update(
            face_area_gap=(largest - second) / (WIDTH * HEIGHT),
            face_surround_detail_contrast=face_surround_detail_contrast(detail, ordered[0], ordered[1:]),
            dominant_face_area_share=largest / (WIDTH * HEIGHT),
            face_mean_luminance=float(face_luma.mean()),
            face_mean_saturation=float(face_sat.mean()),
            face_center_offset=math.hypot(dx, dy) / math.hypot(WIDTH / 2, HEIGHT / 2),
        )
    return features


def main():
    cv2.setNumThreads(2)
    detector = cv2.FaceDetectorYN.create(str(MODEL), "", (WIDTH, HEIGHT), 0.70, 0.30, 5000)
    rows = []
    with INPUT_CSV.open(newline="", encoding="utf-8") as handle:
        for film in csv.DictReader(handle):
            features = describe_poster(ROOT / film["poster_file"], detector)
            rows.append({"imdb_id": film["imdb_id"], **features})
    if not rows:
        raise RuntimeError("No poster features were computed")
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    detected = sum(row["face_count"] > 0 for row in rows)
    print(f"Computed features for {len(rows)} posters, including {detected} with detected faces.")


if __name__ == "__main__":
    main()
