from html import escape

import streamlit as st

from models import COUNTS, LETTERS, LEVELS, QuizSettings
from services.crew_service import StudyError, gemini_settings, run_study
from services.document_reader import DocumentError, read_document, validate_text
from services.quiz import export_analysis_pdf, export_quiz_pdf, format_explanation, grade

st.set_page_config(page_title="StudyMate AI | Trợ lý học tập thông minh", page_icon="📘", layout="wide")

st.markdown(
    """
    <style>
    [data-testid="stAppViewBlockContainer"] {max-width: 1080px; padding-top: 3rem; padding-bottom: 4rem;}
    [data-testid="stHeader"] {background: transparent;}
    [data-testid="stAppDeployButton"], [data-testid="stMainMenu"] {display: none;}
    .study-hero {background: linear-gradient(115deg,#10283a,#105a51);
      color: #fff; border-radius: 1rem; padding: clamp(1.25rem,4vw,2.5rem);
      margin-bottom: .8rem;}
    .study-hero h1 {color: #fff; font-size: clamp(2rem,5vw,3rem); line-height: 1.15; margin: 0;}
    .study-hero p {color: #e3f4f0; margin: .5rem 0 0; font-size: 1.06rem;}
    [data-testid="stText"] {white-space: pre-wrap; overflow-wrap: anywhere;}
    main :is(button, a, input, textarea, [tabindex]):focus-visible,
    main [data-testid="stRadio"] label:has(input:focus-visible) {
      outline: 3px solid #1464a1; outline-offset: 3px; border-radius: .35rem;}
    .quiz-question-title {margin: 0; font-size: 1.05rem; font-weight: 650;
      line-height: 1.45; overflow-wrap: anywhere;}
    .st-key-practice-questions [role="radiogroup"] label {min-height: 2.75rem; padding: .35rem .5rem;}
    .quiz-progress label {display: block; margin-bottom: .4rem; font-weight: 650;}
    .quiz-progress progress {display: block; width: 100%; height: .75rem; accent-color: #08796d;}
    .quiz-review {display: grid; gap: .4rem; list-style: none; padding: 0; margin: 0;}
    .quiz-review-option {display: grid; grid-template-columns: 1.5rem minmax(0, 1fr); gap: .45rem;
      align-items: start; padding: .55rem .75rem; border: 1px solid #d7e2e5; border-radius: .55rem;
      color: #233c49; background: #fff;}
    .quiz-review-correct {background: #e7f6ed; border-color: #8dc9a5; color: #155432;}
    .quiz-review-incorrect {background: #fdecec; border-color: #e6a0a0; color: #86282b;}
    .quiz-review-status {display: block; font-size: .9rem; font-weight: 650;}
    .quiz-review-text {white-space: pre-wrap; overflow-wrap: anywhere;}
    </style>
    <section class="study-hero">
      <h1>StudyMate AI</h1>
      <p>Tóm tắt tài liệu và tạo bài trắc nghiệm để ôn tập.</p>
    </section>
    """,
    unsafe_allow_html=True,
)


def start(label, get_text, settings, *, api_key):
    status = st.empty()
    status.info("Đang đọc tài liệu…")
    try:
        document = get_text()
        analysis, quiz = run_study(document, settings, status.info, api_key=api_key)
    except (DocumentError, StudyError) as error:
        status.error(str(error))
        return

    st.session_state.result = (label, document, settings, analysis, quiz)
    st.session_state.attempt = st.session_state.get("attempt", 0) + 1
    st.session_state.responses = None
    status.empty()


def display_analysis(analysis):
    st.subheader(analysis.title)
    st.markdown("**Tóm tắt**")
    st.text(analysis.summary)
    st.markdown("**Kiến thức trọng tâm**")
    for point in analysis.key_points:
        st.text(f"• {point}")
    with st.expander("Thuật ngữ và khái niệm", expanded=True):
        for term in analysis.terms:
            st.text(f"{term.name} — {term.meaning}")
        if not analysis.terms:
            st.caption("Tài liệu không có thuật ngữ riêng được trích xuất.")
    with st.expander("Nội dung theo chủ đề"):
        for topic in analysis.topics:
            st.text(topic.name)
            for point in topic.points:
                st.text(f"• {point}")


def display_review_options(question, selected):
    rows = []
    for letter, option in zip(LETTERS, question.options):
        state, label = "", ""
        if letter == question.answer:
            state = "quiz-review-correct"
            label = "Bạn chọn đúng" if letter == selected else "Đáp án đúng"
        elif letter == selected:
            state, label = "quiz-review-incorrect", "Bạn chọn sai"
        status = f'<span class="quiz-review-status">{label}</span>' if label else ""
        rows.append(
            f'<li class="quiz-review-option {state}"><strong>{letter}.</strong>'
            f'<div><span class="quiz-review-text">{escape(option)}</span>{status}</div></li>'
        )
    st.html(f'<ul class="quiz-review" role="list">{"".join(rows)}</ul>')


def display_quiz(quiz):
    attempt = st.session_state.attempt
    answers = st.session_state.responses
    selections = {}
    total = len(quiz.multiple_choice)
    progress = st.empty() if answers is None else None
    if answers is not None:
        correct, wrong, score = grade(quiz, answers)
        st.subheader("Chấm điểm", anchor="cham-diem")
        correct_col, wrong_col, score_col = st.columns(3)
        correct_col.metric("Số câu đúng", correct)
        wrong_col.metric("Số câu sai", wrong)
        score_col.metric("Điểm / 10", f"{score:.2f}".replace(".", ","))
        if st.session_state.pop("scroll_to_score", False):
            st.html(
                """
                <script>
                requestAnimationFrame(() => {
                    const score = document.getElementById("cham-diem");
                    if (!score) return;
                    score.tabIndex = -1;
                    score.focus({ preventScroll: true });
                    score.scrollIntoView({ block: "start" });
                });
                </script>
                """,
                unsafe_allow_javascript=True,
            )
        if st.button("Làm lại bài"):
            st.session_state.attempt += 1
            st.session_state.responses = None
            st.rerun()

    download_area = st.empty() if answers is not None else None
    with st.container(key="practice-questions"):
        for index, question in enumerate(quiz.multiple_choice):
            prompt = f"Câu {index + 1}. {question.prompt}"
            with st.container(border=True):
                st.html(f'<h3 class="quiz-question-title">{escape(prompt)}</h3>')
                if answers is None:
                    selections[index] = st.radio(
                        prompt,
                        LETTERS,
                        index=None,
                        format_func=lambda letter, q=question: f"{letter}. {q.options[LETTERS.index(letter)]}",
                        key=f"choice_{attempt}_{index}",
                        label_visibility="collapsed",
                    )
                else:
                    display_review_options(question, answers.get(index))
                    explanation = format_explanation(
                        question.explanation, correct_option=question.options[LETTERS.index(question.answer)]
                    )
                    st.text(f"Giải thích: {explanation}")

    if progress is not None:
        answered = sum(choice in LETTERS for choice in selections.values())
        can_submit = total > 0 and answered == total
        progress.html(
            '<div class="quiz-progress">'
            f'<label for="quiz-progress">Đã trả lời {answered}/{total} câu</label>'
            f'<progress id="quiz-progress" value="{answered}" max="{max(total, 1)}"></progress>'
            '</div>'
        )
        if not can_submit:
            st.caption(f"Còn {total - answered} câu chưa trả lời.")
        if st.button("Nộp bài", type="primary", disabled=not can_submit) and can_submit:
            st.session_state.responses = selections
            st.session_state.scroll_to_score = True
            st.rerun()

    if download_area is None:
        download_area = st.empty()
    download_area.download_button(
        "Tải câu hỏi và đáp án (PDF)",
        lambda: export_quiz_pdf(quiz),
        "cau-hoi-va-dap-an-studymate.pdf",
        mime="application/pdf",
        on_click="ignore",
    )


with st.container(border=True):
    source_col, settings_col = st.columns([3, 2], gap="large")
    with source_col:
        st.header("Tài liệu học tập", anchor=False)
        source = st.radio("Cách nhập tài liệu", ("Tải tệp", "Nhập văn bản"), horizontal=True)
        if source == "Tải tệp":
            upload = st.file_uploader("Chọn tệp PDF, DOCX hoặc TXT", type=["pdf", "docx", "txt"])
            st.caption("Chọn hoặc kéo thả một tệp, tối đa 10 MB.")
            ready = upload is not None
        else:
            raw = st.text_area("Nội dung tài liệu", placeholder="Dán nội dung cần ôn tập…", height=184)
            st.caption(f"{len(raw):,} / 60.000 ký tự")
            ready = bool(raw.strip())

    with settings_col:
        st.header("Thiết lập ôn tập", anchor=False)
        count = st.selectbox("Số câu hỏi", COUNTS, index=1)
        difficulty = st.selectbox("Mức độ", LEVELS)
        settings = QuizSettings(count, difficulty)

    api_key, _ = gemini_settings()
    if not api_key:
        with st.expander("Kết nối Gemini", expanded=True):
            api_key = st.text_input(
                "Khóa Gemini",
                type="password",
                key="gemini_session_key",
                help="Khóa chỉ dùng trong phiên này.",
            ).strip()
            st.markdown("[Lấy khóa Gemini](https://aistudio.google.com/apikey)")
    if st.button("Bắt đầu phân tích", type="primary", disabled=not ready or not api_key):
        if source == "Tải tệp":
            start(upload.name, lambda: read_document(upload.name, upload.getvalue()), settings, api_key=api_key)
        else:
            start("Văn bản nhập trực tiếp", lambda: validate_text(raw), settings, api_key=api_key)

if "result" in st.session_state:
    if st.button(
        "Tạo lại từ tài liệu đã phân tích",
        help="Chạy lại hai Agent trên tài liệu của kết quả bên dưới với thiết lập đang chọn.",
        disabled=not api_key,
    ):
        label, document, *_ = st.session_state.result
        start(label, lambda: document, settings, api_key=api_key)
    label, _, active_settings, analysis, quiz = st.session_state.result
    st.header("Kết quả ôn tập", anchor="ket-qua-on-tap")
    st.text(f"{label} · {len(quiz.multiple_choice)} câu trắc nghiệm · {active_settings.difficulty}")
    overview, practice = st.tabs(["Phân tích tài liệu", "Làm bài ôn tập"])
    with overview:
        display_analysis(analysis)
        st.download_button(
            "Tải bản tóm tắt PDF",
            export_analysis_pdf(analysis),
            "tom-tat-studymate.pdf",
            mime="application/pdf",
            on_click="ignore",
        )
    with practice:
        display_quiz(quiz)

