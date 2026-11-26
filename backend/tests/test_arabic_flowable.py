from reportlab.pdfbase import pdfmetrics

from app.clean_pdf import ArabicTextFlowable, CleanConfig, _register_fonts


def _arabic_font():
    return _register_fonts(CleanConfig())[0]


def test_arabic_flowable_preserves_lines_and_custom_leading():
    flowable = ArabicTextFlowable(
        "مرحبا\r\n \r\nبكم",
        _arabic_font(),
        12,
        leading=18,
    )

    assert flowable.wrap(300, 100) == (300, 54)
    assert len(flowable.lines) == 3
    assert flowable.height == 54


def test_empty_arabic_flowable_keeps_positive_height():
    flowable = ArabicTextFlowable("", _arabic_font(), 12, leading=18)

    flowable.wrap(300, 100)
    assert flowable.lines == [""]
    assert flowable.height == 18


def test_arabic_lines_wrap_to_actual_pdf_width():
    font_name = _arabic_font()
    flowable = ArabicTextFlowable(
        "الفصل الأول تراث المهدد لولا النيل لما كان هناك شيء",
        font_name,
        12,
        leading=18,
    )

    flowable.wrap(120, 500)

    assert len(flowable.lines) > 1
    assert all(
        pdfmetrics.stringWidth(
            flowable._shape(line),
            font_name,
            12,
        ) <= 120
        for line in flowable.lines
    )


def test_long_arabic_flowable_splits_across_frames():
    flowable = ArabicTextFlowable(
        "الفصل الأول تراث المهدد لولا النيل لما كان هناك شيء " * 4,
        _arabic_font(),
        12,
        leading=18,
    )

    flowable.wrap(120, 1000)
    parts = flowable.split(120, 36)

    assert len(parts) == 2
    assert parts[0].wrap(120, 36)[1] <= 36