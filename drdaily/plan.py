"""Chia quy trình vào các mục của menu và chọn mục cho lượt tự chạy. Không dính tới giao diện."""
from dataclasses import dataclass

from .bot import option_value

# Quy trình tốn Kim Cương đang ở một trong các trạng thái này thì có thể đã trả tiền dở dang.
UNSURE = ("lỗi", "đang chạy", "đã dừng")


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    icon: str
    about: str
    todo: tuple = ()  # việc sẽ làm ở các phần sau
    group: str = ""   # "app": nhóm ở cuối menu


SECTIONS = [  # "icon" là mã trong font Segoe MDL2 Assets
    Section("tong_quan", "Tổng Quan", "E80F", ""),
    Section("tin_chi", "Nhiệm Vụ", "E9D5", "Trợ Lý Học Viện và các nhiệm vụ ngày để lấy Tín Chỉ."),
    Section("nhan_thuong", "Phúc Lợi", "E7B8", "Lì xì, quà miễn phí và thư.", (
        "Thêm sự kiện mới trong màn Phúc Lợi của game",
        "Thành Tựu")),
    Section("shop", "Shop", "E719", "Tự mua những món Trợ Lý không hỗ trợ. Số lượng là tổng trong ngày.", (
        "Thêm món ở Shop Kim Cương và các shop khác",)),
    Section("vip", "VIP", "E734", "Quà hằng ngày của thẻ đang có và Đá Triết Gia.", (
        "Các Đá Triết Gia khác sẽ được cập nhật sau",)),
    Section("nang_cao", "Nâng Cao", "E90F", "Xưởng Gia Công và các việc có thêm tùy chọn."),
    Section("su_kien", "Sự Kiện", "E789", "Sự kiện đang mở.", (
        "Nhận quà miễn phí và điểm danh", "Tự ẩn khi sự kiện hết hạn")),
    Section("pvp", "PvP", "E7C1", "Đánh và like hằng ngày, chỉ dùng lượt miễn phí.", (
        "Nhận thưởng hạng",)),
    Section("tham_hiem", "Thám Hiểm", "E707", "Tự đánh tiếp các ải chưa qua tới khi thua."),
    Section("theo_gio", "Lối Chơi Hạn Giờ", "E916", "Hoạt động mở theo giờ và việc làm mới hằng tuần.", (
        "Thêm hoạt động mở theo giờ", "Mùa giải", "Việc hằng tuần")),
    Section("lich_hen", "Lịch Hẹn", "E787", "Ứng dụng phải đang mở thì mới tự chạy được.", (), "app"),
    Section("cong_dong", "Cộng Đồng", "E716", "Bảng xếp hạng nhân vật.", (), "app"),
    Section("huong_dan", "Hướng Dẫn", "E897", "Câu hỏi thường gặp và liên hệ. Bấm vào câu hỏi để xem trả lời.", (), "app"),
    Section("cai_dat", "Cài Đặt", "E713", "", (), "app"),
]
SECTION_KEYS = {s.key for s in SECTIONS}


def section_of(flow):
    """Tệp quy trình ghi "section" để vào mục khác; không ghi thì thuộc Nhiệm Vụ."""
    key = flow.get("section", "tin_chi")
    return key if key in SECTION_KEYS else "tin_chi"


def hold_back(flows, done):
    """Tách (chạy được, giữ lại) cho lượt tự chạy: mục tốn Kim Cương đang dở dang phải để người dùng xem trước."""
    risky = [f for f in flows if f.get("spends") and done.get(f["id"]) in UNSURE]
    return [f for f in flows if f not in risky], risky


def resume_order(flows, status):
    """Thứ tự khi Chạy tiếp: mục đang dở trước, rồi các mục còn lại; mục đã lỗi thử lại sau cùng.

    Mục lỗi vẫn đứng trước phần nhận Tín Chỉ (order từ 90) và trước Dùng hết Thể Lực, để làm xong còn kịp nhận thưởng và không thiếu Thể Lực.
    """
    failed = [f for f in flows if status.get(f["id"]) == "lỗi"]
    rest = [f for f in flows if f not in failed]
    rest.sort(key=lambda f: status.get(f["id"]) != "đã dừng")
    at = next((i for i, f in enumerate(rest) if (i or status.get(f["id"]) != "đã dừng")
               and (f.get("order", 100) >= 90 or f["id"] == "het_the_luc")), len(rest))
    return rest[:at] + failed + rest[at:]


SHORT = {"cay_anh_dao": "Cây Thần Anh Đào", "tin_chi": "Nhận thưởng Tín Chỉ", "the_vip": "Quà thẻ VIP",
         "shop_tinh_hach": "Shop: Tinh Hạch Hồn Khí", "shop_doi_khang": "Shop: Chứng Nhận Đối Kháng",
         "shop_thu": "Shop: Thư Duyên Phận", "qua_hu_canh": "Quà Miễn Phí Hư Cảnh", "cot_truyen_kho": "Cốt truyện ải khó",
         "cao_toc": "Cao Tốc Tuần Hoàn", "qua_mien_phi": "Nạp: 3 quà miễn phí", "roll_da_triet_gia": "Roll Đá Triết Gia",
         "tin_chi_1": "Nhận thưởng sau Trợ Lý", "hu_canh_boss": "Hư Cảnh: BOSS hằng ngày",
         "hu_canh_treo_may": "Hư Cảnh: Nhận thưởng", "hu_canh_nang_cap": "Hư Cảnh: Tín Hiệu Tư Duy",
         "hu_canh_vuot_ai": "Hư Cảnh: Vượt ải", "ban_tron": "Ủy Thác Bàn Tròn"}


def short(flow):
    """Tên gọn cho danh sách: bỏ phần trong ngoặc và phần giải thích sau dấu hai chấm."""
    if flow["id"] in SHORT:
        return SHORT[flow["id"]]
    name = flow["name"].split(" (")[0].removeprefix("Lối Chơi Hạn Giờ: ")
    head, _, tail = name.partition(": ")
    return head if tail[:1].islower() else name


def chosen_text(flow, chosen=None):
    """Các tùy chọn đang đặt, ví dụ "Số lượng mỗi ngày: 4"."""
    parts = []
    for opt in flow.get("options", ()):
        label = (chosen or {}).get(opt["key"])
        if "range" in opt or "choices" in opt:
            label = option_value(opt, label)
        elif label not in opt["values"]:
            label = opt["default"]
        parts.append(f"{opt['label']}: {', '.join(label) or 'không' if isinstance(label, list) else label}")
    return ", ".join(parts)


def detail(flow, chosen=None):
    """Một dòng dưới danh sách: tùy chọn đang đặt, không có thì câu đầu của mô tả."""
    return chosen_text(flow, chosen) or flow.get("description", "").split(". ")[0].rstrip(".")


def limit(flow, chosen=None):
    """Số phút tối đa của mục Thám Hiểm, 0 là không giới hạn."""
    opt = next((o for o in flow.get("options", ()) if o["key"] == "phut"), None)
    return option_value(opt, (chosen or {}).get("phut")) or 0 if opt else 0


COMBAT = {"dien_tap", "odin", "giai_dau", "song_gio", "doi_khang", "kiem_vuc", "doi_khang_hoi", "cao_toc", "cot_truyen_kho", "gian_diep", "ngay_tu_do", "ngay_tu_do_ls",
          "hu_canh_boss", "hu_canh_vuot_ai"}
EVA = {"cao_toc", "cot_truyen_kho", "hu_canh_vuot_ai", "kiem_vuc", "ngay_tu_do", "ngay_tu_do_ls"}  # chỉ các mục này mới chuyển giao diện sang EVA


def is_combat(flow):
    """Mục có đánh trận: dừng được sau từng trận và đếm tiếp khi chạy tiếp."""
    return flow["id"] in COMBAT


def is_eva(flow):
    """Mục mà EVA tiếp quản giao diện khi đang chạy."""
    return flow["id"] in EVA


def cost(flow, chosen=None):
    """Số Kim Cương dự kiến (mức tối đa) của một mục."""
    if "spends_if" in flow:
        opt = next(o for o in flow["options"] if o["key"] == flow["spends_if"])
        return option_value(opt, (chosen or {}).get(opt["key"])) or 0
    if flow.get("each"):
        opt = next(o for o in flow["options"] if o["key"] == "so")
        return flow["each"] * option_value(opt, (chosen or {}).get("so"))
    return sum(n for _, n in flow.get("diamonds") or [])


def cost_text(flow, chosen=None):
    """"diamonds": [["Elementium Cam", 900], ...] trong tệp quy trình -> ghi chú cạnh tên mục.

    "each": 300 là giá một món, nhân với số lượng đang chọn ở tùy chọn "so".
    """
    if "spends_if" in flow:
        opt = next(o for o in flow["options"] if o["key"] == flow["spends_if"])
        cap = option_value(opt, (chosen or {}).get(opt["key"]))
        return f"💎 tối đa {cap} mỗi ngày để làm mới" if cap else "💎 0  (không làm mới)"
    if flow.get("each"):
        opt = next(o for o in flow["options"] if o["key"] == "so")
        count = option_value(opt, (chosen or {}).get("so"))
        return f"💎 {flow['each'] * count}  ({count} × {flow['each']})"
    items = flow.get("diamonds") or []
    if not items:
        return ""
    total = sum(n for _, n in items)
    return f"💎 {total}  ({', '.join(f'{name}: {n}' for name, n in items)})"
