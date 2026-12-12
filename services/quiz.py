from html import escape
from io import BytesIO
import re
from unicodedata import normalize

from models import LETTERS

EXPLANATION_PREFIX = re.compile(
    r"^(?:(?:theo|trong|dựa vào|dựa trên)\s+"
    r"(?:tài liệu(?: gốc)?|đoạn mô tả(?: về [^,:\n]+)?)\s*[:,]\s*"
    r"|tài liệu(?: gốc)?\s+(?:nêu rõ|nêu|cho biết|chỉ rõ|ghi rõ|quy định|định nghĩa|giải thích rõ|giải thích)"
    r"(?:\s+rằng)?(?:\s*[:,]\s*|\s+))",
    re.IGNORECASE,
)


def format_explanation(text: str, *, correct_option: str = "") -> str:
    text = normalize("NFC", text).strip()
    direct = EXPLANATION_PREFIX.sub("", text, count=1)
    if direct and direct != text:
        text = direct[0].upper() + direct[1:]
    if correct_option:
        text = re.sub(
            r"^ngôn ngữ này(?=\s)",
            lambda _: normalize("NFC", correct_option),
            text,
            count=1,
            flags=re.IGNORECASE,
        )
    return text


def compact(text: str) -> str:
    return " ".join(normalize("NFC", text).split())


def comparable(text: str) -> str:
    return " ".join(re.findall(r"\w+", compact(text).casefold()))


def validate_quiz(quiz, document, settings):
    questions = quiz.multiple_choice
    if len(questions) != settings.count:
        raise ValueError("Số lượng câu trắc nghiệm chưa đúng yêu cầu.")
    prompts = [comparable(question.prompt) for question in questions]
    if any(not prompt for prompt in prompts) or len(set(prompts)) != len(prompts):
        raise ValueError("Bộ câu hỏi chứa câu rỗng hoặc trùng lặp. Hãy thay bằng câu khác.")
    source = compact(document)
    for index, question in enumerate(questions, 1):
        if question.difficulty != settings.difficulty:
            raise ValueError(f"Câu {index} ghi sai mức độ được yêu cầu.")
        evidence = compact(question.evidence)
        if len(evidence) < 12 or evidence not in source:
            raise ValueError(f"Câu {index} cần một đoạn evidence trích đúng nguyên văn từ nguồn.")
        options = [comparable(option) for option in question.options]
        if any(not option for option in options) or len(set(options)) != 4:
            raise ValueError(f"Câu {index} cần bốn phương án khác nhau.")


def grade(quiz, answers):
    correct = sum(answers.get(index) == question.answer for index, question in enumerate(quiz.multiple_choice))
    total = len(quiz.multiple_choice)
    return correct, total - correct, round(correct * 10 / total, 2) if total else None


def export_analysis(analysis):
    blocks = [analysis.title, "TÓM TẮT", analysis.summary, "KIẾN THỨC TRỌNG TÂM"]
    blocks.extend(f"- {point}" for point in analysis.key_points)
    blocks.append("THUẬT NGỮ")
    blocks.extend(f"- {term.name} — {term.meaning}" for term in analysis.terms)
    blocks.append("CHỦ ĐỀ")
    for topic in analysis.topics:
        blocks.extend([topic.name, *(f"- {point}" for point in topic.points)])
    return "\n".join(blocks) + "\n"


def export_analysis_pdf(analysis) -> bytes:
    def plain(text):
        return "<br>".join(escape(normalize("NFC", line)) for line in text.splitlines())

    def bullet_list(items):
        return "<ul>" + "".join(f"<li>{plain(item)}</li>" for item in items) + "</ul>"

    blocks = [
        f"<h1>{plain(analysis.title)}</h1>",
        f"<h2>Tóm tắt</h2><p>{plain(analysis.summary)}</p>",
    ]
    if analysis.key_points:
        blocks.append(f"<h2>Kiến thức trọng tâm</h2>{bullet_list(analysis.key_points)}")
    if analysis.terms:
        terms = (f"{term.name} — {term.meaning}" for term in analysis.terms)
        blocks.append(f"<h2>Thuật ngữ và khái niệm</h2>{bullet_list(terms)}")
    if analysis.topics:
        topics = [
            f"<h3>{plain(topic.name)}</h3>{bullet_list(topic.points) if topic.points else ''}"
            for topic in analysis.topics
        ]
        blocks.append("<h2>Nội dung theo chủ đề</h2>" + "".join(topics))
    return _export_pdf(["".join(blocks)])


def export_quiz_pdf(quiz) -> bytes:
    blocks = ["<h1>Bộ câu hỏi ôn tập</h1>"]
    for index, question in enumerate(quiz.multiple_choice, 1):
        options = "".join(f"<p>{letter}. {escape(option)}</p>" for letter, option in zip(LETTERS, question.options))
        explanation = format_explanation(
            question.explanation, correct_option=question.options[LETTERS.index(question.answer)]
        )
        blocks.append(
            f"<h2>Câu {index}. {escape(question.prompt)}</h2>"
            f"<p class='note'>{escape(question.difficulty)}</p>"
            f"{options}"
            f"<p><strong>Đáp án: {escape(question.answer)}</strong></p>"
            f"<p>Giải thích: {escape(explanation)}</p>"
        )
    return _export_pdf(blocks)


def _export_pdf(blocks: list[str]) -> bytes:
    import pymupdf

    css = """
        body { font-family: sans-serif; font-size: 11pt; color: #172e3a; line-height: 1.35; }
        h1 { font-size: 21pt; color: #0c635b; margin: 0 0 16pt; }
        h2 { font-size: 12pt; margin: 0 0 3pt; }
        p { margin: 0 0 3pt; }
        .note { font-size: 10pt; color: #435b66; }
    """
    page = pymupdf.paper_rect("a4")
    content = page + (48, 42, -48, -48)
    output = BytesIO()
    with pymupdf.DocumentWriter(output) as writer:
        device = writer.begin_page(page)
        top = content.y0
        for block in blocks:
            story = pymupdf.Story(block, user_css=css)
            if top < content.y1:
                more, filled = story.place(content + (0, top - content.y0, 0, 0))
            else:
                more = True
            if more and top > content.y0:
                story.reset()
                writer.end_page()
                device = writer.begin_page(page)
                more, filled = story.place(content)
            story.draw(device)

            # Allow a block longer than one page to continue on the next.
            while more:
                writer.end_page()
                device = writer.begin_page(page)
                more, filled = story.place(content)
                story.draw(device)
            top = filled[3] + 10
        writer.end_page()

    with pymupdf.open(stream=output.getvalue(), filetype="pdf") as pdf:
        for pdf_page in pdf:
            page_label = f"{pdf_page.number + 1} / {pdf.page_count}"
            pdf_page.insert_text((content.x1 - 30, page.height - 25), page_label, fontsize=9)
        return pdf.tobytes(garbage=4, deflate=True)

