from io import BytesIO

import pytest
from docx import Document

from app.resume import (
    ExtractedProfile,
    ResumeError,
    ShownSkill,
    proven_skills,
    read_text,
    remove_contact_details,
)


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


def test_project_skills_need_proof_from_the_resume():
    resume = "Skills: Python, Docker. Built a chatbot that answers from\n policy documents."
    found = ExtractedProfile(
        is_resume=True,
        skills=["Python", "Docker"],
        shown_skills=[
            ShownSkill(skill="RAG", evidence="Built a chatbot that answers from policy documents"),
            ShownSkill(skill="Kubernetes", evidence="Deployed services on Kubernetes"),
            ShownSkill(skill="Python", evidence="Built a chatbot that answers from"),
            ShownSkill(skill="Leadership", evidence="Built"),
        ],
        years_experience=2,
        target_roles=[],
        qualifications=[],
        city="",
        country="",
        summary="",
    )
    assert proven_skills(found, resume) == ["RAG"]
