import numpy as np
from PIL import Image, ImageDraw

from app.clean_pdf import Element, _anchor_figures, build_elements


def _save_test_page(path, include_internal_photo):
    rng = np.random.default_rng(42)
    if include_internal_photo:
        page = np.full((800, 600, 3), 255, dtype=np.uint8)
        page[220:560, 160:440] = rng.integers(
            40,
            220,
            size=(340, 280, 3),
            dtype=np.uint8,
        )
    else:
        page = rng.integers(0, 255, size=(800, 600, 3), dtype=np.uint8)
    Image.fromarray(page).save(path)


def test_build_elements_detects_internal_photo_not_full_page_scan(tmp_path):
    photo_page = tmp_path / "photo.png"
    _save_test_page(photo_page, include_internal_photo=True)

    result = build_elements({
        "pages": [{
            "page": 1,
            "width": 600,
            "height": 800,
            "image_path": str(photo_page),
            "blocks": [],
        }],
    })

    figures = [element for element in result.elements if element.kind == "figure"]
    assert len(figures) == 1
    bbox = figures[0].geom["bbox"]
    assert bbox[0] <= 160 and 160 - bbox[0] <= 8
    assert bbox[1] <= 220 and 220 - bbox[1] <= 8
    assert bbox[2] >= 440 and bbox[2] - 440 <= 8
    assert bbox[3] >= 560 and bbox[3] - 560 <= 8

    full_page_scan = tmp_path / "full-page.png"
    _save_test_page(full_page_scan, include_internal_photo=False)
    result = build_elements({
        "pages": [{
            "page": 1,
            "width": 600,
            "height": 800,
            "image_path": str(full_page_scan),
            "blocks": [],
        }],
    })

    assert not [element for element in result.elements if element.kind == "figure"]


def test_build_elements_does_not_detect_grid_table_as_figure(tmp_path):
    page_path = tmp_path / "table.png"
    page = Image.new("RGB", (600, 800), "white")
    draw = ImageDraw.Draw(page)
    for y in range(250, 451, 50):
        draw.line((80, y, 520, y), fill="black", width=4)
    for x in range(80, 521, 110):
        draw.line((x, 250, x, 450), fill="black", width=4)
    page.save(page_path)

    result = build_elements({
        "pages": [{
            "page": 1,
            "width": 600,
            "height": 800,
            "image_path": str(page_path),
            "blocks": [],
        }],
    })

    assert not [element for element in result.elements if element.kind == "figure"]


def test_figure_is_anchored_after_nearest_preceding_source_text():
    first = Element(
        "paragraph",
        "First paragraph",
        1,
        geom={"page": 1, "bbox": [40, 100, 500, 140]},
    )
    preceding = Element(
        "paragraph",
        "Text before figure",
        1,
        geom={"page": 1, "bbox": [40, 220, 500, 260]},
    )
    following = Element(
        "paragraph",
        "Text after figure",
        1,
        geom={"page": 1, "bbox": [40, 420, 500, 460]},
    )
    figure = Element(
        "figure",
        "[Figure]",
        1,
        geom={"page": 1, "bbox": [100, 300, 400, 400]},
    )

    ordered = _anchor_figures([first, preceding, following, figure])

    assert ordered == [first, preceding, figure, following]