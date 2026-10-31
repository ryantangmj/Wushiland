import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from concept import _mock_writer, check_image_prompt  # noqa: E402

CLEAN = _mock_writer({"style": "hq_zen", "format": "portrait"}, hot=True)["image_prompt"]


def test_clean_template_prompt_is_accepted():
    assert check_image_prompt(CLEAN) == []


def test_all_styles_and_formats_of_the_mock_template_are_clean():
    for style in ("hq_zen", "local_bold", "dark_premium"):
        for fmt in ("portrait", "landscape", "square"):
            assert check_image_prompt(_mock_writer({"style": style, "format": fmt}, hot=False)["image_prompt"]) == []


def test_flags_prices_percent_dates_and_text_instructions():
    for bad in ("A cup with a '$1 OFF' badge", "a banner: 50% off", "poster for Nov 16", "dated 12/01/2025",
                "a cup for this Friday", "headline reading SALE", "text that says Hello", "BOGO sign",
                "a sticker saying \"Free\"", "a 2026 calendar"):
        assert check_image_prompt(CLEAN + "\n" + bad), bad
