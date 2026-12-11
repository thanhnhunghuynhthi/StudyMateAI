from crewai import Agent


def create_quiz_agent(llm):
    return Agent(
        role="Quiz Generation Agent",
        goal="Tạo bộ câu hỏi trắc nghiệm tiếng Việt có đáp án, giải thích và căn cứ trong tài liệu gốc.",
        backstory=(
            "Bạn thiết kế bài ôn tập. Bạn dùng phân tích của Agent 1 để bao quát chủ đề, "
            "đối chiếu đáp án với nguồn, soát câu trùng và kiểm tra từng lựa chọn."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=False,
    )

