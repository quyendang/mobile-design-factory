# 1.1.0-dev.28 · Dọn máy ảo sau khi dùng

- Mỗi lần render iOS, MDF tạo một simulator riêng tên `MDF-<run>-<máy>`. Trước đây MDF chỉ tắt nó sau khi chụp nên mỗi run để lại một máy (khoảng 1–3 GB). Giờ MDF tắt rồi xoá simulator ngay sau mỗi lần render.
- `mdf finish` xoá mọi simulator còn sót của run đó, kể cả máy từ lần render bị ngắt giữa chừng, và báo số máy đã xoá trong `simulatorsRemoved`. Simulator của run khác và máy của bạn không bị đụng tới.
- Android: emulator vẫn bị tắt sau mỗi lần chụp. Skill dặn dùng lại một AVD MDF chung thay vì tạo AVD mới cho mỗi dự án.

# 1.1.0-dev.27 · Critic chọn theo điều người dùng muốn mở mỗi ngày

- Bỏ luật xếp hạng "trả lời nhanh nhất, đọc ít nhất, bản sắc chỉ phá hòa". Critic giờ xét vẻ đẹp và độ rõ cùng lúc, ưu tiên một điểm nhấn mang chính câu trả lời (con số chính, việc cần làm trước, cây cần nhận ra) trên bề mặt hoàn thiện, nhẹ.
- Sơ đồ hoặc bản đồ chỉ lặp lại nơi chốn mà danh sách đã nêu là trang trí, trừ khi việc là tìm hoặc đi đường. Thước đo cần chú thích mới đọc được là chi phí. Nền tối nặng cho thao tác lướt ban ngày xếp dưới bề mặt sáng rõ ngang bằng.
- Danh sách trơn trả lời nhanh nhưng giống mọi app tiện ích thua hướng trả lời nhanh ngang mà nhận ra ngay là sản phẩm này. Chữ bị cắt, xuống dòng, khoảng trống là lỗi sửa được, không đủ để xếp hướng mạnh dưới hướng yếu.
- Chấm lại 4 nhánh S13–S14 (cùng ảnh): critic cũ chọn đúng hướng người dùng chấm cao nhất 1/4, hạng trung bình 2,25/3; critic mới 2/4, hạng trung bình 1,75/3. Luật viết sau khi đã biết điểm nên đây là kết quả trong mẫu; còn trượt S14 dev.24 (vẫn chọn focus nền tối).

# 1.1.0-dev.26 · Sáng tạo có giới hạn rõ ràng

Điều tra 4 agent (2 Claude, 2 Codex) cho thấy điểm S13 thấp vì: benchmark chấm bản nháp thay cho bản hoàn thiện, MDF chọn một ý tưởng UX trước rồi chỉ đổi giao diện quanh nó, luật giấy tờ tăng (SKILL.md 561 → 2.577 từ), hạn ngạch gu biến gu thành phụ kiện, và luật research mâu thuẫn với critic. Dev.26 giữ luật bảo vệ kết quả, hạ luật giấy tờ thành gợi ý. Run cũ giữ luật cũ (`creativePolicy`).

- Luật cứng giữ nguyên: dựng thật và qua hành trình, ràng buộc của bạn, ba hướng khác nhau trên ảnh, tham chiếu có nguồn, bạn chọn hướng, component đúng nền tảng, khả năng tiếp cận cơ bản.
- Gu là nguồn ý tưởng, không còn hạn ngạch "theo ít nhất 2 đặc điểm". Hướng nào dùng đặc điểm thì nói nó giúp màn hình rõ hơn ở đâu; hướng có thể bỏ qua gu.
- Android phải khác bố cục thật: `platforms.android.differs` nêu ít nhất một khác biệt bố cục hoặc điều hướng so với iOS. Bảng component chỉ khai vai trò có trên màn. Critic coi Android giữ nguyên bố cục iOS chỉ đổi component là bản sao.
- Ba hướng được xuất phát từ các concept UX khác nhau (`concept` trong mỗi hướng); chọn hướng nào thì dựng concept của hướng đó.
- Mỗi hướng (và mỗi nền tảng) được dựng lại một lần sau khi xem ảnh, trước bước so sánh.
- `basis` chỉ bắt buộc domain và personality. Route bản sắc là điểm xuất phát, ảnh dựng được phép đổi nó. Tỉ lệ tham chiếu khác chủ đề thành khuyến khích.
- Minh họa có chức năng (cây để nhận ra cây, món ăn để chọn) được khuyến khích; critic tính nó là bản sắc. Cảnh báo màu và luật critic chấp nhận màu mà chủ đề sản phẩm giải thích (app cây có thể xanh lá). Research và critic cùng một quan điểm về ẩn dụ: chỉ dùng khi giúp đọc nhanh hơn.

# 1.1.0-dev.25 · Gu chung, hai nền tảng, Review Studio mới

- Gu dùng chung cho mọi dự án ở `taste.json` trong MDF_HOME (`.mdf/taste.json` của dự án hoặc MDF_TASTE_FILE vẫn ghi đè). Lệnh mới `mdf taste show|save|confirm`. Agent khảo sát 4–5 màn Mobbin của mọi app bạn thích, không lọc theo chủ đề, rút ra đặc điểm lặp lại ở ít nhất 3 app (kèm link). Đặc điểm chỉ có hiệu lực khi bạn xác nhận.
- Với đặc điểm đã xác nhận, mọi hướng phải khai `taste`: theo ít nhất hai đặc điểm, hoặc nói rõ vì sao khác gu; tất cả trừ một hướng phải theo gu. Critic không thấy gu.
- Bỏ danh sách 18 app cố định trong `research-plan.json`; app cùng chủ đề vẫn đến từ bước research như dev.23.
- Mặc định thiết kế cả iOS và Android cho app mới hoặc dự án có cả hai (`--platforms ios` để giới hạn). Mỗi hướng có lớp chung (nội dung, cấu trúc, mã hóa dữ liệu, câu chữ, màu thương hiệu) và lớp riêng từng nền tảng (điều hướng, chữ, icon, bề mặt, chuyển động), cùng bảng vai trò → component cho từng control. CLI từ chối dùng component của nền tảng này cho nền tảng kia (ví dụ thanh tab Liquid Glass trên Android) và kiểm tra component đã khai có trong mã đã dựng.
- Mỗi hướng dựng SwiftUI trên iOS rồi Compose trên Android (`--direction ID@android`), cùng hành trình. Critic chấm thêm `platformFit`: hợp iOS, hợp Material 3, có còn là một sản phẩm. `render --os` thêm 27.0.
- Duyệt một lần cho cả hai: implementation-spec có phần Android riêng (mã Compose, ảnh, bảng component), quy tắc trong CLAUDE.md/AGENTS.md dặn không chép màn hình của nền tảng này sang nền tảng kia.
- Review Studio thiết kế lại: nền trung tính, sáng/tối (theo hệ thống hoặc nút ◐), ảnh là trung tâm. Tab mới "Chọn hướng": mỗi hướng một hàng, các màn iOS và Android đặt cạnh nhau, thanh trượt cỡ ảnh, so sánh 2 hướng, bấm ảnh để phóng to, ý kiến critic thu gọn ở cuối, nút "Chọn hướng này" ghi lựa chọn đúng run và revision. `mdf review` tự mở trình duyệt (`--no-open` để chỉ in link).
- Giới hạn: Android được kiểm ở bước dựng hướng; prototype đầy đủ và vòng QA cuối vẫn chạy trên iOS.

# Release notes

## 1.1.0-dev.24 · Development preview

- The visual critic treats a borrowed paper object (receipt, ticket, ledger, stamp card, notebook rules, or serif type on warm paper with one muted accent) as a model habit, credited only when it makes the task faster to read. Native system structure no longer counts as missing identity: identity comes from the product's own content, wording and data encoding.
- When recommending a direction, the critic ranks first by how fast each task screen answers its question, then by visual finish, with identity breaking ties.
- The agent presents directions in rendered order without a "recommended" label, and gives the critic's pick last as one reviewer's opinion, with the `mdf calibration` agreement rate.
- `research-plan.json` adds a `crafted` query: search Mobbin for screens solving a similar interaction in Fi, Gentler Streak, Withings Health Mate, Alan, Tiimo, Fiverr, Meetup, Corner, Future Pro, Structured, Brainly, Apple Books, Crumbl Cookies, WhatsApp, Bevel, Apple Maps, Luma and AllTrails. It is a suggestion, not a gate.

## 1.1.0-dev.23 · Development preview

- Each reference records `domain`: `direct` (the same kind of product), `adjacent` (another kind solving the same interaction) or `outside` (an unrelated field whose objects, rituals or materials suit the product, such as tickets, menus, field notes or games).
- Outside quick mode, at least 30% of references come from adjacent or outside domains, at least one is outside, and at least one DNA mapping cites an outside reference. Quick mode only needs the labels.
- `research-plan.json` suggests two or three distant fields to search, and `coverage.json` counts references by domain. "Chia hóa đơn" and "chia bill" briefs are recognised as expense splitting.
- These rules apply to new runs only.

## 1.1.0-dev.22 · Development preview

- `mdf prefer` accepts `choice` as `a`, `b` or `none`, as the skill describes, and still accepts a reference ID. The choice is stored as the reference ID.

## 1.1.0-dev.21 · Development preview

- `mdf constraints` records what the brief allows: light and/or dark appearance, colors ruled out and other hard requirements. Directions with a palette close to a ruled-out color are rejected, and renders and the test matrix use only the allowed appearances.
- `mdf prefer` records your choices between pairs of real reference screens (at least four pairs), or a skip you chose. Each direction explains in `basis.preference` how it follows them. The critic never sees this data.
- With several rendered directions you always choose, in auto mode too. The critic only recommends. `direction.json` keeps its recommendation and `mdf calibration` reports how often it matched your choice. The skill can ask a second critic from a different model family when the host has one.
- These rules apply to new runs only. Existing runs keep their workflow.

## 1.1.0-dev.20 · Development preview

- After final approval the skill reports the spec and project rule files, then asks whether to implement the design in the project now. It writes production code only after you agree. The CLI is unchanged.

## 1.1.0-dev.19 · Development preview

- Final review approval, from the CLI or Studio, now writes the implementation spec and a marked rule block pointing to it into the project's CLAUDE.md and AGENTS.md. Existing files are updated; when neither exists, both are created. A later approval replaces the block, and nothing else in those files changes.
- `mdf finish --handoff` also works on a run that is already finished.

## 1.1.0-dev.18 · Development preview

- `mdf finish --handoff` now writes `implementation-spec.md`: the selected concept, visual direction, product identity, consistency rules, tokens, controls, journey and absolute paths to the approved lab source and screenshots, with implementation rules and a side-by-side screenshot check. `handoff.json` keeps its existing fields and adds `spec`, `source`, `screenshots` and `files`.
- The skill gains an implementation section, so production code follows the approved design: read the spec and lab source first, map each lab control to a project component and compare real screens with approved captures before reporting a match.

## 1.1.0-dev.17 · Development preview

- Explore multiple SwiftUI and Jetpack Compose directions, check product identity across screens and review native runtime captures.
- Review one direction at a time with `--individual-review`. Use `--selection-review` to assess visual appeal, support for the task and product identity separately.
- Opt into `--finalist-review` to lock the initial selection and compare two candidates on the same screens. Guided mode leaves the choice to you.
- [Browse the blind review gallery](docs/winners.md) for examples and scoring context.

## 1.0.1 · Mobbin access

- Check the active host before accepting live references in Guided, Auto and Quick.
- Ask about setup, sign-in or alternative sources when access is unavailable. Preserve the pending question across restarts.
- Require an explicit skip for the current research or at least one inspected Mobbin screen. Preserve older completed research.

## 1.0.0 · First public release

- Explore native mobile workflows with one local CLI and plugins for Codex and Claude Code.
- Start with an English walkthrough, compare three ways to choose a walk and inspect the selected flow in Review Studio.
- Generate SwiftUI or Jetpack Compose prototypes in isolated labs. Record runtime screens, inspect changes and preserve decisions across sessions.
- Use project-scoped memory, optional global preferences, local backups and redacted report exports.
- Prepare an isolated project folder for compatible Claude Desktop coding sessions.

The source and release bundle are available under the MIT license. External reference pages and third-party services retain their own terms.
