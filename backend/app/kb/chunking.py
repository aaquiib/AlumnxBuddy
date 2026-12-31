"""Splits the Knowledge Base by heading.

Search runs on small chunks. The agent then reads the whole section a chunk came from,
so an answer is never cut in half.
"""

import re
from dataclasses import dataclass, field

MAX_CHUNK_CHARS = 700
TESTIMONIAL_TITLE = "Success stories"

# Everyday words the document does not use. They only help search find the section;
# the agent reads the section itself, so these are never treated as facts.
SEARCH_TERMS = {
    "3.1 AI FDE Accelerator": "Next cohort or batch start date, end date and course duration",
    "Curriculum, week by week": "Course syllabus, topics and skills taught",
}


@dataclass
class Section:
    id: int
    title: str  # "3. Our programs and curriculum > 3.1 AI FDE Accelerator"
    kind: str  # "fact" or "testimonial"
    content: str
    chunks: list[str] = field(default_factory=list)

    @property
    def search_texts(self) -> list[str]:
        """The chunks, plus the section's own title and any everyday words for it."""
        name = self.title.split(" > ")[-1]
        terms = [SEARCH_TERMS[name]] if name in SEARCH_TERMS else []
        return [name, *terms, *self.chunks]


def clean(text: str) -> str:
    """Removes markdown emphasis and repeated spaces."""
    text = text.replace("**", "").replace("\\|", "|")
    text = re.sub(r"(?<!\w)\*(?=\S)|(?<=\S)\*(?!\w)", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def table_rows(lines: list[str]) -> list[str]:
    """Turns each table row into a sentence that keeps its column names."""
    rows = [[clean(c) for c in re.split(r"(?<!\\)\|", ln.strip()[1:-1])] for ln in lines]
    rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
    header, body = rows[0], rows[1:]
    if not body:  # a single-row table is a call-out box
        return [" | ".join(c for c in header if c)]
    if len(header) == 2:  # label and value; the first row may itself be data
        return [f"{a}: {b}" if a and b else a or b for a, b in rows]
    return [
        "; ".join(f"{h}: {c}" if h else c for h, c in zip(header, row, strict=False) if c)
        for row in body
    ]


def split_chunks(content: str, kind: str) -> list[str]:
    chunks: list[str] = []
    current = ""
    for block in re.split(r"\n\s*\n", content):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        if lines[0].lstrip().startswith("|"):
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(table_rows(lines))
            continue
        text = clean(" ".join(lines))
        new_story = kind == "testimonial" and block.lstrip().startswith("**")
        if current and (new_story or len(current) + len(text) > MAX_CHUNK_CHARS):
            chunks.append(current)
            current = ""
        current = f"{current}\n{text}".strip()
    if current:
        chunks.append(current)
    return chunks


def load_sections(markdown: str) -> list[Section]:
    sections: list[Section] = []
    path: list[str] = []
    parts = re.split(r"^(#{1,3}) (.+)$", markdown, flags=re.MULTILINE)[1:]
    for marks, heading, body in zip(parts[::3], parts[1::3], parts[2::3], strict=True):
        path = [*path[: len(marks) - 1], clean(heading)]
        content = body.strip()
        if not content:
            continue
        kind = "testimonial" if path[-1].endswith(TESTIMONIAL_TITLE) else "fact"
        sections.append(
            Section(
                id=len(sections) + 1,
                title=" > ".join(path),
                kind=kind,
                content=content,
                chunks=split_chunks(content, kind),
            )
        )
    return sections
