from io import BytesIO

import pytest
from docx import Document

from app.resume import ResumeError, read_text, remove_contact_details


def test_contact_details_are_removed_but_dates_and_city_stay():
    text = remove_contact_details(
        "Asha Rao | asha@example.com | +91 98765 43210 | linkedin.com/in/asha\n"
        "Address: 12-3 Lake Road, Kondapur, Hyderabad 500084, India\n"
        "Backend Developer 2021 - 2024"
    )
    for private in ("asha@example.com", "98765", "linkedin.com", "Lake Road", "500084"):
        assert private not in text
    assert "Hyderabad, India" in text
    assert "2021 - 2024" in text


def test_word_resume_text_includes_tables():
    document = Document()
    document.add_paragraph("Python developer with three years of experience. " * 5)
    document.add_table(rows=1, cols=2).rows[0].cells[1].text = "FastAPI"
    file = BytesIO()
    document.save(file)
    assert "FastAPI" in read_text(file.getvalue())


@pytest.mark.parametrize("data", [b"plain text", b"%PDF-broken", b"PK broken"])
def test_unreadable_files_give_a_helpful_message(data):
    with pytest.raises(ResumeError):
        read_text(data)
