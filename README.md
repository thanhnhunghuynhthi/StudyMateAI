# StudyMate AI

StudyMate AI chuyển tài liệu học tập thành bộ ôn tập bằng tiếng Việt. Ứng dụng hỗ trợ tệp PDF, DOCX, TXT và văn bản nhập trực tiếp.

CrewAI điều phối hai AI agent sử dụng Gemini. Agent thứ nhất phân tích tài liệu và tóm tắt kiến thức trọng tâm. Agent thứ hai dựa trên kết quả phân tích để tạo câu hỏi trắc nghiệm, đáp án và lời giải thích.

## Cách chạy trên Windows

Cài **Python 3.13 bản 64-bit**, sau đó mở CMD, PowerShell hoặc terminal trong VS Code tại thư mục `StudyMateAI` chứa tệp `app.py`.

1. Tạo môi trường ảo và cài các thư viện.

   ```bat
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Chạy ứng dụng.

   ```bat
   .\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
   ```

3. Mở [StudyMate AI](http://127.0.0.1:8501) trên trình duyệt. Nếu ứng dụng hiện mục **Kết nối Gemini**, nhập khóa API ngay trên giao diện. [Lấy khóa Gemini](https://aistudio.google.com/apikey).

Để dừng ứng dụng, nhấn `Ctrl+C` trong terminal đang chạy.

## Dùng thử

1. Tải [tài liệu mẫu](sample_documents/mang-may-tinh.txt) lên ứng dụng hoặc dán văn bản cần ôn tập.
2. Chọn số câu hỏi và mức độ, rồi bấm **Bắt đầu phân tích**.
3. Đọc bản tóm tắt và trả lời tất cả câu hỏi để bật nút **Nộp bài**. Sau khi nộp, xem điểm và lời giải thích cho từng câu hoặc tải câu hỏi, đáp án và lời giải thích dưới dạng PDF.
