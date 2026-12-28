# Cassell Assistant: ghi chú phát triển

Hướng dẫn sử dụng nằm ở `README.md`.

Tự động chạy daily **Dragon Raja: Thức Tỉnh** trên MuMu. Mở bằng `run.bat`.

Cần: MuMu chạy game ở 1280x720, Python 3.13.

## Chạy

- **Chạy tất cả** chạy mọi mục đang bật. Mục hôm nay đã xong thì bỏ qua, trừ mục ghi "làm lại mỗi lần chạy".
- Giải Đấu mở lúc 10:00. Chạy sớm hơn thì mục này được bỏ qua kèm dòng nhật ký, các mục khác vẫn chạy. Đánh xong Giải Đấu thì ứng dụng nhận lại thưởng Tín Chỉ, dù hôm nay đã nhận trước đó (`"then"` trong tệp quy trình).
- **Dừng** giữa chừng thì nút đó đổi thành **Chạy tiếp**: làm nốt các mục chưa xong, mục đang dở làm lại từ đầu. **Dừng hẳn** thì bỏ lượt đó.
- **Bạn chạm vào game** khi đang chạy thì ứng dụng tạm dừng và hiện popup. **Tiếp tục** chạy nốt; **Tạm dừng** giữ ứng dụng đứng yên, sau đó bấm **Chạy tiếp** hoặc **Dừng hẳn** trong ứng dụng. Trong lúc đó lịch hẹn và sự kiện theo giờ không tự chạy.
- **Nút hỗ trợ nổi của game** (mặt mèo, mỗi lần mở game lại nằm đè lên Nạp) là cửa sổ Android riêng: trước mỗi cú bấm gần mép, ứng dụng đọc vị trí của nó và kéo đi nếu nó che (`_clear_support` trong `drdaily/bot.py`). Không bao giờ bấm các nút trong bảng của nó.
- **Lì xì nổi ở sảnh**: bật mục Lì Xì Hội thì ứng dụng nhận trước mỗi mục và cuối lượt (`drdaily/li_xi.py`).
- **Vực Sâu Odin**: đầu tuần phải kéo cơ quan và khiêu chiến nhanh; qua được tầng thì phải chọn chiến lợi phẩm. Ứng dụng bấm Chọn nhanh theo ưu tiên đặt trong game (`drdaily/odin.py`).
- **Tốc độ thao tác** trong Cài Đặt có 4 mức. Mục mua bán và màn có gói nạp tiền luôn giữ đủ khoảng chờ. Hệ số nằm ở `SPEEDS` trong `drdaily/config.py`.

## Giao diện

- Góc trái trên hiện avatar, tên và lực chiến, cắt từ sảnh game mỗi khi ứng dụng đọc tài nguyên (hoặc lúc mở ứng dụng mà game đang ở sảnh). Lưu ở `data/player`, code ở `drdaily/player.py`. **Cài Đặt, Riêng tư** có nút che người chơi và che địa chỉ IP trong nhật ký.
- Biểu tượng ứng dụng vẽ trong `assets/art/app.svg`; sửa xong thì xuất lại `app.ico`.
- **Tổng Quan** có dải Hôm nay: các Lối Chơi Hạn Giờ mở trong ngày kèm giờ và trạng thái (Sắp mở, Đang mở, Đã hết). Game đổi lịch thì sửa `EVENTS` trong `drdaily/events.py`; dải này chỉ để xem.
- **Norma** (xanh) là màn bình thường. **EVA** (cam) chỉ tiếp quản khi chạy Thám Hiểm (cả Hư Cảnh: Vượt ải), Thí Luyện Kiếm Vực hoặc Ngày Tự Do (cả vòng liên server), xong thì Norma trở lại. Cố định một theme trong Cài Đặt.
- Danh sách mục của EVA: `EVA`; mục đánh trận (dừng sau từng trận được): `COMBAT`. Cả hai ở `drdaily/plan.py`.
- **Dừng sau trận này** đánh nốt trận đang dở rồi dừng; **Chạy tiếp** sẽ đếm tiếp số trận. **Bỏ qua mục này** sang mục kế, Chạy tiếp cũng không làm lại.
- **Chạy tiếp** đi tiếp từ mục đang dở, không quay lại đầu danh sách; mục đã lỗi được thử lại sau, trước phần nhận Tín Chỉ.
- Mỗi hàng trong **Danh sách chạy** có nút ⏭: mục đang chạy thì ngắt và sang mục kế, mục còn đợi thì sẽ không chạy trong lượt này (bấm lại để bỏ lệnh). Chỉ có tác dụng một lượt, không tắt mục.
- **Chạy mục này** và **Dùng hết Thể Lực** chạy được cả khi mục chưa tick. **Tự động thám hiểm** chạy mọi mục của tab Thám Hiểm, kể cả chưa tick hoặc hôm nay đã chạy.
- Màu, biểu tượng và tranh: `drdaily/theme.py`. Mọi màu là cặp (Norma, EVA). Trang Tổng Quan: `drdaily/overview.py`.
- Tranh trong `assets/art` thuộc nhà phát hành game (lấy từ Hideout Guides). Chỉ dùng riêng; muốn chia sẻ ứng dụng thì thay tranh khác cùng tên tệp. Thiếu tệp thì ứng dụng vẫn chạy, chỉ không có hình.

### Cộng Đồng và Hướng Dẫn

Liên kết, Discord và các câu hỏi thường gặp nằm trong `drdaily/hoi_dap.py`; sửa ở đó là giao diện đổi theo.

### Lưu và xuất cấu hình

**Cài Đặt, Cấu hình**: lưu cấu hình hiện tại theo tên (`data/cau_hinh`), dùng lại, xuất ra tệp `.json` và nhập từ tệp. Số máy ảo không đi theo cấu hình. Mỗi lần đổi, cấu hình cũ được giữ ở "Trước lần đổi gần nhất". Tệp sai thì bị từ chối cả tệp.

## Lịch Hẹn

- Hai lịch, ứng dụng phải đang mở hoặc chạy nền: **Hằng ngày** (hai giờ) và **Thám Hiểm** (chọn thứ và giờ).
- Lịch Thám Hiểm đang bật thì lịch hằng ngày không chạy tab đó nữa. Nút **Chạy tất cả** vẫn chạy mọi tab.
- Code ở `drdaily/schedule.py`.

### Chạy nền

- **Cài Đặt, Chạy nền**: bấm X thì ẩn xuống khay hệ thống (mặc định tắt), và **Khởi động cùng Windows** (mặc định tắt, mở ẩn). Chuột phải vào biểu tượng, **Thoát hẳn** để tắt.
- Giờ hẹn trôi qua lúc máy tắt hoặc ngủ: bật **Lỡ giờ hẹn** trong Lịch Hẹn thì chạy bù sau số phút đã chọn (0 tới 600), chỉ trong cùng ngày game. Mốc canh lịch lưu ở `data/schedule_seen.json`.
- Mỗi thư mục chỉ mở được một bản; mở lần nữa thì cửa sổ đang chạy hiện lên.
- Khởi động cùng Windows gọi `chay_nen.pyw` qua khóa Run trong registry. Đổi chỗ thư mục thì bật lại. Code: `drdaily/tray.py`, `drdaily/autostart.py`.

## Quy tắc chạy

- Mục có thể tốn Kim Cương mà lần trước bị lỗi hoặc dừng giữa chừng thì lượt tự chạy không làm lại; bấm chạy tay thì vẫn chạy.

- **Kẹt ở màn lạ** (90 giây không về được sảnh): ứng dụng lưu ảnh `ket_man`, tắt và mở lại game rồi đi tiếp, tối đa 3 lần mỗi lượt (`restart_game` và `MAX_RESTARTS` trong `drdaily/bot.py`). Mở lại vẫn kẹt thì dừng cả lượt, không tự tắt máy; bấm **Chạy tiếp** để làm nốt. Mục có thể tốn Kim Cương mà đã làm dở thì không làm lại. Lúc mới mở game mà kẹt thì cũng được mở lại một lần.
- **Máy ảo mất kết nối hoặc treo**: ứng dụng nối lại rồi làm tiếp (`recover_device`). ADB không trả lời hoặc MuMu không khởi động xong thì tắt và mở lại máy ảo, tối đa một lần mỗi lượt; máy ảo bỏ qua lệnh tắt thì ép đóng đúng tiến trình `MuMuNxDevice.exe` của nó (`kill_mumu`). Vẫn không được thì dừng cả lượt. **Phần tự mở lại máy ảo mới chỉ có kiểm thử, chưa gặp thật.**
- **Mất mạng** ("Đang kết nối lại server..."): không chạm gì, chờ tối đa 90 giây (`OFFLINE_WAIT`), quá thì coi như kẹt màn. Hộp "Kết nối của bạn đã bị ngắt" thì bấm Xác nhận.
- **Game có phiên bản mới**: mở lại game ngay, không chờ đủ 90 giây.

## Dữ liệu và nhật ký

- Tệp JSON trong `data` phải đọc và ghi qua `drdaily/store.py`: ghi ra tệp tạm rồi mới thay, kèm bản dự phòng `.bak`. Tệp hỏng thì tự lấy lại từ `.bak`, giữ bản hỏng thành `.hong` và báo trong nhật ký. Xóa hẳn `config.json` vẫn là về mặc định.
- Nhật ký ghi ngay vào `data/logs/YYYY-MM-DD.log`, giữ 14 ngày (`drdaily/journal.py`). Trang Nhật ký có nút **Mở thư mục nhật ký**. Bật che địa chỉ IP thì các tệp cũ cũng được che.

## Đọc số

- Ứng dụng đọc Kim Cương, Vàng, Thể Lực ở sảnh. Đọc không chắc thì báo không đo được, không đoán.
- "Đã tiêu" là Kim Cương trước trừ sau khi chạy mục đó, nên phần được nhận thêm trong lúc chạy cũng bị trừ vào.
- Mẫu chữ số nằm trong `assets/digits`.

## Shop

- Số lượng là tổng trong ngày: món đã mua tay cũng được tính.
- Mỗi lần mua 1 cái, chỉ khi tên, giá và loại tiền đều khớp; số dư phải giảm đúng bằng giá, không thì dừng.
- Thư Duyên Phận chỉ mua bằng Hoa (hôm nào bán bằng Kim Cương thì không mua, làm mới miễn phí để tìm tiếp) và chỉ làm mới khi nút ghi miễn phí.
- Thêm món: xem `ITEMS` trong `drdaily/shop.py` và lệnh `buy` trong `flows/16_*.json`.

## PvP

- Sóng Gió Học Viện: đánh đủ số trận đã chọn, 6–99, mặc định 10 (không xét thắng thua), bấm bỏ qua từng trận, rồi nhận thưởng. Nghỉ thứ 6 (`"closed": [4]`).
- Tranh Bá Đỉnh Cao: chỉ like trong GĐ Đình Chiến, nhận bằng tiêu đề hoặc dòng "Số lần Like khả dụng" (logo tròn nổi của game hay đè lên tiêu đề); chọn người để like (tối đa 3) trong tab PvP.
- Đối Kháng Vô Song: đánh người có Tổng LC thấp nhất; hết lượt miễn phí thì dùng vé tới khi còn 9 vé, rồi nhận thưởng. Chủ nhật chốt mùa (13/12/2026, mỗi 2 tuần) thì đợi tới 21:50 tự đánh hết vé, trước khi mùa reset lúc 22:00; ứng dụng phải đang mở.
- Code ở `drdaily/pvp.py`.

## Lối Chơi Hạn Giờ

- Thí Luyện Kiếm Vực chỉ hiện trong Danh sách chạy vào thứ 4 và thứ 7 (`"hide_closed"`); thẻ cài đặt của nó vẫn nằm ở tab này. Đối Kháng Hội cũng vậy, chỉ hiện vào thứ 3, 5, 7.
- Thí Luyện Kiếm Vực: 20:00 thứ 4 và thứ 7 ứng dụng tự vào **Kiếm đầu tiên** và ở lại đánh tới 20:15. Không cần bật lịch chạy hằng ngày, nhưng ứng dụng phải đang mở.
- **Theo tập kết Hội:** đi theo điểm Hội đặt, kể cả khi Hội dời sang kiếm khác. Hội chưa đặt điểm sau 30 giây, hoặc khi tắt tùy chọn này, thì tự đi tới boss gần nhất.
- **Khiêu chiến người trên cùng:** vừa tự động đánh boss vừa đánh người chơi đầu danh sách địch; thua thì mất Thể Lực trong bản đồ.
- Thưởng điểm (100–400) tự gửi qua thư. Code ở `drdaily/kiem_vuc.py`.

- Ngày Tự Do: 19:55 chủ nhật tự đi tới điểm tập kết Hội, không có thì vào quảng trường đã chọn (mặc định Bắc), tới cờ đã chọn và đứng nhận cống hiến tới 20:20; đủ điểm đã chọn (**Đủ điểm thì rời**, mặc định 600) thì tự rời sớm; hết Thể Lực trong bản đồ thì hồi phục rồi đi lại. **Ưu tiên theo tập kết Hội** (mặc định Có): bấm Tập Kết để tới điểm Hội đặt, Hội dời điểm thì đi theo; chưa có điểm hoặc bấm 3 lần không tới thì vào quảng trường đã chọn. Tắt thì không bao giờ bấm Tập Kết, lỡ đứng ở Ngoại Vi thì quay ra bản đồ. **Khiêu chiến người yếu nhất:** cứ 16 giây đánh người cuối danh sách địch đang thấy. Hội chưa mở đường tới quảng trường đó thì đợi ở bản đồ và thử lại. Code ở `drdaily/ngay_tu_do.py`.

- Ngày Tự Do Liên Server (`ngay_tu_do_ls`): 20:45 đến 21:10 chủ nhật, chỉ Top 2 Hội trong tuần được dự; mục riêng, tùy chọn riêng, dùng chung code với vòng thường. 20:45 bản đồ mới mở, 20:48 bắt đầu chuẩn bị, 20:50 khai trận. Bước có `"start"` là vòng này: tới giờ đó mà bản đồ chưa hiện chữ "Ngày Tự Do Liên Server" thì coi như Hội không được dự và bỏ qua. Lúc chuẩn bị game còn hiện điểm của vòng 19:55, nên chỉ tính mức rời sau khi đã thấy điểm thấp hơn mức đó. Giao diện vàng: tên điểm tập kết là chữ đen trên khung vàng, nhận bằng màu khung vì lá cờ đè lên cảnh nền.

- Đối Kháng Hội: thứ 3, 5, 7 từ 10:00 đến 23:00, chạy cùng **Chạy tất cả** (không tự bật lúc 10:00). Mỗi lượt đánh người còn sống mạnh nhất bên địch mà lực chiến vẫn thấp hơn bạn, tìm từ Nội Điện tới Đại Sảnh rồi Hành Lang. Ai cũng mạnh hơn bạn thì đánh người yếu nhất để xả hết lượt. Kết quả từng trận hiện ngay dưới mục này (lưu trong `data/battles.json`). Người có số lực chiến bị hình che không đọc chắc thì bỏ qua. Code ở `drdaily/doi_khang_hoi.py`.

- Đấu Trường Bàn Tròn: thứ 2, 4, 6, 7 từ 05:00 đến 21:00, chạy cùng **Chạy tất cả**. Chỉ tick Ủy Thác cho mọi đội, không tự bố trí hay đánh; ô đã tick thì không chạm. Code ở `drdaily/ban_tron.py`.

- Ai Là Gián Điệp (Game Giải Trí): thứ 7 và chủ nhật, mặc định tắt. Tự ghép trận, treo máy, đủ số trận trong tuần (mặc định 3) thì nhận thưởng nhiệm vụ tuần. Chờ quá số phút đã đặt mà không có người thì hủy ghép và báo lỗi để lần chạy sau thử lại. Hết trận thì bấm "Thoát game" ở bảng phe thắng; nếu ứng dụng bị tắt giữa trận, lần chạy sau chờ hết trận đó rồi tính luôn. **Bấm "Thoát game" và nút nhận thưởng chưa chạy thật lần nào**; ảnh các màn trong trận tự lưu vào `data/gian_diep`. Code ở `drdaily/gian_diep.py`.
- Hai trò Game Giải Trí không phải tuần nào cũng mở. Thẻ ghi "Sắp ra mắt" thì mục đó bỏ qua hôm nay; nhãn này chỉ được xét trên đúng thẻ của trò (`locked` trong `drdaily/gian_diep.py`).
- Lớp Học Tư Bản của Tô Ân Hi (Game Giải Trí, thứ 7 và chủ nhật, mặc định tắt): chỉ vào lớp một lần rồi treo máy tới khi hết giờ (30 ngày game, khoảng 15 phút, vốn 10.000 để nguyên, không mua bán), bấm "Thoát" ở Bảng thành tích rồi nhận nhiệm vụ "1 lần tham gia" (200 Xu Giải Trí). Biết đã tham gia chưa nhờ bảng nhiệm vụ: nhận xong thì dòng tham gia mất, dòng đầu là "Tiền mặt kiếm được..."; đã tham gia thì không chơi lại. Các mốc tiền mặt (100.000 trở lên) cần buôn bán thật nên bỏ qua. Đã chạy thật: vào lớp, treo máy, màn Bảng thành tích, nhận thưởng, nhánh "đã tham gia". **Chưa chạy thật qua bước bấm "Thoát" bằng ứng dụng** (khi thử tay, game bị tắt ngay sau bảng thành tích). Code ở `drdaily/lop_hoc.py`.

## Phúc Lợi

- Thư: bấm Nhận Ngay đúng một lần, không xóa thư.
- Thưởng Trang Viên: Trang Viên, Nhật Ký, Nhận thưởng Trang Viên, bấm Nhận hết một lần; xem lại ở mỗi lần chạy.
- Cây Thần Anh Đào: chỉ nhận mốc, không tưới; quét lại ở mỗi lần chạy.
- Quà Miễn Phí Hư Cảnh: Chiêu Mộ, Thuật Toán Thông Minh, Shop, Giai đoạn 1, mỗi ngày một lần. Shop này cũng có gói bán tiền thật nên dùng chung hàng rào bên dưới; chỉ bấm Mua khi hộp xác nhận ghi đúng tên quà và "Miễn phí".
- Màn Nạp và màn Phúc Lợi trong game: chỉ nhận quà miễn phí. Hai màn này có gói bán tiền thật nên mọi cú chạm ngoài `PAY_ZONES` (trong `drdaily/bot.py`) đều bị chặn, popup chỉ được đóng ở thanh tiêu đề (640, 28), hộp thanh toán Google Play thì tự hủy bằng phím Back. Đừng nới các vùng này.

## VIP

- Thẻ Tuần / Tháng / Vĩnh Viễn: bấm Nhận Ngay một lần khi nút còn chấm đỏ, không bao giờ mua thẻ. Cùng hàng rào an toàn như màn Nạp.
- Đá Thể Lực: nút Dùng có chấm đỏ thì đổi hết năng lượng lấy rương Thể Lực. Không dùng đá khác, không mở rương.
- Đá Tập Luyện: bấm khung hạng ở giữa sảnh, Hiệp Hội Giả Kim, dấu + ở hàng "Thời gian còn", dùng hết năng lượng (1 năng lượng là 1 giờ), rồi Thoát và Vào Nhanh. Game chỉ cho chủ ma trận cộng giờ; thoát rồi vào lại thì quyền chủ sang người cùng ma trận. Chưa phải chủ hoặc hết năng lượng thì ở yên, lần chạy sau xem lại. Nút Nhận Thưởng có dấu ! đỏ thì bấm ở mỗi lần chạy (sau khi cộng giờ, trước khi thoát). **Nhận thưởng ma trận chưa chạy thật lần nào**, chưa có ảnh bảng thưởng.

## Sự Kiện

- Roll Đá Triết Gia: Sảnh Sự Kiện, Đá Triết Gia, bấm Điểm Kim X1 một lần mỗi ngày. Chỉ bấm khi nút có nhãn "Miễn phí" và giá là 0; không dùng vé hay Kim Cương.

## Nâng Cao

### Xưởng Gia Công

- Nhận hàng đã xong, rồi đặt đơn vào ô trống, đơn cam trước. Làm lại mỗi lần chạy.
- **Cách đặt:** "Chỉ đặt cam" để ô còn lại trống; "Lấp đầy mọi ô" đặt thêm đơn tím rồi xanh.
- **Tự động làm mới:** mặc định tắt. Bật thì làm mới (50 Kim Cương mỗi lần) tới khi các ô đều có đơn cam hoặc hết mức đã chọn trong ngày. Chỉ tính những lần ứng dụng làm mới, không tính bạn tự bấm.
- Nút ở sảnh chỉ hiện khi có hàng để nhận; không có nút thì ứng dụng vào qua Trang Viên.
- Code ở `drdaily/workshop.py`.

### KH Nguyên Tố

- Chi Viện, KH Nguyên Tố, bấm Nhận thưởng treo máy ở mỗi lần chạy. Không nâng cấp nguyên tố.

### Hư Cảnh Mê Vực (Mùa giải)

- **BOSS hằng ngày:** Tái Tạo Dị Chất, đánh một trận bằng đội hình đang đặt; đã nhận thưởng ngày thì không đánh nữa.
- **Nhận thưởng:** thưởng xếp hạng lực chiến ở nút Thưởng (chỉ mở khi có dấu ! đỏ) và rương treo máy ở bản đồ Thử Thách Phân Tách, mỗi lần chạy.
- **Nâng cấp Tín Hiệu Tư Duy:** Pha Lê Trục Quang trước, rồi thuộc tính có bậc thấp nhất; cùng bậc thì Tinh Thần, Lửa, Gió, Đất, Nước. Có thể chọn chỉ nâng một thuộc tính hoặc chỉ nâng Pha Lê. Không đủ tăng bậc nhanh thì ghép từng ô còn đủ nguyên liệu, để dành cho bậc sau. Không đọc chắc số bậc thì không nâng. Nguyên liệu đã dùng không lấy lại được.
- Vượt ải nằm trong Thám Hiểm. Code ở `drdaily/hu_canh.py`.

### Dùng hết Thể Lực

- Càn quét ải thường cao nhất: đủ 50 Thể Lực thì x10, đủ 5 thì x1, dưới 5 thì dừng. Mặc định tắt. Chạy sau các nhiệm vụ ngày, trước Hư Cảnh và cả phần Thám Hiểm; vì vậy Cốt truyện ải khó chạy sau đó chỉ còn Thể Lực từ rương.
- Đọc lại Thể Lực sau mỗi lần; số khác dự tính thì dừng. Không dùng rương, không dùng Kim Cương.

## Thám Hiểm

- **Cao Tốc Tuần Hoàn:** bật "Tự động khiêu chiến" và "Thử lại 10 lần sau khi thất bại" của game rồi chờ tới khi dừng.
- **Cốt truyện ải khó:** 5 Thể Lực mỗi trận thắng, dừng khi thua. Tùy chọn **Tự dùng rương Thể Lực** (mặc định Không) quyết định ô "Tự động dùng rương khi không đủ Thể Lực" của game; chọn Có thì có thể dùng hết rương, giới hạn bằng thời gian tối đa.
- **Hư Cảnh Mê Vực, Vượt ải:** Thử Thách Phân Tách, đánh từ ải đang dở, cũng bật hai ô như Cao Tốc.
- **Thời gian tối đa:** hết giờ thì bấm Hủy và đánh nốt trận đang dở. Cả ba mục mặc định tắt.
- Code ở `drdaily/explore.py`.

## Ghi mẫu

1. Mở game, đăng nhập xong. Mở `run.bat`, vào **Cài Đặt**, phần **Ghi mẫu**, bấm **Bắt đầu ghi**.
2. Trước mỗi mục: chọn tên mục, bấm **Đánh dấu**, rồi làm mục đó trong game.
3. Chờ màn hình hiện hết rồi mới bấm, cách nhau khoảng 2 giây. Xong mục thì về sảnh.
4. Bấm **Dừng ghi**. Bản ghi nằm trong `data/recordings`.

Ảnh trong bản ghi là ảnh màn hình game của bạn, chỉ lưu trên máy này.

## Quy tắc an toàn

- Không chạm khi chưa nhận ra màn hình; gặp màn hình lạ thì chờ rồi báo lỗi, lưu ảnh vào `data/errors`.
- Mục có thể tốn Kim Cương chỉ chạy khi bật trong Cài đặt, và không tự chạy lại nếu game crash.
- Mỗi mục chạy một lần mỗi ngày game (đổi ngày lúc 05:00), trừ mục ghi "làm lại mỗi lần chạy".

## Thêm quy trình

Khóa `section` chọn mục trong menu (xem `drdaily/plan.py`), `diamonds` là ghi chú Kim Cương dự kiến.

Mỗi tệp trong `flows/` là một quy trình; hình mẫu nằm trong `assets/templates/`.
Hình tên `popup_tap_*` tự được bấm để đóng popup, `popup_blank_*` thì chạm vùng trống.

Dòng lệnh: `.venv\Scripts\python -m drdaily run` (chạy daily), `check` (xem đang nhận ra gì, không chạm).

## Các mục daily bạn đã chọn

- **Chiêu Mộ:** hết 2 lượt miễn phí.
- **Rương Chi Viện Hồn Khí:** mở 50 rương một lượt.
- **Diễn Tập:** chọn kho báu và 1 hoặc 3 lượt ngay trong mục Nhiệm Vụ.
- **Càn quét ải thường, ải khó và Diễn Tập** dùng chung lệnh `sweep` (`drdaily/explore.py`): đọc Thể Lực trước và sau mỗi lần, chỉ báo xong khi đã tiêu đủ. Tùy chọn **Tự dùng rương Thể Lực** (mặc định Không): thiếu thì mở từng Rương Tiếp Tế Thể Lực trong túi. Tắt mà hết Thể Lực thì mục đó báo lỗi, không ghi là xong. Hộp thiếu Thể Lực có nút "Mua" tốn Kim Cương ở bên trái, không bao giờ chạm. **Lúc hết sạch rương chưa gặp thật.**
- **Odin:** hết 5 lượt miễn phí. Hết lượt thì nút đó tốn 50 Kim Cương, nên chỉ đánh khi thấy chữ "Lượt k.chiến miễn phí".
- **Giải Đấu:** đánh 1 đối thủ ngẫu nhiên.
- **Ủy Thác:** chọn bậc và số lượng trong mục Nhiệm Vụ. Mỗi thư 1500 điểm Đấu Trường; giá khác thì dừng.

Lệnh trong tệp quy trình: `goto_task` mở nhiệm vụ theo tên, `tap_random` bấm ngẫu nhiên, `repeat` lặp (nhớ số lượt khi crash),
`expect` bấm lại nếu màn chưa đổi, `unless` bỏ qua bước khi ảnh đó đang hiện, `options` + `${khóa}` là lựa chọn của người dùng.

## Xuất exe và phát hành

- `xuat_exe.bat` tạo `dist/CassellAssistant.exe`: một tệp, máy khác không cần cài Python. Dữ liệu nằm trong thư mục `data` cạnh exe; đừng đặt exe trong Program Files.
- Phát hành: tăng `VERSION` trong `drdaily/__init__.py`, viết nội dung vào `ban_moi.md` (hiện trong app khi có bản mới), rồi chạy `phat_hanh.bat`. Tệp này xuất exe và đăng lên GitHub Releases của kho `REPO` (cần `gh` đã đăng nhập).
- Bản exe tự tìm bản mới lúc mở và mỗi 6 giờ. Tải xong thì đối chiếu SHA-256 do GitHub công bố, chạy thử bản mới (`thu`), rồi mới thay exe lúc ẩn và rảnh hoặc lúc thoát. Code: `drdaily/update.py`.
- Kho riêng tư thì app không đọc được bản phát hành (GitHub trả 404): tự cập nhật chỉ chạy khi kho công khai. Đừng nhúng token vào exe.
- Người dùng mới: mọi mục và công tắc đều tắt. Cài đặt lưu từ bản cũ (không có `format`) được giữ như cũ, xem `OLD_ON` trong `drdaily/config.py`.
- Chạy bằng `run.bat` thì không tự cập nhật.

## Trước khi đưa mã nguồn lên kho công khai

- `.gitignore` đã chặn `data/` và ảnh trong `tests/` (ảnh chụp game thật, có tên người chơi và tên Hội). Đừng dùng `git add -f` với chúng. Thiếu các ảnh này thì một số kiểm thử không chạy được ở máy khác.
- Dùng email ẩn của GitHub cho commit: `git config user.email "177394223+KyloNotGram@users.noreply.github.com"`. Commit tạo qua web hoặc API của GitHub có thể ghi email thật.
