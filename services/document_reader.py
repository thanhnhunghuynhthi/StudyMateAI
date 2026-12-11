"""Đọc tài liệu học tập từ một nguồn duy nhất, giữ nội dung theo thứ tự."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

MAX_BYTES = 10 * 1024 * 1024
MAX_CHARS = 60_000
MAX_PAGES = 200


class DocumentError(ValueError):
    pass


def validate_text(text: str) -> str:
    text = text.strip().replace("\r\n", "\n")
    if not text:
        raise DocumentError("Tài liệu không có văn bản. Nếu là PDF quét ảnh, hãy nhận dạng chữ trước.")
    if "\x00" in text:
        raise DocumentError("Tài liệu chứa dữ liệu nhị phân thay cho văn bản.")
    if len(text) > MAX_CHARS:
        raise DocumentError("Tài liệu vượt 60.000 ký tự. Hãy chia thành các phần nhỏ hơn.")
    return text


def read_document(name: str, data: bytes) -> str:
    extension = Path(name).suffix.lower()
    if extension not in {".pdf", ".docx", ".txt"}:
        raise DocumentError("Chỉ hỗ trợ các tệp PDF, DOCX và TXT.")
    if not data:
        raise DocumentError("Tệp tải lên đang rỗng.")
    if len(data) > MAX_BYTES:
        raise DocumentError("Tệp vượt giới hạn 10 MB.")

    try:
        if extension == ".pdf":
            import pymupdf

            with pymupdf.open(stream=data, filetype="pdf") as document:
                if not document.is_pdf or document.needs_pass:
                    raise DocumentError("Cần một tệp PDF hợp lệ và không khóa bằng mật khẩu.")
                if len(document) > MAX_PAGES:
                    raise DocumentError("PDF vượt 200 trang. Hãy chia thành các tệp nhỏ hơn.")
                text = "\n\n".join(page.get_text(sort=True) for page in document)
        elif extension == ".docx":
            from docx import Document
            from docx.table import Table

            with ZipFile(BytesIO(data)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 50 * 1024 * 1024:
                    raise DocumentError("Dung lượng giải nén của DOCX vượt 50 MB.")
            blocks = []
            for block in Document(BytesIO(data)).iter_inner_content():
                if isinstance(block, Table):
                    blocks.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
                else:
                    blocks.append(block.text)
            text = "\n".join(blocks)
        else:
            encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            text = data.decode(encoding)
    except DocumentError:
        raise
    except UnicodeError:
        raise DocumentError("Hãy lưu tệp TXT dưới dạng UTF-8 hoặc UTF-16 có BOM.") from None
    except Exception:
        raise DocumentError("Không đọc được tài liệu. Hãy kiểm tra định dạng và thử lại.") from None

    return validate_text(text)

