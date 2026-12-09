from dataclasses import dataclass
from itertools import permutations
from math import ceil

import cv2
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class DifferenceBox:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class DifferenceAnalysis:
    boxes: tuple[DifferenceBox, ...]
    warp_matrix: tuple[tuple[float, float, float], tuple[float, float, float]]


def detect_differences(
    image_a: Image.Image, image_b: Image.Image
) -> DifferenceAnalysis:
    rgb_a = np.asarray(image_a.convert("RGB"))
    rgb_b = np.asarray(image_b.convert("RGB"))
    if rgb_a.shape != rgb_b.shape:
        raise ValueError("두 이미지의 크기가 서로 다릅니다.")

    gray_a = cv2.cvtColor(rgb_a, cv2.COLOR_RGB2GRAY)
    gray_b = cv2.cvtColor(rgb_b, cv2.COLOR_RGB2GRAY)
    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-7)
    try:
        cv2.findTransformECC(
            gray_a,
            gray_b,
            warp,
            cv2.MOTION_EUCLIDEAN,
            criteria,
            None,
            5,
        )
    except cv2.error as error:
        raise ValueError("두 이미지의 정렬에 실패했습니다.") from error

    aligned_b = cv2.warpAffine(
        rgb_b,
        warp,
        (rgb_a.shape[1], rgb_a.shape[0]),
        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    pixel_difference = np.max(
        np.abs(rgb_a.astype(np.int16) - aligned_b.astype(np.int16)),
        axis=2,
    )
    changed_pixels = (pixel_difference > 20).astype(np.uint8)
    component_count, _, stats, _ = cv2.connectedComponentsWithStats(
        changed_pixels,
        connectivity=8,
    )
    boxes = tuple(
        sorted(
            (
                DifferenceBox(
                    x=int(stats[index, cv2.CC_STAT_LEFT]),
                    y=int(stats[index, cv2.CC_STAT_TOP]),
                    width=int(stats[index, cv2.CC_STAT_WIDTH]),
                    height=int(stats[index, cv2.CC_STAT_HEIGHT]),
                )
                for index in range(1, component_count)
                if stats[index, cv2.CC_STAT_AREA] >= 100
            ),
            key=lambda box: (box.y, box.x),
        )
    )

    return DifferenceAnalysis(
        boxes=boxes,
        warp_matrix=(
            tuple(float(value) for value in warp[0]),
            tuple(float(value) for value in warp[1]),
        ),
    )


def box_iou(first: DifferenceBox, second: DifferenceBox) -> float:
    intersection_left = max(first.x, second.x)
    intersection_top = max(first.y, second.y)
    intersection_right = min(first.x + first.width, second.x + second.width)
    intersection_bottom = min(first.y + first.height, second.y + second.height)
    intersection = max(0, intersection_right - intersection_left) * max(
        0, intersection_bottom - intersection_top
    )
    union = first.width * first.height + second.width * second.height - intersection
    return intersection / union if union else 0.0


def map_reference_point_to_b(
    point: tuple[int, int], analysis: DifferenceAnalysis
) -> tuple[int, int]:
    warp = np.asarray(analysis.warp_matrix, dtype=np.float64)
    x, y = point
    mapped_x = warp[0, 0] * x + warp[0, 1] * y + warp[0, 2]
    mapped_y = warp[1, 0] * x + warp[1, 1] * y + warp[1, 2]
    return round(mapped_x), round(mapped_y)


def map_b_point_to_reference(
    point: tuple[int, int], analysis: DifferenceAnalysis
) -> tuple[int, int]:
    warp = np.asarray(analysis.warp_matrix, dtype=np.float64)
    inverse = cv2.invertAffineTransform(warp)
    x, y = point
    mapped_x = inverse[0, 0] * x + inverse[0, 1] * y + inverse[0, 2]
    mapped_y = inverse[1, 0] * x + inverse[1, 1] * y + inverse[1, 2]
    return round(mapped_x), round(mapped_y)


def box_at_point(
    point: tuple[int, int], boxes: tuple[DifferenceBox, ...]
) -> int | None:
    x, y = point
    for index, box in enumerate(boxes):
        if box.x <= x < box.x + box.width and box.y <= y < box.y + box.height:
            return index
    return None


def seconds_remaining(
    started_at: float, now: float, duration_seconds: int = 300
) -> int:
    return max(0, ceil(started_at + duration_seconds - now))


def has_iou_matching(
    expected: tuple[DifferenceBox, ...],
    detected: tuple[DifferenceBox, ...],
    minimum_iou: float = 0.5,
) -> bool:
    if len(expected) != len(detected):
        return False
    return any(
        all(
            box_iou(expected_box, detected_box) >= minimum_iou
            for expected_box, detected_box in zip(expected, ordering)
        )
        for ordering in permutations(detected)
    )
