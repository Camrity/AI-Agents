"""Render candidate-provided text to a PDF for the web console."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def render_resume(context, path):
    styles = getSampleStyleSheet()
    story = []

    def paragraph(text, style="BodyText"):
        if text:
            story.append(
                Paragraph(escape(str(text)).replace("\n", "<br/>"), styles[style])
            )

    paragraph(context["user_name"], "Title")
    paragraph(context["user_email"])
    story.append(Spacer(1, 12))
    paragraph(context.get("summary"))
    if context.get("skills"):
        paragraph("Skills", "Heading2")
        paragraph(", ".join(context["skills"]))
    for title, key in (
        ("Experience", "experience"),
        ("Projects", "projects"),
        ("Education", "education"),
    ):
        entries = context.get(key)
        if not entries:
            continue
        paragraph(title, "Heading2")
        for entry in entries if isinstance(entries, list) else [entries]:
            if isinstance(entry, dict):
                for value in entry.values():
                    if isinstance(value, list):
                        value = ", ".join(str(item) for item in value)
                    paragraph(value)
            else:
                paragraph(entry)
            story.append(Spacer(1, 6))

    stream = BytesIO()
    SimpleDocTemplate(
        stream, pagesize=A4, title=f"{context['user_name']} — Résumé"
    ).build(story)
    path.write_bytes(stream.getvalue())
    return path
