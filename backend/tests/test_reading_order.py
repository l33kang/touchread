from app.reading_order import reorder_blocks, split_line


def _word(text: str, x1: int, x2: int) -> dict:
    return {
        "id": text,
        "text": text,
        "bbox": [x1, 0, x2, 10],
        "conf": 100.0,
        "corrected": False,
    }


def test_reorder_blocks_sorts_arabic_words_right_to_left():
    words = [_word("left", 0, 10), _word("right", 20, 30)]
    blocks = [
        {
            "id": "b1",
            "type": "text",
            "bbox": [0, 0, 30, 10],
            "paragraphs": [
                {
                    "id": "p1",
                    "lines": [
                        {
                            "id": "l1",
                            "bbox": [0, 0, 30, 10],
                            "words": words,
                        }
                    ],
                }
            ],
        }
    ]

    reordered = reorder_blocks(blocks, language="ara")

    ordered_words = reordered[0]["paragraphs"][0]["lines"][0]["words"]
    assert [word["text"] for word in ordered_words] == ["right", "left"]


def test_split_line_preserves_arabic_word_gaps():
    line = {
        "bbox": [0, 0, 110, 10],
        "words": [_word("left", 0, 10), _word("right", 100, 110)],
    }

    segments = split_line(line, h=10, language="ara")

    assert [segment["words"][0]["text"] for segment in segments] == [
        "right",
        "left",
    ]


def test_reorder_blocks_sorts_arabic_lines_right_to_left():
    blocks = [
        {
            "id": f"b{index}",
            "type": "text",
            "bbox": word["bbox"],
            "paragraphs": [
                {
                    "id": f"p{index}",
                    "lines": [
                        {
                            "id": f"l{index}",
                            "bbox": word["bbox"],
                            "words": [word],
                        }
                    ],
                }
            ],
        }
        for index, word in enumerate(
            [_word("left", 0, 10), _word("right", 20, 30)],
            start=1,
        )
    ]

    reordered = reorder_blocks(blocks, language="ara")
    ordered_words = [
        word["text"]
        for block in reordered
        for paragraph in block["paragraphs"]
        for line in paragraph["lines"]
        for word in line["words"]
    ]

    assert ordered_words == ["right", "left"]