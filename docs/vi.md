# Bắt đầu với Mobile Design Factory

[README tiếng Anh](../README.md) · [Hướng dẫn đầy đủ](guide.md) · [Claude Desktop](claude-desktop.md)

MDF giúp bạn thử nhiều cách hoàn thành cùng một tác vụ, chọn phương án phù hợp rồi dựng prototype SwiftUI hoặc Jetpack Compose trong thư mục riêng. MDF đọc dự án gốc và lưu dữ liệu thiết kế trên máy.

## Thử ngay với dữ liệu mẫu

[Xem 16 concept thắng hoặc đồng hạng](winners.md). Điểm là trung bình các màn trong từng lượt chấm mù của một người. Điểm bản sắc được tính riêng.

Để dùng 1.1.0-dev.21, mở Terminal tại thư mục mã nguồn, dùng Python 3.12 trở lên có SQLite FTS5 và chạy `python3 scripts/package.py`. Nếu đã cài cả hai plugin, dùng `python3 scripts/install.py update --host both`. Với Claude Desktop, chạy `python3 scripts/desktop.py` rồi mở thư mục MDF-Desktop-1.1.0-dev.21 trong phiên Code Local.

```sh
python3 scripts/studies.py
open reports/Concepts.html
```

Thử chọn **30 min → Orchard → Save walk**. Chuyển sang Ledger hoặc Tasks để xem hai ví dụ tiếng Việt. Các lựa chọn trên bảng mẫu chỉ tồn tại khi trang đang mở.

## Cài đặt và sử dụng

Nếu máy đã có cả hai CLI, chạy các lệnh dưới đây. Bạn có thể thay `both` bằng `codex` hoặc `claude` để cài riêng.

```sh
python3 scripts/install.py install --host both
export PATH="$HOME/.local/bin:$PATH"
mdf doctor
```

Mở phiên mới trong dự án. Với Claude Code, gọi `/mdf:design`. Với Codex, yêu cầu dùng skill `mdf-design`.

> Dùng MDF ở Guided Mode. Phân tích dự án này và đề xuất ba hướng UX khác nhau. Giữ nguyên nghiệp vụ, ưu tiên giao diện native, hiện đại và tối giản. Trả lời bằng tiếng Việt. Chờ tôi chọn trước khi dựng prototype.

Dùng `mdf resume` để tiếp tục và `mdf review` để xem ảnh, ghim nhận xét hoặc duyệt phiên bản. Lệnh `mdf backup` sao lưu tất cả dự án trong vùng dữ liệu hiện tại. Giữ riêng URL của Studio, bản sao lưu và bản xuất HTML đầy đủ. Dùng `mdf export --redact` để xuất số liệu tóm tắt.

## Kiểm tra Mobbin trước khi thu thập tham chiếu

Từ bản 1.0.1, MDF yêu cầu Codex hoặc Claude Code kiểm tra Mobbin MCP trong phiên đang dùng. Nếu chưa cài, MDF hỏi bạn có muốn cài hoặc bật MCP. Nếu chưa đăng nhập, MDF đề nghị kết nối tài khoản. Khi gói hiện tại không cho phép dùng Mobbin, bạn có thể đổi tài khoản hoặc chọn **Bỏ qua Mobbin cho lần nghiên cứu này**. MDF không tự nâng cấp gói hay tự thử lại truy vấn tính phí.

Sau khi bạn chọn bỏ qua, MDF dùng ảnh sản phẩm công khai, Apple HIG, Material Design hoặc ảnh bạn cho phép sử dụng. Nếu chưa có câu trả lời, MDF vẫn chờ kể cả khi mở lại phiên. Lựa chọn này không áp dụng cho dự án sau.
