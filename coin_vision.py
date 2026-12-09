from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class CoinDetection:
    x: int
    y: int
    radius: int
    denomination: int | None


def _normalize_glyph(glyph: np.ndarray) -> np.ndarray:
    height, width = glyph.shape
    scale = min(32 / width, 48 / height)
    resized = cv2.resize(
        glyph,
        (max(1, round(width * scale)), max(1, round(height * scale))),
        interpolation=cv2.INTER_NEAREST,
    )
    normalized = np.zeros((48, 32), dtype=np.uint8)
    top = (48 - resized.shape[0]) // 2
    left = (32 - resized.shape[1]) // 2
    normalized[top : top + resized.shape[0], left : left + resized.shape[1]] = resized
    return normalized


def _make_digit_templates() -> dict[str, list[np.ndarray]]:
    fonts = (
        cv2.FONT_HERSHEY_SIMPLEX,
        cv2.FONT_HERSHEY_DUPLEX,
        cv2.FONT_HERSHEY_COMPLEX,
        cv2.FONT_HERSHEY_TRIPLEX,
        cv2.FONT_HERSHEY_COMPLEX_SMALL,
    )
    templates: dict[str, list[np.ndarray]] = {"1": [], "5": []}

    for digit in templates:
        for font in fonts:
            for scale in (0.8, 1.0, 1.2, 1.4):
                for thickness in (2, 3, 4, 5):
                    canvas = np.zeros((100, 80), dtype=np.uint8)
                    cv2.putText(
                        canvas,
                        digit,
                        (8, 75),
                        font,
                        scale,
                        255,
                        thickness,
                        cv2.LINE_AA,
                    )
                    _, binary = cv2.threshold(canvas, 100, 255, cv2.THRESH_BINARY)
                    rows, columns = np.where(binary > 0)
                    glyph = binary[
                        rows.min() : rows.max() + 1,
                        columns.min() : columns.max() + 1,
                    ]
                    templates[digit].append(_normalize_glyph(glyph))

    return templates


_DIGIT_TEMPLATES = _make_digit_templates()


def _recognize_first_digit(glyph: np.ndarray) -> str | None:
    normalized = _normalize_glyph(glyph)
    scores = {
        digit: min(
            float(np.mean(cv2.absdiff(normalized, template)))
            for template in templates
        )
        for digit, templates in _DIGIT_TEMPLATES.items()
    }
    best_digit = min(scores, key=scores.get)
    other_digit = "5" if best_digit == "1" else "1"

    if scores[best_digit] > 80 or scores[other_digit] - scores[best_digit] < 20:
        return None
    return best_digit


def _read_silver_denomination(
    gray: np.ndarray, x: int, y: int, radius: int
) -> int | None:
    half_size = round(radius * 0.55)
    left = max(0, x - half_size)
    right = min(gray.shape[1], x + half_size)
    top = max(0, y - half_size)
    bottom = min(gray.shape[0], y + half_size)
    crop = gray[top:bottom, left:right]

    if crop.size == 0 or min(crop.shape) < 15:
        return None

    binary = cv2.adaptiveThreshold(
        crop,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        15,
        4,
    )
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary)
    character_components = sorted(
        (
            (int(stats[index, cv2.CC_STAT_LEFT]), index)
            for index in range(1, count)
            if radius * radius * 0.015 < stats[index, cv2.CC_STAT_AREA]
            and radius * 0.25 < stats[index, cv2.CC_STAT_HEIGHT] < radius * 0.65
        )
    )

    if len(character_components) == 2:
        return 50
    if len(character_components) != 3:
        return None

    first_label = character_components[0][1]
    glyph_top = stats[first_label, cv2.CC_STAT_TOP]
    glyph_left = stats[first_label, cv2.CC_STAT_LEFT]
    glyph_height = stats[first_label, cv2.CC_STAT_HEIGHT]
    glyph_width = stats[first_label, cv2.CC_STAT_WIDTH]
    glyph_labels = labels[
        glyph_top : glyph_top + glyph_height,
        glyph_left : glyph_left + glyph_width,
    ]
    glyph = np.where(glyph_labels == first_label, 255, 0).astype(np.uint8)
    first_digit = _recognize_first_digit(glyph)

    if first_digit == "1":
        return 100
    if first_digit == "5":
        return 500
    return None


def _classify_denomination(
    rgb: np.ndarray, hsv: np.ndarray, gray: np.ndarray, x: int, y: int, radius: int
) -> int | None:
    inner_radius = max(1, round(radius * 0.4))
    top = max(0, y - inner_radius)
    bottom = min(rgb.shape[0], y + inner_radius + 1)
    left = max(0, x - inner_radius)
    right = min(rgb.shape[1], x + inner_radius + 1)
    saturation = hsv[top:bottom, left:right, 1]
    y_grid, x_grid = np.ogrid[: saturation.shape[0], : saturation.shape[1]]
    disk = (x_grid - (x - left)) ** 2 + (y_grid - (y - top)) ** 2 <= inner_radius**2
    median_saturation = float(np.median(saturation[disk]))

    if median_saturation >= 70:
        return 10
    return _read_silver_denomination(gray, x, y, radius)


def detect_coins(image: Image.Image) -> list[CoinDetection]:
    rgb = np.asarray(image.convert("RGB"))
    original_height, original_width = rgb.shape[:2]
    resize_scale = max(1.0, max(original_width, original_height) / 1200)

    if resize_scale > 1:
        rgb = cv2.resize(
            rgb,
            (
                round(original_width / resize_scale),
                round(original_height / resize_scale),
            ),
            interpolation=cv2.INTER_AREA,
        )

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    normalized = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
    blurred = cv2.GaussianBlur(normalized, (9, 9), 2)
    minimum_dimension = min(rgb.shape[:2])
    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(25, round(minimum_dimension * 0.13)),
        param1=100,
        param2=28,
        minRadius=max(10, round(minimum_dimension * 0.07)),
        maxRadius=max(20, round(minimum_dimension * 0.15)),
    )

    if circles is None:
        return []

    detections = []
    for circle_x, circle_y, circle_radius in sorted(
        circles[0], key=lambda item: (item[1], item[0])
    ):
        x, y, radius = (int(round(value)) for value in (circle_x, circle_y, circle_radius))
        denomination = _classify_denomination(rgb, hsv, gray, x, y, radius)
        detections.append(
            CoinDetection(
                x=round(x * resize_scale),
                y=round(y * resize_scale),
                radius=round(radius * resize_scale),
                denomination=denomination,
            )
        )

    return detections


def draw_detections(
    image: Image.Image, detections: list[CoinDetection]
) -> Image.Image:
    annotated = np.array(image.convert("RGB"))

    for detection in detections:
        color = (40, 180, 40) if detection.denomination is not None else (230, 120, 20)
        cv2.circle(
            annotated,
            (detection.x, detection.y),
            detection.radius,
            color,
            3,
        )
        label = "?" if detection.denomination is None else str(detection.denomination)
        cv2.putText(
            annotated,
            label,
            (detection.x - detection.radius // 2, detection.y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            color,
            2,
            cv2.LINE_AA,
        )

    return Image.fromarray(annotated)
