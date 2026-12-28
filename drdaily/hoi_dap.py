"""Liên kết ở tab Cộng Đồng và câu hỏi thường gặp ở tab Hướng Dẫn."""

TIER_LIST = "https://www.hideoutgacha.com/games/dragon-raja-rerise/tier-list"
DISCORD = "kylonotgram"

FAQ = (
    ("Bắt đầu", (
        ("Cần chuẩn bị gì trước khi chạy?",
         "Cài MuMu, đặt độ phân giải 1280x720 (màn hình ngang), đăng nhập sẵn vào game. Sau đó mở ứng dụng, tick các mục muốn làm rồi bấm "
         "Chạy tất cả. MuMu hoặc game chưa mở thì ứng dụng tự mở."),
        ("Có dùng máy tính làm việc khác trong lúc chạy được không?",
         "Được. Ứng dụng điều khiển thẳng máy ảo, không chiếm chuột và bàn phím. Cứ để MuMu mở, có thể bị cửa sổ khác che."),
        ("Tôi chạm vào game khi đang chạy thì sao?",
         "Ứng dụng tự tạm dừng và hiện thông báo. Bấm Tiếp tục để chạy nốt, hoặc Tạm dừng để tự chơi rồi bấm Chạy tiếp sau."),
        ("Chạy nhiều acc cùng lúc thế nào?",
         "Mỗi bản ứng dụng điều khiển một máy ảo. Chép cả thư mục ứng dụng ra bản thứ hai, xóa mọi thứ trong thư mục data của bản mới "
         "(giữ lại config.json), rồi vào Cài Đặt đổi Số máy ảo MuMu. Hai bản không được trùng số máy ảo."),
        ("Muốn lịch tự chạy mà không phải mở ứng dụng thì làm sao?",
         "Vào Cài Đặt, phần Chạy nền, bật Khởi động cùng Windows và Bấm X thì ẩn xuống khay. "
         "Muốn tắt hẳn thì bấm chuột phải vào biểu tượng cạnh đồng hồ, chọn Thoát hẳn."),
    )),
    ("Kim Cương và an toàn", (
        ("Ứng dụng có tự tiêu Kim Cương không?",
         "Chỉ khi bạn bật Cho phép quy trình có thể tốn Kim Cương trong Cài Đặt. Mục nào có thể tốn đều ghi rõ khi bấm mở rộng, "
         "và Tổng Quan hiện số đã tiêu trong ngày."),
        ("Ứng dụng có nạp tiền thật không?",
         "Không. Ở các màn có bán gói, ứng dụng chỉ chạm vào vùng nhận quà miễn phí. Nếu hộp thanh toán Google Play hiện ra thì nó tự hủy và báo lỗi."),
        ("Dùng ứng dụng có bị khóa acc không?",
         "Không ai bảo đảm được. Ứng dụng chỉ nhìn màn hình và chạm như người chơi, không sửa game, nhưng nhà phát hành có thể không cho phép "
         "công cụ tự động. Hãy tự cân nhắc trước khi dùng."),
        ("Ứng dụng có lấy mật khẩu hay gửi dữ liệu đi không?",
         "Không. Bạn tự đăng nhập trong game. Cài đặt, nhật ký và ảnh màn hình chỉ lưu trong thư mục data trên máy này. "
         "Ứng dụng chỉ hỏi GitHub xem có bản mới không, tắt được trong Cài Đặt. "
         "Trước khi gửi ảnh cho người khác, hãy xem ảnh có lộ tên hoặc UID không."),
    )),
    ("Khi chạy", (
        ("Vì sao có mục bị bỏ qua hoặc ghi đợi giờ mở?",
         "Mục đã xong trong ngày thì không làm lại; ngày mới của game bắt đầu lúc 05:00. Muốn làm lại thì mở rộng mục đó và bấm Chạy mục này. Mục chưa tới giờ, ví dụ Giải Đấu mở lúc 10:00, "
         "sẽ tự chạy khi mở nếu bạn có bật lịch trong Lịch Hẹn; không bật thì tới giờ hãy bấm Chạy tất cả lần nữa."),
        ("Vì sao hẹn giờ mà không tự chạy?",
         "Ứng dụng phải đang mở hoặc chạy nền, máy tính không được ngủ. Muốn chạy bù giờ đã lỡ lúc máy tắt thì bật Lỡ giờ hẹn trong Lịch Hẹn. "
         "Kiểm tra lịch đã bật trong Lịch Hẹn, giờ có dạng 05:10, "
         "và không có lượt nào đang tạm dừng."),
        ("Không thấy Đối Kháng Hội, Đấu Trường Bàn Tròn, Thí Luyện Kiếm Vực hoặc Ngày Tự Do trong danh sách?",
         "Các mục này chỉ hiện vào ngày mở: Đối Kháng Hội thứ 3, 5, 7; Đấu Trường Bàn Tròn thứ 2, 4, 6, 7; Thí Luyện Kiếm Vực thứ 4 và thứ 7; Ngày Tự Do và vòng liên server chủ nhật. "
         "Cài đặt của chúng luôn nằm ở tab Lối Chơi Hạn Giờ."),
        ("Làm sao bỏ qua một mục trong lượt này?",
         "Bấm nút ⏭ bên cạnh mục đó ở Tổng Quan. Mục chỉ bị bỏ trong lượt đang chạy. Muốn bỏ hẳn thì bỏ tick trong tab của nó."),
    )),
    ("Khi báo lỗi", (
        ("Một mục báo lỗi thì làm gì?",
         "Mở rộng mục đó, bấm Xem ảnh lỗi để biết game đang dừng ở màn nào. Đưa game về sảnh rồi bấm Chạy mục này. "
         "Mục có thể tốn Kim Cương thì xem trong game đã mua gì chưa trước khi chạy lại."),
        ("Hay bấm trượt hoặc báo không thấy hình?",
         "Vào Cài Đặt giảm Tốc độ thao tác một mức, đóng bớt chương trình nặng, và chắc chắn MuMu đang ở 1280x720. "
         "Game vừa cập nhật giao diện thì hình mẫu có thể đã cũ, hãy báo cho mình."),
        ("Không kết nối được máy ảo?",
         "Kiểm tra Số máy ảo MuMu trong Cài Đặt (máy đầu tiên là 0), đợi MuMu vào hẳn màn hình chính, rồi khởi động lại MuMu. "
         "Phần mềm khác dùng adb cũng có thể giành kết nối."),
        ("Góc trái hiện Lực chiến: ???",
         "Ứng dụng chưa đọc được sảnh. Để game ở sảnh rồi mở lại ứng dụng. Đang bật Che người chơi trong Cài Đặt thì chỗ này hiện số máy MuMu."),
    )),
    ("Cài đặt", (
        ("Đổi máy hoặc chia sẻ cài đặt cho bạn bè thế nào?",
         "Cài Đặt, phần Cấu hình: bấm Xuất ra tệp, rồi bấm Nhập từ tệp ở máy kia. Số máy ảo, tên và avatar không đi theo tệp."),
        ("Cập nhật bản mới thế nào?",
         "Bản exe tự tải bản mới và cài khi ứng dụng đang ẩn và rảnh, hoặc lúc bạn thoát. Muốn cài ngay thì vào Cài Đặt, phần Phiên bản. "
         "Cài đặt nằm trong thư mục data cạnh tệp exe và được giữ nguyên."),
        ("Đổi nhầm cấu hình thì lấy lại ra sao?",
         "Trong phần Cấu hình, chọn Trước lần đổi gần nhất rồi bấm Dùng."),
    )),
)
