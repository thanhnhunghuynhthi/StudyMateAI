from crewai import Agent


def create_document_agent(llm):
    return Agent(
        role="Document Analysis Agent",
        goal="Phân tích tài liệu học tập và chuyển giao bản tóm tắt có cấu trúc bằng tiếng Việt.",
        backstory=(
            "Bạn biên tập tài liệu học tập. Bạn giữ đúng phạm vi nguồn, hệ thống hóa kiến thức "
            "theo chủ đề và giải nghĩa thuật ngữ dựa trên chính tài liệu."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=False,
    )

