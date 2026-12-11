# StudyMate AI

StudyMate AI là ứng dụng Streamlit hỗ trợ ôn tập từ tài liệu PDF, DOCX, TXT hoặc văn bản nhập trực tiếp. Hai agent dùng Gemini phối hợp để tóm tắt tài liệu và tạo bài trắc nghiệm. Người học có thể làm bài, xem điểm và tải câu hỏi kèm đáp án dưới dạng PDF.

## Cách chạy trên Windows

Cài **Python 3.13 64-bit** và mở PowerShell tại thư mục chứa `app.py`.

1. Cài thư viện.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Chạy ứng dụng.

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
   ```

Mở [StudyMate AI](http://127.0.0.1:8501). Nếu thấy mục **Kết nối Gemini**, nhập khóa ngay trên giao diện. Tải [tài liệu mẫu](sample_documents/mang-may-tinh.txt) và bấm **Bắt đầu phân tích**. Nhấn `Ctrl+C` để dừng ứng dụng.
