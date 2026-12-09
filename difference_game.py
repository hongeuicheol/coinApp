import base64
from io import BytesIO
import time
from pathlib import Path
from typing import Any

import streamlit as st
from PIL import Image

from diff_vision import (
    DifferenceAnalysis,
    box_at_point,
    detect_differences,
    map_b_point_to_reference,
    seconds_remaining,
)


GAME_DURATION_SECONDS = 300
PAIR_NAMES = ("diff_01", "diff_02")
_STATE_PAIR = "difference_game_pair"
_STATE_STARTED_AT = "difference_game_started_at"
_STATE_STATUS = "difference_game_status"
_STATE_FOUND = "difference_game_found"
_STATE_FEEDBACK = "difference_game_feedback"

_CLICKABLE_IMAGE = st.components.v2.component(
    "difference_game_clickable_image",
    html='<img alt="차이 찾기 이미지">',
    css="""
        img {
            display: block;
            width: 100%;
            height: auto;
            cursor: crosshair;
        }
    """,
    js="""
        export default function(component) {
            const { data, parentElement, setTriggerValue } = component;
            const image = parentElement.querySelector('img');
            image.src = `data:image/png;base64,${data.image}`;
            image.alt = data.alt;
            image.onclick = (event) => {
                const bounds = image.getBoundingClientRect();
                if (bounds.width === 0 || bounds.height === 0) return;
                const x = Math.floor(
                    (event.clientX - bounds.left) * data.imageWidth / bounds.width
                );
                const y = Math.floor(
                    (event.clientY - bounds.top) * data.imageHeight / bounds.height
                );
                setTriggerValue('clicked', {
                    x: Math.max(0, Math.min(data.imageWidth - 1, x)),
                    y: Math.max(0, Math.min(data.imageHeight - 1, y))
                });
            };
        }
    """,
)


@st.cache_data(show_spinner=False)
def _load_pair(pair_name: str) -> tuple[bytes, bytes, int, int, DifferenceAnalysis]:
    if pair_name not in PAIR_NAMES:
        raise ValueError(f"지원하지 않는 그림 쌍입니다: {pair_name}")

    image_directory = Path(__file__).parent / "sample_images" / "diff"
    image_a_bytes = (image_directory / f"{pair_name}_a.png").read_bytes()
    image_b_bytes = (image_directory / f"{pair_name}_b.png").read_bytes()

    with Image.open(BytesIO(image_a_bytes)) as image_a, Image.open(
        BytesIO(image_b_bytes)
    ) as image_b:
        image_a.load()
        image_b.load()
        rgb_a = image_a.convert("RGB")
        rgb_b = image_b.convert("RGB")
        analysis = detect_differences(rgb_a, rgb_b)

    return image_a_bytes, image_b_bytes, rgb_a.width, rgb_a.height, analysis


def _show_image_pair(
    pair_name: str,
    image_a: bytes,
    image_b: bytes,
    width: int,
    height: int,
    analysis: DifferenceAnalysis,
    *,
    clickable: bool,
) -> list[tuple[str, dict[str, Any]]]:
    columns = st.columns(2)
    clicks: list[tuple[str, dict[str, Any]]] = []

    for column, side, image_data in (
        (columns[0], "a", image_a),
        (columns[1], "b", image_b),
    ):
        with column:
            st.caption(f"사진 {side.upper()}")
            if clickable:
                result = _CLICKABLE_IMAGE(
                    key=f"difference-image-{pair_name}-{side}",
                    data={
                        "image": base64.b64encode(image_data).decode("ascii"),
                        "imageWidth": width,
                        "imageHeight": height,
                        "alt": f"{pair_name} 사진 {side.upper()}",
                    },
                    on_clicked_change=lambda: None,
                )
                click = result.get("clicked")
                if isinstance(click, dict):
                    clicks.append((side, click))
            else:
                st.image(
                    image_data,
                    width="stretch",
                    caption=None,
                    alt=f"{pair_name} 사진 {side.upper()} — 차이 찾기",
                )

    return clicks


@st.fragment(run_every="1s")
def _render_round(
    pair_name: str,
    image_a: bytes,
    image_b: bytes,
    width: int,
    height: int,
    analysis: DifferenceAnalysis,
) -> None:
    status = st.session_state.get(_STATE_STATUS)
    if st.session_state.get(_STATE_PAIR) != pair_name:
        status = "idle"
    images_rendered = False

    if status == "running":
        started_at = st.session_state[_STATE_STARTED_AT]
        remaining = seconds_remaining(started_at, time.monotonic(), GAME_DURATION_SECONDS)
        timer_placeholder = st.empty()
        progress_placeholder = st.empty()
        progress_caption = st.empty()
        if remaining == 0:
            status = "expired"
            st.session_state[_STATE_STATUS] = status

        found = set(st.session_state.get(_STATE_FOUND, []))

        clicks = _show_image_pair(
            pair_name,
            image_a,
            image_b,
            width,
            height,
            analysis,
            clickable=status == "running",
        )
        images_rendered = True
        if status == "running":
            for side, click in clicks:
                x, y = click.get("x"), click.get("y")
                if not isinstance(x, int) or not isinstance(y, int):
                    st.session_state[_STATE_FEEDBACK] = (
                        "error",
                        "이미지 클릭 좌표를 읽지 못했습니다. 다시 클릭해 주세요.",
                    )
                    break

                point = (x, y)
                if side == "b":
                    point = map_b_point_to_reference(point, analysis)
                box_index = box_at_point(point, analysis.boxes)

                if box_index is None:
                    st.session_state[_STATE_FEEDBACK] = (
                        "error",
                        "아쉽지만 오답입니다. 다른 곳을 찾아보세요.",
                    )
                elif box_index in found:
                    st.session_state[_STATE_FEEDBACK] = (
                        "info",
                        "이미 찾은 차이입니다. 다른 곳을 찾아보세요.",
                    )
                else:
                    found.add(box_index)
                    st.session_state[_STATE_FOUND] = sorted(found)
                    if len(found) == len(analysis.boxes):
                        status = "completed"
                        st.session_state[_STATE_STATUS] = status
                        st.session_state[_STATE_FEEDBACK] = (
                            "success",
                            "모든 차이를 찾았습니다!",
                        )
                    else:
                        st.session_state[_STATE_FEEDBACK] = (
                            "success",
                            f"정답입니다! ({len(found)} / {len(analysis.boxes)})",
                        )
                break

        found = set(st.session_state.get(_STATE_FOUND, []))
        timer_placeholder.metric("남은 시간", f"{remaining}초")
        progress_placeholder.progress(len(found) / len(analysis.boxes))
        progress_caption.caption(f"찾은 차이: {len(found)} / {len(analysis.boxes)}")

    if status == "running":
        feedback = st.session_state.get(_STATE_FEEDBACK)
        if feedback is not None:
            level, message = feedback
            getattr(st, level)(message)
    elif status == "completed":
        st.success("모든 차이를 제한 시간 안에 찾았습니다.")
        if not images_rendered:
            _show_image_pair(
                pair_name, image_a, image_b, width, height, analysis, clickable=False
            )
    elif status == "expired":
        st.error("시간이 끝났습니다. 다시 시작해 도전할 수 있습니다.")
        if not images_rendered:
            _show_image_pair(
                pair_name, image_a, image_b, width, height, analysis, clickable=False
            )
    else:
        st.info("사진 두 장을 비교해 다른 곳을 클릭하세요.")
        if not images_rendered:
            _show_image_pair(
                pair_name, image_a, image_b, width, height, analysis, clickable=False
            )


def render_difference_game() -> None:
    st.subheader("틀린 그림 찾기")
    st.write("사진 두 장의 다른 곳을 5분 안에 찾아 클릭하세요. 두 사진 모두 클릭할 수 있습니다.")

    selected_pair = st.selectbox(
        "그림 쌍",
        PAIR_NAMES,
        format_func=lambda pair: f"예제 {pair[-2:]}",
        disabled=(
            st.session_state.get(_STATE_STATUS) == "running"
            and st.session_state.get(_STATE_PAIR) in PAIR_NAMES
        ),
    )
    try:
        image_a, image_b, width, height, analysis = _load_pair(selected_pair)
    except (OSError, ValueError) as error:
        st.error(f"예제 이미지를 준비하지 못했습니다: {error}")
        return

    if not analysis.boxes:
        st.error("차이 위치를 찾지 못했습니다. 이 예제는 시작할 수 없습니다.")
        return

    current_status = (
        st.session_state.get(_STATE_STATUS)
        if st.session_state.get(_STATE_PAIR) == selected_pair
        else "idle"
    )
    start_label = (
        "다시 시작" if current_status != "idle" else "게임 시작 (300초)"
    )
    if st.button(
        start_label,
        key="difference-game-start",
        disabled=current_status == "running",
    ):
        st.session_state[_STATE_PAIR] = selected_pair
        st.session_state[_STATE_STARTED_AT] = time.monotonic()
        st.session_state[_STATE_STATUS] = "running"
        st.session_state[_STATE_FOUND] = []
        st.session_state[_STATE_FEEDBACK] = None

    _render_round(
        selected_pair,
        image_a,
        image_b,
        width,
        height,
        analysis,
    )
