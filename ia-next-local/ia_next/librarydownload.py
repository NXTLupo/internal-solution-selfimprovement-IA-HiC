"""Library sources as files (owner, 28 Nov: "download articles, transcripts of videos, etc., directly from the library").

One source downloads as text, Markdown, Word or PDF; several picked sources download as one zip of Markdown files with
an index. Every file opens with where the source came from (title, publisher, date, address, the engagement it was
collected in) and then holds the source's own words, unchanged: a transcript keeps its time marks."""
import csv
import html
import io
import re
import zipfile

from . import store

FORMATS = {"txt": "text/plain; charset=utf-8", "md": "text/markdown; charset=utf-8",
           "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "pdf": "application/pdf"}
MAX_BUNDLE = 1000            # as many as the Library's "Select all matching" picks (libraryview.SELECT_MAX)
ANALYSIS_NOTE = "Written by the earlier research system's models from the research; not a source and never cited as evidence."


class NotFound(Exception):
    pass


def source(evidence_id):
    """The Library's view of one source with its whole text (the reading pane stops at 60,000 characters)."""
    from . import libraryview
    d = libraryview.item(evidence_id)
    if not d:
        raise NotFound(evidence_id)
    r = store.conn().execute("SELECT text FROM evidence WHERE id = ?", (evidence_id,)).fetchone()
    d["text"] = (r["text"] if r else d.get("text")) or ""
    return d


def title_of(d):
    t = re.sub(r"\s+", " ", str(d.get("title") or "")).strip()
    return t or d.get("url") or d.get("source_id") or "Untitled source"


def filename(d, ext):
    """A readable file name from the title: letters, digits and hyphens, at most 80 characters."""
    stem = re.sub(r"[^\w]+", "-", title_of(d), flags=re.UNICODE).strip("-_")[:80].strip("-_") or "source"
    return f"{stem}.{ext}"


def _date(d):
    return str(d.get("date") or "")[:10] or "Undated"


def _facts(d):
    """The lines that say where the source came from, in reading order."""
    lines = [" · ".join(x for x in (d.get("publisher"), _date(d), d.get("kind_label") if d.get("kind") not in ("", "collected") else "") if x)]
    if d.get("url"):
        lines.append(d["url"])
    if d.get("document_url") and d.get("document_url") != d.get("url"):
        lines.append(f"Document read: {d['document_url']}")
    if d.get("collection") == "HiC library":
        lines.append("From the earlier research library")
    elif d.get("engagement"):
        lines.append(f"Collected in {d['engagement']}")
    if d.get("kind") == "analysis":
        lines.append(ANALYSIS_NOTE)
    return [x for x in lines if x]


def _paras(d):
    return [p.strip() for p in re.split(r"\n\s*\n", str(d.get("text") or "")) if p.strip()]


def as_text(d):
    return "\n".join([title_of(d), *_facts(d), "", *(p + "\n" for p in _paras(d))]).rstrip() + "\n"


def as_markdown(d):
    facts = _facts(d)
    head = [f"# {title_of(d)}", ""]
    for f in facts:
        head.append(f"<{f}>  " if f.startswith("http") else f"{f}  ")
    return "\n".join(head + ["", "---", ""] + [p + "\n" for p in _paras(d)]).rstrip() + "\n"


def as_docx(d):
    from docx import Document
    from docx.shared import Pt, RGBColor
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Archivo", Pt(11)
    doc.add_heading(title_of(d), level=1)
    for f in _facts(d):
        run = doc.add_paragraph().add_run(f)
        run.font.size, run.font.color.rgb = Pt(9.5), RGBColor(0x5E, 0x62, 0x5B)
    for p in _paras(d):
        if re.match(r"^#{1,6}\s", p):
            doc.add_heading(re.sub(r"^#{1,6}\s+", "", p), level=2)
        else:
            doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def document_html(d):
    """The source as a printable US Letter page, in the brand's body face (what the PDF prints)."""
    from . import deck
    e = html.escape
    facts = "".join(f"<p class='f'>{e(x)}</p>" for x in _facts(d))
    heading = re.compile(r"^#{1,6}\s+")
    body = "".join("<h2>" + e(heading.sub("", p)) + "</h2>" if heading.match(p) else "<p>" + e(p) + "</p>" for p in _paras(d))
    css = ("@page{size:816px 1056px;margin:56px 64px !important}*{box-sizing:border-box}html,body{margin:0;background:#FFFFFF}"
           "body{font-family:'Archivo','Liberation Sans',Arial,sans-serif;color:#141414;font-size:13px;line-height:1.55}"
           "h1{font-size:22px;line-height:1.2;margin:0 0 8px}.f{margin:0;color:#5E625B;font-size:11.5px;overflow-wrap:anywhere}"
           "hr{border:0;border-top:1px solid #D9DBD4;margin:14px 0 16px}p{margin:0 0 9px;overflow-wrap:anywhere}"
           "h2{font-size:15px;margin:16px 0 6px;break-after:avoid}")
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{e(title_of(d))}</title>"
            f"<style>{deck.font_faces_css(['Archivo'])}\n{css}</style></head><body><h1>{e(title_of(d))}</h1>{facts}<hr>{body}"
            "</body></html>")


def as_pdf(d):
    from . import career
    return career.pdf_bytes(document_html(d))


def one(evidence_id, fmt):
    """(bytes, file name, media type) for one source in one format."""
    if fmt not in FORMATS:
        raise ValueError(f"download as one of: {', '.join(FORMATS)}")
    d = source(evidence_id)
    data = {"txt": lambda: as_text(d).encode("utf-8"), "md": lambda: as_markdown(d).encode("utf-8"),
            "docx": lambda: as_docx(d), "pdf": lambda: as_pdf(d)}[fmt]()
    return data, filename(d, fmt), FORMATS[fmt]


def bundle(evidence_ids):
    """(zip bytes, file name) for the picked sources: one Markdown file each, and sources.csv listing them."""
    ids = list(dict.fromkeys(str(i) for i in evidence_ids if i))[:MAX_BUNDLE]
    if not ids:
        raise ValueError("pick at least one source")
    buf, index, used = io.BytesIO(), io.StringIO(), set()
    w = csv.writer(index)
    w.writerow(["title", "publisher", "date", "address", "collected in", "file"])
    found = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for ev in ids:
            try:
                d = source(ev)
            except NotFound:
                continue
            name, n = filename(d, "md"), 2
            while name.lower() in used:
                name = re.sub(r"(-\d+)?\.md$", f"-{n}.md", name)
                n += 1
            used.add(name.lower())
            z.writestr(name, as_markdown(d))
            w.writerow([title_of(d), d.get("publisher") or "", _date(d), d.get("url") or "", d.get("engagement") or "", name])
            found += 1
        if not found:
            raise NotFound("none of the picked sources")
        z.writestr("sources.csv", index.getvalue())
    return buf.getvalue(), f"library-{found}-sources.zip"
