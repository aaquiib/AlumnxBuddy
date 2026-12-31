from app.config import ROOT
from app.kb.chunking import SEARCH_TERMS, load_sections

SECTIONS = load_sections((ROOT / "backend/data/knowledge_base.md").read_text(encoding="utf-8"))
CHUNKS = [c for s in SECTIONS for c in s.chunks]


def test_fee_keeps_its_plan_name():
    fee = next(c for c in CHUNKS if "₹25,000" in c and "Fee" in c)
    assert "Placement Support" in fee
    assert "₹20,060" not in fee


def test_plan_comparison_keeps_column_names():
    row = next(c for c in CHUNKS if c.startswith("Placement training and mock interviews;"))
    assert "Standard (₹20,060 incl. GST): No" in row
    assert "With Placement Support (₹25,000 incl. GST): Yes" in row


def test_contact_details_are_searchable():
    assert "Email: support@alumnx.com" in CHUNKS


def test_only_success_stories_are_testimonials():
    stories = [s for s in SECTIONS if s.kind == "testimonial"]
    assert [s.title.split(" > ")[-1] for s in stories] == ["5.6 Success stories"]
    vamsi = next(c for c in stories[0].chunks if "Vamsi" in c)
    assert "5-week" in vamsi and "Vishal" not in vamsi


def test_section_titles_show_their_parents():
    assert any(
        s.title == "3. Our programs and curriculum > 3.1 AI FDE Accelerator > The two plans"
        for s in SECTIONS
    )


def test_every_search_term_belongs_to_a_real_section():
    names = {s.title.split(" > ")[-1] for s in SECTIONS}
    assert set(SEARCH_TERMS) <= names


def test_no_markdown_left_in_chunks():
    assert not [c for c in CHUNKS if "**" in c or "| :-" in c]
