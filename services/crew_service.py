"""Điều phối phân tích và tạo câu hỏi bằng CrewAI."""
import os
from pathlib import Path

from dotenv import dotenv_values

from models import Analysis, Quiz
from services.quiz import validate_quiz

DEFAULT_MODEL = "gemini-3.5-flash-lite"
PROJECT = Path(__file__).resolve().parents[1]


def configure_crewai():
    os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
    os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
    os.environ.setdefault("OTEL_SDK_DISABLED", "true")

class StudyError(RuntimeError):
    pass


def gemini_settings():
    file_values = dotenv_values(PROJECT / ".env")
    key = (os.environ.get("GEMINI_API_KEY") or file_values.get("GEMINI_API_KEY") or "").strip()
    model = (os.environ.get("GEMINI_MODEL") or file_values.get("GEMINI_MODEL") or DEFAULT_MODEL).strip()
    return key, model.removeprefix("gemini/") or DEFAULT_MODEL


def friendly_error(error):
    detail = str(error).casefold()
    if any(value in detail for value in ("api_key_invalid", "api key not valid", "unauthenticated", "401", "403", "permission_denied")):
        return "Gemini từ chối xác thực hoặc quyền truy cập. Hãy kiểm tra khóa và dự án Google AI Studio."
    if "429" in detail or "resource_exhausted" in detail:
        return "Gemini đã đạt giới hạn yêu cầu hoặc hạn mức. Hãy kiểm tra hạn mức rồi thử lại."
    if "404" in detail or "not_found" in detail:
        return "Gemini không tìm thấy mô hình. Hãy kiểm tra GEMINI_MODEL trong tệp .env."
    if any(value in detail for value in ("timeout", "connection", "503", "unavailable")):
        return "Không nhận được phản hồi từ Gemini. Hãy kiểm tra kết nối rồi thử lại."
    if any(value in detail for value in ("guardrail", "validation error", "json")):
        return "Kết quả AI chưa đạt kiểm tra dữ liệu. Hãy thử lại, giảm số câu hoặc dùng nguồn chi tiết hơn."
    return "Không thể hoàn thành yêu cầu AI. Hãy kiểm tra cấu hình, kết nối và nội dung tài liệu rồi thử lại."


def build_crew(llm, document, settings, on_step):
    from crewai import Crew, Process

    from agents.document_agent import create_document_agent
    from agents.quiz_agent import create_quiz_agent
    from tasks.analysis_task import create_analysis_task
    from tasks.quiz_task import create_quiz_task

    def analysis_done(output):
        if not isinstance(output.pydantic, Analysis):
            raise StudyError("Agent 1 chưa trả về bản phân tích đúng cấu trúc. Hãy thử lại.")
        on_step("Agent 1 đã hoàn thành.")
        on_step("Đang chuyển kết quả cho Agent 2.")

    document_agent = create_document_agent(llm)
    quiz_agent = create_quiz_agent(llm)
    analysis_task = create_analysis_task(
        document_agent,
        on_start=lambda: on_step("Agent 1 đang phân tích tài liệu."),
        callback=analysis_done,
    )
    quiz_task = create_quiz_task(
        quiz_agent, analysis_task, document, settings,
        on_start=lambda: on_step("Agent 2 đang tạo câu hỏi ôn tập."),
    )
    return Crew(
        agents=[document_agent, quiz_agent],
        tasks=[analysis_task, quiz_task],
        process=Process.sequential,
        verbose=False,
        memory=False,
        tracing=False,
    )


def run_study(document, settings, on_step, *, api_key=""):
    configured_key, model = gemini_settings()
    key = api_key.strip() or configured_key
    if not key:
        raise StudyError("Chưa cấu hình khóa Gemini. Hãy nhập khóa trên giao diện hoặc đặt GEMINI_API_KEY.")

    configure_crewai()
    try:
        from crewai import LLM

        llm = LLM(model=f"gemini/{model}", api_key=key, temperature=0.2, timeout=120)
        crew = build_crew(llm, document, settings, on_step)
        result = crew.kickoff(inputs={"document": document})
        analysis = result.tasks_output[0].pydantic
        quiz = result.pydantic
        if not isinstance(quiz, Quiz):
            raise StudyError("Agent 2 chưa trả về bộ câu hỏi đúng cấu trúc. Hãy thử lại.")
        try:
            validate_quiz(quiz, document, settings)
        except ValueError as error:
            raise StudyError(f"Bộ câu hỏi chưa đạt yêu cầu. {error}") from None
    except StudyError:
        raise
    except Exception as error:
        raise StudyError(friendly_error(error)) from None
    on_step("Hoàn thành xử lý.")
    return analysis, quiz

