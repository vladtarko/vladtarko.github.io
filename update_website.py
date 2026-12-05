#!/usr/bin/env python3
"""Regenerate the CV-driven sections of the static website.

Usage:
    python3 update_website.py
    python3 update_website.py --check
    python3 update_website.py --copy-pdf

Only generated HTML files are edited. CV.md, about.md, collab.md, books-md/,
and my-pubs.bib are read-only inputs. Curated links and newer abstracts live
in publications.json.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import date
from string import Template
from pathlib import Path
from typing import Iterable


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"

CATEGORY_TYPES = {
    "Books (author)": "book",
    "Books (editor)": "book",
    "Working papers": "working",
    "Peer-reviewed journal articles": "article",
    "Book chapters": "chapter",
    "Peer-reviewed reports": "report",
    "Book reviews": "review",
    "Writings for Popular Audiences": "popular",
}

CATEGORY_LABELS = {
    "Books (author)": "Books (Author)",
    "Books (editor)": "Books (Editor)",
    "Working papers": "Working Papers",
    "Peer-reviewed journal articles": "Peer-Reviewed Journal Articles",
    "Book chapters": "Book Chapters",
    "Peer-reviewed reports": "Peer-Reviewed Reports",
    "Book reviews": "Book Reviews",
    "Writings for Popular Audiences": "Writings for Popular Audiences",
}

EXCLUDED_CATEGORIES = {"Working papers"}

BIB_TITLE_ALIASES = {
    "Understanding Post-Communist Transitions":
        "Understanding Post-Communist Transitions: The Relevance of Austrian Economics",
    "Escape from Europe: A Calculus of Consent Model of the Origins of Liberal Institutions in North American Colonies":
        "Escape from Europe: A Calculus of Consent Model of the Origins of Liberal Institutions in the North American Colonies",
    "Polycentric Financial Governance: A Theory of Financial Resilience":
        "A Theory of Financial Resilience",
}

ACCENTS = {
    "'": {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú", "y": "ý",
          "A": "Á", "E": "É", "I": "Í", "O": "Ó", "U": "Ú", "c": "ć"},
    "`": {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù",
          "A": "À", "E": "È", "I": "Ì", "O": "Ò", "U": "Ù"},
    '"': {"a": "ä", "e": "ë", "i": "ï", "o": "ö", "u": "ü", "y": "ÿ",
          "A": "Ä", "E": "Ë", "I": "Ï", "O": "Ö", "U": "Ü"},
    "^": {"a": "â", "e": "ê", "i": "î", "o": "ô", "u": "û",
          "A": "Â", "E": "Ê", "I": "Î", "O": "Ô", "U": "Û"},
    "~": {"a": "ã", "n": "ñ", "o": "õ", "A": "Ã", "N": "Ñ", "O": "Õ"},
    "c": {"c": "ç", "C": "Ç"},
}


@dataclass
class Publication:
    category: str
    kind: str
    citation: str
    title: str
    remainder: str
    year: str
    metadata: dict = field(default_factory=dict)
    bib_entry: dict = field(default_factory=dict)

    @property
    def abstract(self) -> str:
        if self.metadata.get("abstract"):
            return clean_space(self.metadata["abstract"])
        if self.bib_entry.get("abstract"):
            return clean_bib_text(self.bib_entry["abstract"])
        return ""

    @property
    def links(self) -> list[tuple[str, str]]:
        links: list[tuple[str, str]] = []
        if self.metadata.get("book_page"):
            links.append(("Book page", self.metadata["book_page"]))
        official = self.metadata.get("official")
        if not official and self.bib_entry.get("doi"):
            official = "https://doi.org/" + self.bib_entry["doi"].strip()
        if official:
            default_label = "Publisher" if self.kind in {"book", "chapter"} else "Journal"
            if self.kind == "report":
                default_label = "Report"
            elif self.kind == "review":
                default_label = "Review"
            links.append((self.metadata.get("official_label", default_label), official))
        if self.metadata.get("ssrn"):
            links.append(("SSRN", self.metadata["ssrn"]))
        if self.metadata.get("free"):
            links.append((self.metadata.get("free_label", "Free version"), self.metadata["free"]))
        if self.metadata.get("amazon"):
            links.append(("Amazon", self.metadata["amazon"]))
        # Preserve order while avoiding duplicate URLs.
        seen: set[str] = set()
        unique: list[tuple[str, str]] = []
        for label, url in links:
            if url not in seen:
                seen.add(url)
                unique.append((label, url))
        return unique


def clean_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def clean_bib_text(value: str) -> str:
    """Convert the small LaTeX subset used by Zotero exports to plain text."""
    value = value.strip()
    value = value.replace(r"\&", "&").replace(r"\%", "%").replace(r"\$", "$")

    def accent_replace(match: re.Match) -> str:
        command, letter = match.group(1), match.group(2)
        return ACCENTS.get(command, {}).get(letter, letter)

    value = re.sub(r"\\(['`\"^~c])\{?([A-Za-z])\}?", accent_replace, value)
    value = re.sub(r"\\(?:textit|emph|textrm|textbf|shorttitle)\s*\{([^{}]*)\}", r"\1", value)
    value = re.sub(r"\\[A-Za-z]+\*?(?:\s*\[[^]]*\])?", "", value)
    value = value.replace("``", "“").replace("''", "”")
    value = value.replace("---", "—").replace("--", "–")
    value = value.replace("{", "").replace("}", "")
    value = value.replace("~", " ")
    return clean_space(value)


def normalize_title(value: str) -> str:
    import unicodedata

    value = clean_bib_text(value)
    value = html_lib.unescape(value)
    value = value.replace("_", "").replace("*", "")
    value = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in value if char.isalnum() and not unicodedata.combining(char))


def inline_markdown(value: str) -> str:
    """Render the CV's inline Markdown without allowing raw HTML injection."""
    value = value.strip()
    escaped_star = "\x00CVSTAR\x00"
    escaped_underscore = "\x00CVUNDERSCORE\x00"
    placeholders = {
        "\\*": escaped_star,
        "\\_": escaped_underscore,
    }
    for source, token in placeholders.items():
        value = value.replace(source, token)
    value = value.replace(r"\&", "&").replace(r"\%", "%").replace(r"\$", "$")
    value = re.sub(r"\\(?:huge|Large|large|normalsize)\s*", "", value)

    links: list[str] = []

    def link_token() -> str:
        return f"\x00CVLINK{len(links) - 1}\x00"

    def stash_link(match: re.Match) -> str:
        target = match.group(1)
        if target.startswith(("http://", "https://")):
            url = html_lib.escape(target, quote=True)
            label = html_lib.escape(target)
            links.append(f'<a href="{url}" target="_blank" rel="noopener">{label}</a>')
        else:
            address = html_lib.escape(target, quote=True)
            links.append(f'<a href="mailto:{address}">{html_lib.escape(target)}</a>')
        return link_token()

    value = re.sub(r"<([^ >]+)>", stash_link, value)

    def markdown_image(match: re.Match) -> str:
        alt, target = match.group(1), match.group(2).strip()
        if not target:
            return ""
        src = html_lib.escape(target, quote=True)
        alt_text = html_lib.escape(alt, quote=True)
        links.append(f'<img src="{src}" alt="{alt_text}" loading="lazy">')
        return link_token()

    value = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)", markdown_image, value)

    def markdown_link(match: re.Match) -> str:
        label, target = match.group(1), match.group(2)
        links.append(
            f'<a href="{html_lib.escape(target, quote=True)}" target="_blank" '
            f'rel="noopener">{html_lib.escape(label)}</a>'
        )
        return link_token()

    value = re.sub(r"\[([^]]+)\]\((https?://[^)]+)\)", markdown_link, value)
    value = html_lib.escape(value, quote=False)
    value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(r"_(?!\s)(.+?)(?<!\s)_", r"<em>\1</em>", value)
    value = value.replace("---", "—").replace("--", "–")
    value = value.replace(escaped_star, "*")
    value = value.replace(escaped_underscore, "_")
    for index, link in enumerate(links):
        value = value.replace(f"\x00CVLINK{index}\x00", link)
    return value


def remove_commented_blocks(markdown: str) -> str:
    markdown = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", markdown, count=1, flags=re.S)
    return re.sub(r"<!--.*?-->", "", markdown, flags=re.S)


def get_section(markdown: str, heading: str, level: int = 1) -> str:
    lines = markdown.splitlines()
    wanted = "#" * level + " " + heading
    start = None
    for index, line in enumerate(lines):
        if line.strip() == wanted:
            start = index + 1
            break
    if start is None:
        raise ValueError(f"Section not found: {wanted}")
    end = len(lines)
    for index in range(start, len(lines)):
        match = re.match(r"^(#+)\s+", lines[index])
        if match and len(match.group(1)) <= level:
            end = index
            break
    return "\n".join(lines[start:end]).strip()


def split_subsections(body: str, level: int = 2) -> list[tuple[str, str]]:
    lines = body.splitlines()
    headings: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(#+)\s+(.+?)\s*$", line)
        if match and len(match.group(1)) == level:
            headings.append((index, match.group(2)))
    result: list[tuple[str, str]] = []
    for position, (start, title) in enumerate(headings):
        end = len(lines)
        for index in range(start + 1, len(lines)):
            match = re.match(r"^(#+)\s+", lines[index])
            if match and len(match.group(1)) <= level:
                end = index
                break
        result.append((title, "\n".join(lines[start + 1:end]).strip()))
    return result


def paragraph_entries(body: str, split_quote_lines: bool = False) -> list[str]:
    entries: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if not current:
            return
        cleaned = []
        for line in current:
            line = line.rstrip()
            if line.endswith("\\"):
                line = line[:-1].rstrip()
            cleaned.append(line)
        text = clean_space(" ".join(cleaned))
        if text:
            entries.append(text)
        current.clear()

    for line in body.splitlines():
        if not line.strip():
            flush()
            continue
        # Two talks in the source occasionally have no blank line between them.
        if split_quote_lines and len(current) == 1 and line.lstrip().startswith('"'):
            flush()
        current.append(line)
    flush()
    return entries


def split_publication_title(citation: str) -> tuple[str, str]:
    if citation.startswith('"'):
        closing = citation.find('"', 1)
        if closing > 0:
            title = citation[1:closing]
            remainder = citation[closing + 1:].strip()
            return title, remainder.lstrip(", ").strip()
    if citation.startswith("_"):
        closing = citation.find("_", 1)
        if closing > 0:
            title = citation[1:closing]
            remainder = citation[closing + 1:].strip()
            return title, remainder.lstrip(", ").strip()
    return citation, ""


def publication_year(citation: str, kind: str) -> str:
    match = re.search(r"\(((?:19|20)\d{2})\)", citation)
    if match:
        return match.group(1)
    if kind == "working":
        if "R&R" in citation:
            return "R&R"
        if "under review" in citation.casefold():
            return "Under review"
        return "Working"
    match = re.search(r",\s*((?:19|20)\d{2})\b", citation)
    if match:
        return match.group(1)
    if "under contract" in citation.casefold():
        return "Forthcoming"
    return ""


def parse_bib_entries(path: Path) -> list[dict]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    entries: list[dict] = []
    starts = list(re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text))
    for start in starts:
        depth = 1
        index = start.end()
        while index < len(text) and depth:
            char = text[index]
            if char == "{" and (index == 0 or text[index - 1] != "\\"):
                depth += 1
            elif char == "}" and (index == 0 or text[index - 1] != "\\"):
                depth -= 1
            index += 1
        if depth:
            continue
        body = text[start.end():index - 1]
        field_matches = list(re.finditer(r"(?m)^\s*(\w+)\s*=\s*", body))
        fields: dict = {"entry_type": start.group(1), "key": start.group(2)}
        for position, field_match in enumerate(field_matches):
            end = field_matches[position + 1].start() if position + 1 < len(field_matches) else len(body)
            value = body[field_match.end():end].strip()
            value = re.sub(r",\s*$", "", value).strip()
            if len(value) >= 2 and value[0] == "{" and value[-1] == "}":
                value = value[1:-1]
            elif len(value) >= 2 and value[0] == '"' and value[-1] == '"':
                value = value[1:-1]
            fields[field_match.group(1).casefold()] = value
        if "tarko" in (fields.get("author", "") + fields.get("editor", "")).casefold():
            entries.append(fields)
    return entries


def choose_bib_entry(title: str, bib_entries: list[dict]) -> dict:
    candidates = [title]
    if title in BIB_TITLE_ALIASES:
        candidates.append(BIB_TITLE_ALIASES[title])
    normalized = [normalize_title(candidate) for candidate in candidates]
    matches = [entry for entry in bib_entries if normalize_title(entry.get("title", "")) in normalized]
    if not matches:
        return {}
    return max(matches, key=lambda entry: (bool(entry.get("abstract")), bool(entry.get("doi"))))


def load_metadata(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["publications"]


def load_popular_writings(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("popular_writings", [])


def choose_metadata(title: str, kind: str, metadata: list[dict]) -> dict:
    normalized = normalize_title(title)
    exact = [item for item in metadata if normalize_title(item["title"]) == normalized]
    if exact:
        return exact[0]
    if kind == "review":
        substring = [item for item in metadata if normalize_title(item["title"]) in normalized]
        if substring:
            return max(substring, key=lambda item: len(normalize_title(item["title"])))
    return {}


def parse_publications(
    markdown: str,
    metadata: list[dict],
    bib_entries: list[dict],
    popular_writings: list[dict] | None = None,
) -> list[Publication]:
    body = get_section(markdown, "Publications")
    publications: list[Publication] = []
    for category, content in split_subsections(body):
        if category not in CATEGORY_TYPES or category in EXCLUDED_CATEGORIES:
            continue
        kind = CATEGORY_TYPES[category]
        for citation in paragraph_entries(content):
            title, remainder = split_publication_title(citation)
            publications.append(Publication(
                category=category,
                kind=kind,
                citation=citation,
                title=title,
                remainder=remainder,
                year=publication_year(citation, kind),
                metadata=choose_metadata(title, kind, metadata),
                bib_entry=choose_bib_entry(title, bib_entries),
            ))

    # Popular-audience articles are curated separately so the source CV does not
    # need to duplicate an externally maintained author archive. If the CV also
    # lists an item, enrich it rather than adding a duplicate.
    curated_popular = popular_writings or []
    by_title = {normalize_title(item["title"]): item for item in curated_popular}
    for publication in publications:
        if publication.kind != "popular":
            continue
        item = by_title.get(normalize_title(publication.title))
        if item:
            publication.metadata = {
                "official": item["url"],
                "official_label": item.get("link_label", item["outlet"]),
            }
            # Keep full URLs in the CV, but avoid repeating them beside the
            # website's compact outlet button.
            publication.remainder = re.sub(
                r"\s*Available at:\s*<https?://[^>]+>\.?", "",
                publication.remainder,
            ).strip()

    existing = {normalize_title(publication.title) for publication in publications}
    for item in curated_popular:
        normalized = normalize_title(item["title"])
        if normalized in existing:
            continue
        remainder = f"_{item['outlet']}_, {item['date']}."
        if item.get("subtitle"):
            remainder += " " + item["subtitle"]
        publications.append(Publication(
            category="Writings for Popular Audiences",
            kind="popular",
            citation=f'"{item["title"]}" ({item["year"]}) _{item["outlet"]}_.',
            title=item["title"],
            remainder=remainder,
            year=item["year"],
            metadata={
                "official": item["url"],
                "official_label": item.get("link_label", item["outlet"]),
            },
        ))
        existing.add(normalized)
    return publications


def strip_leading_year(remainder: str) -> str:
    return re.sub(r"^\(\s*(?:19|20)\d{2}\s*\)\s*,?\s*", "", remainder)


def render_publication(publication: Publication) -> str:
    lines = [
        f'                <div class="pub-item" data-type="{publication.kind}">',
        f'                    <div class="pub-year">{html_lib.escape(publication.year)}</div>',
        '                    <div class="pub-content">',
        f'                        <p class="pub-title">{inline_markdown(publication.title)}</p>',
    ]
    remainder = publication.remainder
    if publication.kind in {"report", "review", "popular"}:
        remainder = strip_leading_year(remainder)
    if remainder:
        lines.append(f'                        <p class="pub-details">{inline_markdown(remainder)}</p>')
    links = publication.links
    if links:
        lines.append('                        <div class="pub-links">')
        for label, url in links:
            external = ' target="_blank" rel="noopener"' if url.startswith(("http://", "https://")) else ""
            lines.append(
                f'                            <a class="pub-link" href="{html_lib.escape(url, quote=True)}"{external}>'
                f'{html_lib.escape(label)}</a>'
            )
        lines.append('                        </div>')
    if publication.abstract:
        lines.extend([
            '                        <details class="pub-abstract">',
            '                            <summary>Abstract</summary>',
            f'                            <p>{html_lib.escape(publication.abstract)}</p>',
            '                        </details>',
        ])
    lines.extend([
        '                    </div>',
        '                </div>',
    ])
    return "\n".join(lines)


def render_publications(publications: list[Publication]) -> str:
    lines = ['            <div class="publications-list">']
    current_category = None
    for publication in publications:
        if publication.category != current_category:
            if current_category is not None:
                lines.append("")
            lines.append(f'                <h3 class="pub-category">{CATEGORY_LABELS[publication.category]}</h3>')
            lines.append("")
            current_category = publication.category
        lines.append(render_publication(publication))
        lines.append("")
    lines.append('            </div>')
    return "\n".join(lines).rstrip()


def render_teaching(markdown: str) -> str:
    body = get_section(markdown, "Teaching")
    lines = ['            <div class="teaching-grid">']
    for institution, content in split_subsections(body):
        courses = [line.strip() for line in content.splitlines() if line.strip()]
        lines.extend([
            '                <div class="teaching-block">',
            f'                    <h3>{html_lib.escape(institution)}</h3>',
            '                    <ul class="course-list">',
        ])
        for course in courses:
            course = course.rstrip()
            if course.endswith("\\"):
                course = course[:-1].rstrip()
            if course.startswith("\\*"):
                continue
            code, separator, title = course.partition(",")
            title = title.strip() if separator else ""
            regular = title.endswith("\\*") or title.endswith("*")
            title = re.sub(r"\\?\*$", "", title).strip()
            lines.append(
                f'                        <li><span class="course-code">{html_lib.escape(code)}</span> '
                f'{inline_markdown(title)}{" *" if regular else ""}</li>'
            )
        lines.extend([
            '                    </ul>',
            '                </div>',
        ])
    lines.append('            </div>')
    return "\n".join(lines)


def first_year(value: str) -> str:
    match = re.search(r"\b(?:19|20)\d{2}\b", value)
    return match.group(0) if match else ""


def render_talk_item(citation: str) -> str:
    title, remainder = split_publication_title(citation)
    lines = [
        '                <div class="talk-item">',
        f'                    <div class="talk-date">{first_year(citation)}</div>',
        '                    <div class="talk-content">',
        f'                        <p class="talk-title">{inline_markdown(title)}</p>',
    ]
    if remainder:
        lines.append(f'                        <p class="talk-venue">{inline_markdown(remainder)}</p>')
    lines.extend([
        '                    </div>',
        '                </div>',
    ])
    return "\n".join(lines)


def render_talks(markdown: str) -> str:
    body = get_section(markdown, "Talks, presentations, and workshops")
    lines = ['            <div class="talks-content">']
    for heading, content in split_subsections(body):
        entries = paragraph_entries(content, split_quote_lines=True)
        if not entries:
            continue
        label = "Keynotes & Invited Talks" if heading == "Invited" else "Conference Presentations"
        lines.append(f'                <h3>{label} ({len(entries)})</h3>')
        visible = entries[:12] if heading == "Invited" else []
        hidden = entries[12:] if heading == "Invited" else entries
        for citation in visible:
            lines.append(render_talk_item(citation))
        if hidden:
            lines.extend([
                '                <details class="talk-group">',
                f'                    <summary>Show all {label.casefold()} ({len(entries)})</summary>',
                '                    <div class="talk-group-items">',
            ])
            for citation in hidden:
                lines.append(render_talk_item(citation))
            lines.extend([
                '                    </div>',
                '                </details>',
            ])
    lines.append('            </div>')
    return "\n".join(lines)


def award_year(citation: str) -> str:
    range_match = re.search(rf"(?:{MONTH}\s+)?((?:19|20)\d{{2}})\s+(?:--|–-)\s+(?:{MONTH}\s+)?((?:19|20)\d{{2}})", citation)
    if range_match:
        return f"{range_match.group(1)}–{range_match.group(2)}"
    years = list(dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", citation)))
    return ", ".join(years[:2])


def render_awards(markdown: str) -> str:
    body = get_section(markdown, "Awards and fellowships")
    lines = ['            <div class="awards-timeline">']
    for citation in paragraph_entries(body):
        lines.extend([
            '                <div class="award-item">',
            f'                    <div class="award-year">{award_year(citation)}</div>',
            '                    <div class="award-content">',
            f'                        <p>{inline_markdown(citation)}</p>',
            '                    </div>',
            '                </div>',
        ])
    lines.append('            </div>')
    return "\n".join(lines)


def date_range(citation: str) -> str:
    match = re.search(
        rf"(?:{MONTH}\s+)?((?:19|20)\d{{2}})\s+(?:--|–-)\s+(?:{MONTH}\s+)?((?:19|20)\d{{2}}|present|Present)",
        citation,
    )
    if match:
        return f"{match.group(1)}–{match.group(2).casefold()}"
    return first_year(citation)


def render_cv_entries(entries: Iterable[str], year_function=first_year) -> list[str]:
    lines: list[str] = []
    for citation in entries:
        lines.extend([
            '                <div class="cv-entry">',
            f'                    <div class="cv-year">{html_lib.escape(year_function(citation))}</div>',
            '                    <div class="cv-detail">',
            f'                        <p>{inline_markdown(citation)}</p>',
            '                    </div>',
            '                </div>',
        ])
    return lines


def render_cv(markdown: str) -> str:
    lines = ['            <div class="cv-content">', '                <h3>Education</h3>']
    lines.extend(render_cv_entries(paragraph_entries(get_section(markdown, "Education"))))
    lines.append('                <h3>Professional Experience</h3>')
    experience: list[str] = []
    for heading in ("Research and teaching experience", "Administrative experience", "Technical writing experience"):
        experience.extend(paragraph_entries(get_section(markdown, heading)))
    lines.extend(render_cv_entries(experience, date_range))
    lines.extend([
        '                <h3>Affiliations</h3>',
        f'                <p class="affiliations-text">{inline_markdown(get_section(markdown, "Affiliations"))}</p>',
        '                <h3>Skills &amp; Languages</h3>',
    ])
    programming = clean_space(get_section(markdown, "Statistics and programming languages"))
    lines.extend([
        '                <div class="cv-entry">',
        '                    <div class="cv-year">Programming</div>',
        '                    <div class="cv-detail">',
        f'                        <p>{inline_markdown(programming)}</p>',
        '                    </div>',
        '                </div>',
    ])
    languages = paragraph_entries(get_section(markdown, "Languages"))
    lines.extend([
        '                <div class="cv-entry">',
        '                    <div class="cv-year">Languages</div>',
        '                    <div class="cv-detail">',
        f'                        <p>{inline_markdown(", ".join(languages))}</p>',
        '                    </div>',
        '                </div>',
        '            </div>',
    ])
    return "\n".join(lines)


def replace_generated(document: str, name: str, content: str) -> str:
    begin = f"<!-- BEGIN GENERATED: {name} -->"
    end = f"<!-- END GENERATED: {name} -->"
    if document.count(begin) != 1 or document.count(end) != 1:
        raise ValueError(f"Expected exactly one pair of generated markers for {name}")
    start = document.index(begin)
    stop = document.index(end) + len(end)
    return document[:start] + begin + "\n" + content.rstrip() + "\n            " + end + document[stop:]


def about_html_blocks(body: str) -> list[str]:
    """Render the About file's simple Markdown into HTML blocks.

    Headings become subheadings, paragraphs become <p>, and unordered lists
    become tag pills.
    """
    lines = body.splitlines()
    output: list[str] = []
    paragraph: list[str] = []
    items: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph:
            return
        text = clean_space(" ".join(paragraph))
        if text:
            output.append(f"<p>{inline_markdown(text)}</p>")
        paragraph.clear()

    def flush_items() -> None:
        if not items:
            return
        output.append('<div class="tag-list">')
        for item in items:
            output.append(f'    <span class="tag">{inline_markdown(item)}</span>')
        output.append("</div>")
        items.clear()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            flush_items()
            continue

        heading = re.match(r"^(#+)\s+(.+?)\s*$", stripped)
        if heading:
            flush_paragraph()
            flush_items()
            level = len(heading.group(1))
            if level == 1:
                continue
            tag = "h3" if level == 2 else "h4"
            output.append(f"<{tag}>{inline_markdown(heading.group(2))}</{tag}>")
            continue

        bullet = re.match(r"^[-*+]\s+(.+)$", stripped)
        if bullet:
            flush_paragraph()
            items.append(bullet.group(1).strip())
            continue

        if items:
            items[-1] = clean_space(items[-1] + " " + stripped)
            continue

        paragraph.append(stripped)

    flush_paragraph()
    flush_items()
    return output


def split_about_cards(body: str) -> list[tuple[str, str]]:
    cards: list[tuple[str, str]] = []
    title = None
    current: list[str] = []

    for line in body.splitlines():
        heading = re.match(r"^###\s+(.+?)\s*$", line.strip())
        if heading:
            if title is not None:
                cards.append((title, "\n".join(current).strip()))
            title = heading.group(1)
            current = []
        elif title is not None:
            current.append(line)

    if title is not None:
        cards.append((title, "\n".join(current).strip()))
    return cards


def render_about(markdown: str) -> str:
    markdown = remove_commented_blocks(markdown)
    lines = markdown.splitlines()
    split_at = None
    for index, line in enumerate(lines):
        if re.match(r"^##\s+Sidebar\s*$", line.strip(), re.IGNORECASE):
            split_at = index
            break

    if split_at is None:
        main_source = markdown
        sidebar_source = ""
    else:
        main_source = "\n".join(lines[:split_at])
        sidebar_source = "\n".join(lines[split_at + 1:])

    output = [
        '            <div class="about-grid">',
        '                <div class="about-main">',
    ]
    for block in about_html_blocks(main_source):
        for block_line in block.splitlines():
            output.append("                    " + block_line)
    output.append("                </div>")

    cards = split_about_cards(sidebar_source)
    if cards:
        output.append('                <div class="about-sidebar">')
        for title, content in cards:
            output.append('                    <div class="info-card">')
            output.append(f"                        <h3>{inline_markdown(title)}</h3>")
            for block in about_html_blocks(content):
                for block_line in block.splitlines():
                    output.append("                        " + block_line)
            output.append("                    </div>")
        output.append("                </div>")

    output.append("            </div>")
    return "\n".join(output)


def render_collaborators(markdown: str) -> str:
    """Render collab.md as an intro, optional image, and collaborator cards."""
    markdown = remove_commented_blocks(markdown)
    lines = markdown.splitlines()
    image_target = None
    image_alt = None
    intro = None
    entries: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if re.match(r"^#\s+", stripped):
            continue
        image = re.match(r"""^!\[([^\]]*)\]\(([^)\s]+)\)$""", stripped)
        if image and image_target is None:
            image_alt = image.group(1).strip()
            image_target = image.group(2).strip()
            continue
        if intro is None:
            intro = clean_space(stripped)
            continue
        entries.append(clean_space(stripped))

    output: list[str] = []
    if image_target:
        alt = html_lib.escape(image_alt or "Collaborators", quote=True)
        src = html_lib.escape(image_target, quote=True)
        output.extend([
            '            <figure class="collaborators-figure">',
            f'                <img src="{src}" alt="{alt}" loading="lazy">',
            '            </figure>',
        ])
    if intro:
        output.append(f'            <p class="collaborators-intro">{inline_markdown(intro)}</p>')
    if entries:
        output.append('            <ul class="collaborator-grid">')
        for entry in entries:
            if ", " in entry:
                name, affiliation = entry.split(", ", 1)
            else:
                name, affiliation = entry, ""
            output.append('                <li class="collaborator-card">')
            output.append(f'                    <span class="collaborator-name">{inline_markdown(name)}</span>')
            if affiliation:
                output.append(f'                    <span class="collaborator-affiliation">{inline_markdown(affiliation)}</span>')
            output.append('                </li>')
        output.append('            </ul>')
    return "\n".join(output)


BOOK_PAGE_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="en" data-theme="midnight">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>$title | Vlad Tarko</title>
    <meta name="description" content="$description">
    <script>
        (function () {
            try {
                var themes = ['midnight', 'obsidian', 'dracula', 'monokai', 'nord', 'gruvbox', 'catppuccin', 'terminal', 'blueprint', 'paper', 'swiss', 'cyberpunk', 'clippings', 'bordeaux'];
                var savedTheme = localStorage.getItem('tarko-theme');
                if (savedTheme && themes.indexOf(savedTheme) !== -1) {
                    document.documentElement.setAttribute('data-theme', savedTheme);
                }
            } catch (error) {}
        })();
    </script>
    <link rel="stylesheet" href="../style.css">
    <link rel="stylesheet" href="../themes.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Inter:wght@300;400;500;600;700&family=Merriweather:ital,wght@0,300;0,400;0,700;1,300;1,400&family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet">
</head>
<body>
    <nav class="navbar" id="navbar">
        <div class="nav-container">
            <a href="../index.html" class="nav-logo">Vlad Tarko</a>
            <ul class="nav-menu" id="nav-menu">
                <li><a href="../index.html#about" class="nav-link">About</a></li>
                <li><a href="../index.html#publications" class="nav-link">Publications</a></li>
                <li><a href="../index.html#teaching" class="nav-link">Teaching</a></li>
                <li><a href="../index.html#talks" class="nav-link">Talks</a></li>
                <li><a href="../index.html#awards" class="nav-link">Awards</a></li>
                <li><a href="../index.html#collaborators" class="nav-link">Collaborators</a></li>
                <li><a href="../index.html#cv" class="nav-link">CV</a></li>
            </ul>
            <div class="nav-controls">
                <label class="theme-picker" for="theme-select">
                    <span class="theme-picker-label">Theme</span>
                    <select id="theme-select" aria-label="Choose website theme">
                        <option value="midnight">Midnight</option>
                        <option value="obsidian">Obsidian</option>
                        <option value="dracula">Dracula</option>
                        <option value="monokai">Monokai</option>
                        <option value="nord">Nord</option>
                        <option value="gruvbox">Gruvbox</option>
                        <option value="catppuccin">Catppuccin</option>
                        <option value="terminal">Terminal</option>
                        <option value="blueprint">Blueprint</option>
                        <option value="paper">Paper</option>
                        <option value="swiss">Swiss</option>
                        <option value="cyberpunk">Cyberpunk</option>
                        <option value="clippings">Clippings</option>
                        <option value="bordeaux">Bordeaux</option>
                    </select>
                </label>
                <button class="nav-toggle" id="nav-toggle" aria-label="Toggle menu">
                    <span></span>
                    <span></span>
                    <span></span>
                </button>
            </div>
        </div>
    </nav>

    <main class="section">
        <div class="container book-layout">
            <article class="book-main">
                <p class="book-back"><a href="../index.html#publications">&larr; Back to publications</a></p>
                <h1 class="book-title">$title</h1>
                <div class="book-content">
$content
                </div>
            </article>
$cover
        </div>
    </main>

    <footer class="footer">
        <div class="container">
            <div class="footer-content">
                <div class="footer-info">
                    <p class="footer-name">Vlad Tarko</p>
                    <p>Associate Professor of Political Economy and Moral Science</p>
                    <p>University of Arizona</p>
                </div>
                <div class="footer-links">
                    <a href="mailto:vladtarko@arizona.edu">Email</a>
                </div>
            </div>
            <div class="footer-bottom">
                <p>&copy; 2026 Vlad Tarko. All rights reserved.</p>
            </div>
        </div>
    </footer>

    <script src="../script.js"></script>
</body>
</html>
""")

def parse_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith('---'):
        return {}, text
    end = text.find('\n---', 3)
    if end < 0:
        return {}, text
    front = text[3:end].strip()
    body = text[end + 4:].lstrip('\n')
    meta: dict = {}
    for line in front.splitlines():
        key, separator, value = line.partition(':')
        if separator:
            meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, body


def render_book_page(meta: dict, body: str) -> str:
    try:
        import markdown
    except ImportError as exc:
        raise RuntimeError(
            "The `markdown` package is required to render book pages. "
            "Install it with: python3 -m pip install markdown"
        ) from exc

    title = meta.get('title') or ''
    description = meta.get('description') or ''
    cover = meta.get('cover') or ''
    if cover and not cover.startswith(('http://', 'https://', '/', '../')):
        cover = '../' + cover
    content = markdown.markdown(body, extensions=['extra', 'sane_lists'], output_format='html5')
    content = re.sub(r'(<img\s+[^>]*\bsrc=")(img/)', r'\1../\2', content)
    cover_html = ''
    if cover:
        cover_html = (
            '                <aside class="book-sidebar">\n'
            f'                    <img class="book-cover" src="{html_lib.escape(cover, quote=True)}" '
            f'alt="{html_lib.escape(title)} book cover" loading="lazy">\n'
            '                </aside>'
        )
    return BOOK_PAGE_TEMPLATE.substitute(
        title=html_lib.escape(title),
        description=html_lib.escape(description),
        content=content,
        cover=cover_html,
    )


def render_book_pages(source_dir: Path, output_dir: Path, write: bool = True) -> list[dict]:
    pages: list[dict] = []
    for path in sorted(source_dir.glob('*.md')):
        meta, body = parse_front_matter(path.read_text(encoding='utf-8'))
        title = meta.get('title') or path.stem.removeprefix('book - ')
        meta['title'] = title
        slug = meta.get('slug')
        if not slug:
            slug = re.sub(r'[^A-Za-z0-9]+', '-', title.casefold()).strip('-')
        output_path = output_dir / f'{slug}.html'
        content = render_book_page(meta, body)
        if write:
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path.write_text(content, encoding='utf-8')
        pages.append({'title': title, 'slug': slug, 'path': output_path, 'content': content})
    return pages


def build_document(cv_path: Path, bib_path: Path, metadata_path: Path, template_path: Path, about_path: Path, collab_path: Path) -> tuple[str, list[Publication]]:
    markdown = remove_commented_blocks(cv_path.read_text(encoding="utf-8"))
    about_markdown = about_path.read_text(encoding="utf-8")
    collab_markdown = collab_path.read_text(encoding="utf-8")
    metadata = load_metadata(metadata_path)
    bib_entries = parse_bib_entries(bib_path)
    popular_writings = load_popular_writings(metadata_path)
    publications = parse_publications(markdown, metadata, bib_entries, popular_writings)
    document = template_path.read_text(encoding="utf-8")
    replacements = {
        "about": render_about(about_markdown),
        "publications": render_publications(publications),
        "teaching": render_teaching(markdown),
        "talks": render_talks(markdown),
        "awards": render_awards(markdown),
        "collaborators": render_collaborators(collab_markdown),
        "cv": render_cv(markdown),
    }
    for name, content in replacements.items():
        document = replace_generated(document, name, content)
    document = re.sub(r"&copy;\s*\d{4}\s+Vlad Tarko", f"&copy; {date.today().year} Vlad Tarko", document)
    return document, publications


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cv", type=Path, default=SCRIPT_DIR / "CV.md", help="Markdown CV input")
    parser.add_argument("--bib", type=Path, default=SCRIPT_DIR / "my-pubs.bib", help="BibTeX library for DOIs and abstracts")
    parser.add_argument("--about", type=Path, default=SCRIPT_DIR / "about.md", help="Markdown About section input")
    parser.add_argument("--collab", type=Path, default=SCRIPT_DIR / "collab.md", help="Markdown Collaborators section input")
    parser.add_argument("--books-md", type=Path, default=SCRIPT_DIR / "books-md", help="Directory containing book markdown files")
    parser.add_argument("--books-output", type=Path, default=SCRIPT_DIR / "books", help="Directory for generated book HTML pages")
    parser.add_argument("--metadata", type=Path, default=SCRIPT_DIR / "publications.json", help="Curated links and abstracts")
    parser.add_argument("--output", type=Path, default=SCRIPT_DIR / "index.html", help="Website HTML file to update")
    parser.add_argument("--check", action="store_true", help="Check whether generated HTML is current; do not write files")
    parser.add_argument("--copy-pdf", action="store_true", help="Also copy Tarko-CV.pdf beside index.html")
    args = parser.parse_args(argv)

    try:
        generated, publications = build_document(args.cv, args.bib, args.metadata, args.output, args.about, args.collab)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    current = args.output.read_text(encoding="utf-8")
    book_pages = render_book_pages(args.books_md, args.books_output, write=False)
    books_changed = any(
        not page["path"].exists() or page["path"].read_text(encoding="utf-8") != page["content"]
        for page in book_pages
    )
    changed = generated != current or books_changed
    if args.check:
        print("Website is out of date." if changed else "Website is up to date.")
    else:
        if generated != current:
            args.output.write_text(generated, encoding="utf-8")
            print(f"Updated {args.output}")
        else:
            print("Website is already up to date.")
        render_book_pages(args.books_md, args.books_output)
        print(f"Book pages: {len(book_pages)}")

    if args.copy_pdf and not args.check:
        pdf_source = PROJECT_DIR / "Tarko-CV.pdf"
        if not pdf_source.exists():
            print(f"error: PDF not found: {pdf_source}", file=sys.stderr)
            return 2
        pdf_target = args.output.parent / "Tarko-CV.pdf"
        if pdf_source.resolve() != pdf_target.resolve():
            shutil.copy2(pdf_source, pdf_target)
            print(f"Copied {pdf_source} to {pdf_target}")

    link_count = sum(len(publication.links) for publication in publications)
    abstract_count = sum(bool(publication.abstract) for publication in publications)
    print(f"Publications: {len(publications)}; links: {link_count}; abstracts: {abstract_count}")
    for kind in dict.fromkeys(CATEGORY_TYPES.values()):
        subset = [item for item in publications if item.kind == kind]
        if subset:
            with_abstracts = sum(bool(item.abstract) for item in subset)
            print(f"  {kind}: {len(subset)} items, {with_abstracts} abstracts")

    missing_articles = [item.title for item in publications if item.kind == "article" and not item.abstract]
    if missing_articles:
        print("Journal articles without a public abstract:", file=sys.stderr)
        for title in missing_articles:
            print(f"  - {title}", file=sys.stderr)

    matched_metadata = {item.metadata.get("title") for item in publications if item.metadata}
    unmatched_metadata = [item["title"] for item in load_metadata(args.metadata) if item["title"] not in matched_metadata]
    if unmatched_metadata:
        print("Metadata entries not matched to the current CV:", file=sys.stderr)
        for title in unmatched_metadata:
            print(f"  - {title}", file=sys.stderr)

    return 1 if args.check and changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
