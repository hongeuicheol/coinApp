import csv
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, UnidentifiedImageError
import streamlit as st

from coin_vision import detect_coins, draw_detections
from coin_results import coin_example_paths, read_coin_answers, summarize_detections
from difference_game import render_difference_game

st.set_page_config(page_title="동전 사진 판독", page_icon="🪙")

st.title("한국 동전 세기")
st.write("사진 속 10원·50원·100원·500원 동전의 개수와 합계를 확인합니다.")


def decode_image(image_bytes: bytes) -> Image.Image:
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            if image.format not in {"PNG", "JPEG"}:
                raise ValueError("PNG 또는 JPG 이미지 파일만 사용할 수 있습니다.")
            image.load()
            return image.convert("RGB")
    except UnidentifiedImageError as error:
        raise ValueError("이미지 파일을 읽을 수 없습니다. 파일 내용과 형식을 확인해 주세요.") from error
    except OSError as error:
        raise ValueError("이미지 내용이 손상되어 읽을 수 없습니다.") from error


coin_tab, game_tab = st.tabs(["동전 세기", "틀린 그림 찾기"])

with coin_tab:
    browser_url = st.context.url
    browser_host = urlsplit(browser_url).hostname if browser_url is not None else None
    local_photo_inputs_enabled = browser_host in {"localhost", "127.0.0.1", "::1"}

    if local_photo_inputs_enabled:
        input_mode = st.radio(
            "이미지 입력 방법",
            ["예제 선택", "파일 업로드", "카메라 촬영"],
            horizontal=True,
        )
    else:
        input_mode = "예제 선택"
        st.info(
            "외부 접속에서는 개인정보 보호를 위해 예제 사진만 사용할 수 있습니다. "
            "파일 업로드와 카메라 입력은 비활성화되어 있습니다."
        )

    image_bytes: bytes | None = None
    selected_example: Path | None = None

    if input_mode == "예제 선택":
        example_directory = Path(__file__).parent / "sample_images" / "coins"
        answer_path = example_directory / "answers.csv"
        answers: dict[str, dict[str, int]] | None = None
        try:
            answers = read_coin_answers(answer_path)
            example_files = coin_example_paths(example_directory, answers)
        except (OSError, ValueError, csv.Error) as error:
            st.error(f"동전 예제 정답표를 읽지 못했습니다: {error}")
        else:
            selected_example = st.selectbox(
                "동전 예제",
                example_files,
                format_func=lambda path: path.name,
            )
            try:
                image_bytes = selected_example.read_bytes()
            except OSError:
                st.error("선택한 예제 이미지를 읽지 못했습니다.")
    elif input_mode == "파일 업로드":
        uploaded_file = st.file_uploader(
            "동전 사진 선택",
            type=["png", "jpg", "jpeg"],
        )
        if uploaded_file is not None:
            image_bytes = uploaded_file.getvalue()
    else:
        camera_image = st.camera_input("동전 사진 촬영")
        if camera_image is not None:
            image_bytes = camera_image.getvalue()

    if image_bytes is None:
        if input_mode == "파일 업로드":
            st.info("PNG 또는 JPG 사진을 선택해 주세요.")
        elif input_mode == "카메라 촬영":
            st.info("카메라로 동전 사진을 촬영해 주세요.")
    else:
        try:
            preview = decode_image(image_bytes)
        except ValueError as error:
            st.error(str(error))
        else:
            detections = detect_coins(preview)
            if not detections:
                st.warning("동전 원형 후보를 찾지 못했습니다. 동전 테두리가 선명하게 보이도록 촬영해 주세요.")
            else:
                annotated = draw_detections(preview, detections)
                st.image(
                    annotated,
                    caption="검출된 동전 후보 — 원 안의 숫자는 임시 분류 결과입니다.",
                    alt="동전 위치와 분류된 액면을 원과 숫자로 표시한 사진",
                    width="stretch",
                )
                result = summarize_detections(detections)
                metrics = st.columns(6)
                for column, denomination in zip(metrics[:4], (10, 50, 100, 500)):
                    column.metric(f"{denomination}원", result.counts[denomination])
                metrics[4].metric("전체 동전", result.count)
                total_label = (
                    f"{result.total_won:,}원"
                    if result.unclassified_count == 0
                    else "확인 필요"
                )
                metrics[5].metric("합계 금액", total_label)

                if result.unclassified_count:
                    st.warning(
                        f"{result.unclassified_count}개 동전의 액면을 판별하지 못해 합계를 확정할 수 없습니다. "
                        f"판별된 동전의 부분 합계는 {result.total_won:,}원입니다."
                    )

                if selected_example is not None:
                    if answers is not None:
                        answer = answers.get(selected_example.name)
                        if answer is None:
                            st.error("선택한 예제의 정답을 CSV에서 찾지 못했습니다.")
                        elif result.matches(answer):
                            st.success("정답 CSV와 일치합니다.")
                        else:
                            st.error(
                                f"정답 CSV와 불일치합니다. 기대값: {answer}; "
                                f"실제값: {result.answer_values()}"
                            )

with game_tab:
    render_difference_game()
