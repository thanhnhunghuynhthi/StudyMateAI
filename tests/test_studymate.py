import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from models import Analysis, ChoiceQuestion, Quiz, QuizSettings
from services.crew_service import StudyError, build_crew, configure_crewai, friendly_error, run_study
from services.document_reader import DocumentError, read_document, validate_text
from services.quiz import export_analysis, export_quiz_pdf, format_explanation, grade, validate_quiz

SAMPLES = Path(__file__).resolve().parents[1] / "sample_documents"
SOURCE = "DNS phân giải tên miền thành địa chỉ IP."


def local_quiz():
    return Quiz(
        multiple_choice=[ChoiceQuestion(
            prompt=f"Câu kiểm thử số {i}?", options=["DNS", "HTTP", "TCP", "UDP"],
            answer="A", explanation="DNS phân giải tên miền.", evidence=SOURCE, difficulty="Cơ bản",
        ) for i in range(5)],
    )


class DocumentTests(unittest.TestCase):
    def test_pdf(self):
        self.assertIn("Trình duyệt gửi yêu cầu HTTP", read_document("web.pdf", (SAMPLES / "lap-trinh-web.pdf").read_bytes()))

    def test_docx_and_table(self):
        text = read_document("database.docx", (SAMPLES / "co-so-du-lieu.docx").read_bytes())
        self.assertIn("Khóa ngoại", text)
        self.assertIn("Sinh viên | MaSV", text)

    def test_txt(self):
        text = read_document("network.TXT", (SAMPLES / "mang-may-tinh.txt").read_bytes())
        self.assertIn("DNS phân giải", text)
        self.assertEqual(read_document("vietnam.txt", "Tiếng Việt".encode("utf-16")), "Tiếng Việt")

    def test_pasted_text(self):
        self.assertEqual(validate_text("  dòng một\r\ndòng hai  "), "dòng một\ndòng hai")

    def test_empty(self):
        for name, data in [("empty.txt", b""), ("blank.txt", b"  ")]:
            with self.subTest(name=name), self.assertRaises(DocumentError):
                read_document(name, data)

    def test_invalid(self):
        for name, data in [("bad.pdf", b"invalid"), ("bad.docx", b"invalid"), ("bad.txt", b"\x91"), ("bad.exe", b"no")]:
            with self.subTest(name=name), self.assertRaises(DocumentError):
                read_document(name, data)

    def test_large(self):
        with self.assertRaisesRegex(DocumentError, "60.000"):
            validate_text("a" * 60_001)


class QuizTests(unittest.TestCase):
    def test_option_labels_are_removed_before_display(self):
        values = local_quiz().multiple_choice[0].model_dump()
        for options in (["A. DNS", "B) HTTP", "C: TCP", "D. UDP"],
                        ["A. DNS", "HTTP", "TCP", "D. UDP"]):
            with self.subTest(options=options):
                values["options"] = options
                self.assertEqual(ChoiceQuestion.model_validate(values).options, ["DNS", "HTTP", "TCP", "UDP"])

    def test_duplicate_option_with_partial_label_is_rejected(self):
        quiz = local_quiz()
        values = quiz.multiple_choice[0].model_dump()
        values["options"] = ["A. DNS", "DNS", "TCP", "UDP"]
        quiz.multiple_choice[0] = ChoiceQuestion.model_validate(values)
        with self.assertRaisesRegex(ValueError, "bốn phương án khác nhau"):
            validate_quiz(quiz, SOURCE, QuizSettings(5, "Cơ bản"))

    def test_counts_and_difficulty(self):
        for count in (5, 10, 15, 20):
            with self.subTest(count=count):
                self.assertEqual(QuizSettings(count, "Nâng cao").count, count)
        with self.assertRaises(ValueError):
            QuizSettings(6, "Cơ bản")
        with self.assertRaises(ValueError):
            QuizSettings(5, "Không hợp lệ")

    def test_valid_and_invalid_quizzes(self):
        settings = QuizSettings(5, "Cơ bản")
        validate_quiz(local_quiz(), SOURCE, settings)
        for update in (
            {"evidence": "Đây là trích dẫn không có trong tài liệu."},
            {"options": ["A", "A", "C", "D"]},
            {"prompt": "CÂU kiểm thử số 1!"},
            {"difficulty": "Nâng cao"},
        ):
            with self.subTest(update=update), self.assertRaises(ValueError):
                quiz = local_quiz()
                quiz.multiple_choice[0] = quiz.multiple_choice[0].model_copy(update=update)
                validate_quiz(quiz, SOURCE, settings)
        with self.assertRaisesRegex(ValueError, "Số lượng"):
            validate_quiz(local_quiz(), SOURCE, QuizSettings(10, "Cơ bản"))

    def test_scoring_and_export(self):
        quiz = local_quiz()
        self.assertEqual(grade(quiz, {0: "A", 1: "B", 4: "A"}), (2, 3, 4.0))
        self.assertEqual(grade(Quiz(multiple_choice=[]), {}), (0, 0, None))
        analysis = Analysis(title="DNS", summary=SOURCE, key_points=[SOURCE], terms=[], topics=[])
        self.assertIn(SOURCE, export_analysis(analysis))

    def test_explanation_removes_only_introductory_attribution(self):
        for explanation, expected in (
            ("Tài liệu nêu rõ media query đổi giao diện theo độ rộng màn hình.",
             "Media query đổi giao diện theo độ rộng màn hình."),
            ("Theo tài liệu, DNS phân giải tên miền.", "DNS phân giải tên miền."),
            ("Dựa vào đoạn mô tả về HTML, phần tử h1 là tiêu đề chính.", "Phần tử h1 là tiêu đề chính."),
            ("Tài liệu cho biết rằng: IP nhận diện thiết bị.", "IP nhận diện thiết bị."),
            ("HTTP truyền tài liệu giữa trình duyệt và máy chủ.", "HTTP truyền tài liệu giữa trình duyệt và máy chủ."),
        ):
            with self.subTest(explanation=explanation):
                self.assertEqual(format_explanation(explanation), expected)

    def test_quiz_pdf_preserves_vietnamese_and_allocates_multiple_pages(self):
        import pymupdf

        quiz = local_quiz()
        quiz.multiple_choice[0] = quiz.multiple_choice[0].model_copy(
            update={"explanation": "Tài liệu nêu rõ DNS phân giải tên miền."}
        )
        quiz.multiple_choice *= 4
        quiz.multiple_choice[-1] = quiz.multiple_choice[-1].model_copy(update={"prompt": "Tên miền & thẻ <DNS>?"})
        with pymupdf.open(stream=export_quiz_pdf(quiz), filetype="pdf") as pdf:
            self.assertGreater(pdf.page_count, 1)
            text = "\n".join(page.get_text() for page in pdf)
        self.assertIn("Bộ câu hỏi ôn tập", text)
        self.assertIn("Câu 20. Tên miền & thẻ <DNS>?", text)
        self.assertEqual(text.count("Đáp án: A"), 20)
        self.assertEqual(text.count("Giải thích: DNS phân giải tên miền."), 20)
        self.assertNotIn("Tài liệu nêu rõ", text)
        self.assertNotIn(SOURCE, text)

    def test_required_key(self):
        with patch("services.crew_service.gemini_settings", return_value=("", "gemini-3.5-flash-lite")):
            with self.assertRaisesRegex(StudyError, "Chưa cấu hình khóa Gemini"):
                run_study(SOURCE, QuizSettings(5, "Cơ bản"), self.fail)

    def test_api_error_messages(self):
        for status, message in [("API_KEY_INVALID", "từ chối"), ("429 RESOURCE_EXHAUSTED", "hạn mức"),
                                ("503 UNAVAILABLE", "phản hồi"), ("404 NOT_FOUND", "mô hình")]:
            with self.subTest(status=status):
                self.assertIn(message, friendly_error(RuntimeError(status)))


class CrewConfigurationTests(unittest.TestCase):
    def test_study_accepts_api_key_from_current_session(self):
        configure_crewai()
        analysis = Analysis(title="DNS", summary=SOURCE, key_points=[SOURCE], terms=[], topics=[])
        quiz = local_quiz()
        result = SimpleNamespace(tasks_output=[SimpleNamespace(pydantic=analysis)], pydantic=quiz)

        with (
            patch("services.crew_service.gemini_settings", return_value=("", "gemini-3.5-flash-lite")),
            patch("crewai.LLM") as llm,
            patch("services.crew_service.build_crew") as build,
        ):
            build.return_value.kickoff.return_value = result
            actual = run_study(SOURCE, QuizSettings(5, "Cơ bản"), lambda _: None, api_key=" test-key ")

        self.assertEqual(actual, (analysis, quiz))
        self.assertEqual(llm.call_args.kwargs["api_key"], "test-key")

    def test_two_agents_and_context_without_model_call(self):
        configure_crewai()
        from crewai import BaseLLM, Process

        class ConfigurationLLM(BaseLLM):
            def call(self, *args, **kwargs):
                raise AssertionError("Kiểm thử cấu hình không được gọi mô hình.")

        llm = ConfigurationLLM(model="kiểm tra cấu hình")
        settings = QuizSettings(10, "Cơ bản")
        crew = build_crew(llm, SOURCE, settings, self.fail)
        analysis, quiz = crew.tasks
        self.assertEqual(crew.process, Process.sequential)
        self.assertEqual([agent.role for agent in crew.agents],
                         ["Document Analysis Agent", "Quiz Generation Agent"])
        self.assertEqual([task.name for task in crew.tasks], ["phan_tich_tai_lieu", "tao_cau_hoi"])
        self.assertIs(quiz.context[0], analysis)
        self.assertIs(analysis.response_model, Analysis)
        self.assertIs(quiz.response_model, Quiz)
        self.assertEqual(set(Quiz.model_json_schema()["properties"]), {"multiple_choice"})
        self.assertIn("đúng 10 câu trắc nghiệm", quiz.description)


if __name__ == "__main__":
    unittest.main()

