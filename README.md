# Cassell Assistant

Ứng dụng Windows tự làm daily **Dragon Raja: Thức Tỉnh** trên giả lập MuMu. Ứng dụng nhìn màn hình máy ảo và chạm như người chơi; không chiếm chuột, bàn phím và không sửa game.

> Công cụ làm riêng, không liên quan tới nhà phát hành game. Nhà phát hành có thể không cho phép công cụ tự động, hãy tự cân nhắc trước khi dùng.

## Cần có

- Windows 10 hoặc 11, 64-bit.
- MuMu đã cài game, độ phân giải **1280x720** (màn hình ngang), đã đăng nhập sẵn.

## Cài đặt

1. Tải `CassellAssistant.exe` ở mục **Releases** của kho này.
2. Đặt vào một thư mục riêng, ví dụ `D:\CassellAssistant`. Đừng đặt trong Program Files: ứng dụng cần ghi thư mục `data` cạnh tệp exe.
3. Mở tệp exe. Lần đầu mất vài giây. Exe chưa có chữ ký số nên Windows có thể cảnh báo.

Không cần cài Python.

## Bắt đầu

**Mới cài thì mọi tính năng đều tắt.** Ứng dụng không làm gì cho tới khi bạn bật.

1. Vào **Cài Đặt**, kiểm tra **Số máy ảo MuMu** (máy đầu tiên là 0).
2. Mở từng tab, tick những mục bạn muốn. Bấm vào một mục để xem nó làm gì và chỉnh tùy chọn.
3. Về **Tổng Quan**, bấm **Chạy tất cả**. MuMu hoặc game chưa mở thì ứng dụng tự mở.

Chạm vào game khi đang chạy thì ứng dụng tự tạm dừng.

## Tính năng

| Tab | Làm được gì |
| --- | --- |
| **Nhiệm Vụ** | Trợ Lý Học Viện, càn quét, các lượt miễn phí, Odin, Giải Đấu, Ủy Thác, nhận Tín Chỉ |
| **Phúc Lợi** | Lì Xì Hội, thư, quà miễn phí hằng ngày, Cây Thần Anh Đào |
| **Shop** | Mua Tinh Hạch Hồn Khí, Chứng Nhận Đối Kháng, Thư Duyên Phận theo số lượng bạn đặt |
| **VIP** | Quà của thẻ đang có, Đá Thể Lực, Đá Tập Luyện |
| **Nâng Cao** | Xưởng Gia Công, KH Nguyên Tố, Hư Cảnh Mê Vực, dùng hết Thể Lực |
| **Sự Kiện** | Roll Đá Triết Gia miễn phí |
| **PvP** | Sóng Gió Học Viện, Tranh Bá Đỉnh Cao, Đối Kháng Vô Song |
| **Thám Hiểm** | Cao Tốc Tuần Hoàn, cốt truyện ải khó, vượt ải Hư Cảnh |
| **Lối Chơi Hạn Giờ** | Thí Luyện Kiếm Vực, Đối Kháng Hội, Ủy Thác Đấu Trường Bàn Tròn, Ngày Tự Do, Ngày Tự Do Liên Server, Ai Là Gián Điệp, Lớp Học Tư Bản |

## Tự chạy theo lịch

- **Lịch Hẹn:** lịch hằng ngày chạy hai giờ mỗi ngày; Thám Hiểm có lịch riêng theo thứ. **Lỡ giờ hẹn** sẽ chạy bù khi máy bật lại, sau số phút bạn chọn, trong cùng ngày game (ngày mới lúc 05:00).
- **Cài Đặt, Máy ảo** (mặc định tắt): đóng cửa sổ quản lý MuMuPlayer sau khi mở được Android device; xong việc thì tắt Android device do ứng dụng mở; xong việc mà không còn cửa sổ nào khác thì tắt máy tính (đếm ngược 60 giây, hủy được).
- **Cài Đặt, Chạy nền:** bấm X thì ẩn xuống khay hệ thống, và khởi động cùng Windows. Bấm chuột phải vào biểu tượng cạnh đồng hồ, chọn **Thoát hẳn** để tắt.

Máy phải bật, đã đăng nhập Windows và không ngủ thì lịch mới chạy.

## Kim Cương

- Ứng dụng không chạy các mục có thể tốn Kim Cương cho tới khi bạn bật **Cho phép quy trình có thể tốn Kim Cương** trong Cài Đặt.
- Trợ Lý Học Viện mua theo cấu hình bạn đặt **trong game**, hãy xem lại cấu hình đó trước khi bật.
- Ứng dụng không nạp tiền. Ở các màn có bán gói, nó chỉ chạm vào vùng nhận quà miễn phí.

## Cập nhật

- **Cài Đặt, Phiên bản** có nút kiểm tra bản mới và công tắc tự cập nhật (mặc định tắt).
- Khi bật, ứng dụng tìm bản mới sau khi mở và mỗi 6 giờ, tự tải, đối chiếu mã SHA-256 và chạy thử. Bản mới được cài khi ứng dụng đang ẩn và rảnh, hoặc lúc bạn thoát; không bao giờ cài giữa lượt chạy.
- Cài tay: thoát hẳn ứng dụng, tải exe mới ở Releases và chép đè lên tệp cũ.
- Cài đặt trong thư mục `data` luôn được giữ nguyên.

## Chạy từ mã nguồn

Mã nguồn công khai trong kho này. Cần Windows và Python 3.13 (hoặc 3.x gần nhất).

```
run.bat
```

Lần đầu `run.bat` tự tạo môi trường `.venv` và cài thư viện trong `requirements.txt`. Muốn đóng gói exe thì chạy `xuat_exe.bat`. Ghi chú cho người phát triển nằm trong `PHAT_TRIEN.md`.

## Dữ liệu

Cài đặt, nhật ký và ảnh màn hình khi lỗi chỉ lưu trong thư mục `data` trên máy bạn. Ứng dụng chỉ kết nối GitHub khi bạn bấm kiểm tra bản mới hoặc bật tự cập nhật. Trước khi gửi ảnh cho người khác, hãy xem ảnh có lộ tên hoặc UID không.

## Khi gặp lỗi

Nhật ký 14 ngày gần nhất nằm trong `data\logs`, mở nhanh bằng nút **Mở thư mục nhật ký** ở trang Nhật ký. Game kẹt ở màn lạ thì ứng dụng tự mở lại game rồi chạy tiếp.

Mở mục bị lỗi, bấm **Xem ảnh lỗi** để biết game dừng ở màn nào, đưa game về sảnh rồi bấm **Chạy mục này**. Hay bấm trượt thì giảm **Tốc độ thao tác**. Các câu hỏi khác có trong tab **Hướng Dẫn**.
