import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from coin_vision import CoinDetection


ANSWER_FIELDS = ("n_10", "n_50", "n_100", "n_500", "count", "total_won")
DENOMINATIONS = (10, 50, 100, 500)


@dataclass(frozen=True)
class CoinResult:
    counts: dict[int, int]
    count: int
    total_won: int
    unclassified_count: int

    def answer_values(self) -> dict[str, int]:
        return {
            "n_10": self.counts[10],
            "n_50": self.counts[50],
            "n_100": self.counts[100],
            "n_500": self.counts[500],
            "count": self.count,
            "total_won": self.total_won,
        }

    def matches(self, answer: dict[str, int]) -> bool:
        return self.unclassified_count == 0 and self.answer_values() == answer


def summarize_detections(detections: list[CoinDetection]) -> CoinResult:
    counts = Counter(
        detection.denomination
        for detection in detections
        if detection.denomination in DENOMINATIONS
    )
    unclassified_count = sum(
        detection.denomination is None for detection in detections
    )
    return CoinResult(
        counts={denomination: counts[denomination] for denomination in DENOMINATIONS},
        count=len(detections),
        total_won=sum(
            denomination * counts[denomination] for denomination in DENOMINATIONS
        ),
        unclassified_count=unclassified_count,
    )


def read_coin_answers(path: Path) -> dict[str, dict[str, int]]:
    with path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None or not set(("file", *ANSWER_FIELDS)).issubset(
            reader.fieldnames
        ):
            raise ValueError("정답 CSV에 필요한 열이 없습니다.")

        answers: dict[str, dict[str, int]] = {}
        for row in reader:
            file_name = row["file"]
            if not file_name or file_name in answers:
                raise ValueError("정답 CSV에 파일명이 없거나 중복되었습니다.")
            try:
                answers[file_name] = {
                    field: int(row[field]) for field in ANSWER_FIELDS
                }
            except (TypeError, ValueError) as error:
                raise ValueError("정답 CSV에 숫자가 아닌 값이 있습니다.") from error

    if not answers:
        raise ValueError("정답 CSV에 예제 행이 없습니다.")
    return answers


def coin_example_paths(
    directory: Path, answers: dict[str, dict[str, int]]
) -> tuple[Path, ...]:
    file_names = sorted(answers)
    if any(Path(file_name).name != file_name for file_name in file_names):
        raise ValueError("정답 CSV에 잘못된 예제 파일 경로가 있습니다.")

    paths = tuple(directory / file_name for file_name in file_names)
    missing_files = [path.name for path in paths if not path.is_file()]
    if missing_files:
        raise FileNotFoundError(
            "정답 CSV에 등록된 예제 파일을 찾지 못했습니다: "
            + ", ".join(missing_files)
        )
    return paths
