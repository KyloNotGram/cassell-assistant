"""Chạy quy trình: mọi cú chạm đều phải nhận diện đúng màn hình trước."""
import json
import random
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import DATA, FLOWS, SCREEN_W, power, store
from .device import DeviceError
from .vision import DEFAULT_THRESHOLD, Templates, write_image, free_commit_mb

HOME = "home_anchor"
HOME_BUTTON = "btn_home"
WAITING = "chờ giờ mở"
CLOSED = "nghỉ hôm nay"
MISSED = "đã qua giờ"
MAX_RESTARTS = 3   # số lần mở lại game vì kẹt màn trong một lượt chạy
MIN_FREE_MB = 200  # dưới mức này OpenCV có thể làm ứng dụng sập
FAST = 0.35
ANR = "popup_tap_anr"
RETURN = "btn_return"  # nút "Trở về" ở bảng Thua Cuộc của Cao Tốc Tuần Hoàn: chạm vùng trống không đóng được bảng này
RETURN_AT = {"region": [815, 565, 975, 615]}
SKIP_AT = {"threshold": 0.75, "region": [1215, 20, 1275, 78]}  # nút bỏ qua trận ở góc phải trên
BLANK = (640, 665)  # vùng trống, chạm vào để đóng popup
# Màn có gói bán tiền thật: (640, 665) là gói quà, nên chỉ được chạm thanh tiêu đề, nơi không có nút nào.
PAY_PAGES = ("nap_page", "gift_page")
PAY_BLANK = (640, 28)
# Bảng mời mua gói "Hoàn Trả" tự bật lên: chỉ bấm đúng nút X của nó. Nút X giống nhiều hộp khác nên nhận bảng bằng dòng chữ.
AD = "ad_hoan_tra"
AD_AT = {"region": [770, 185, 995, 255]}
AD_CLOSE = (1104, 171)
# Quảng cáo CloverTales tải game hiện giữa màn chờ: nút Download ở giữa là lối ra ứng dụng, nên chỉ bấm X góc phải trên.
AD_DOWNLOAD = "ad_clovertales_download"
AD_DOWNLOAD_CLOSE = (1103, 93)
# Khung chung của quảng cáo MuMu, hình bên trong đổi liên tục: nhận bằng nhãn "Remove Ads" và chỉ bấm X ngay bên phải nhãn.
AD_REMOVE = "ad_remove_ads"
AD_REMOVE_X = 70  # từ giữa nhãn tới giữa nút X
# Bảng thông báo ở màn đăng nhập: nút X quá giống nhiều nút khác nên nhận bằng dòng tiêu đề.
NOTICE = "notice_board"
NOTICE_AT = {"region": [450, 75, 700, 130], "any_color": True}
NOTICE_CLOSE = (1163, 70)
# Mất mạng: game phủ mờ màn hình và tự nối lại, lúc đó không được chạm gì.
OFFLINE = "net_reconnect"
OFFLINE_AT = {"region": [500, 385, 780, 430], "any_color": True}
OFFLINE_WAIT = 90  # giây
# Hộp "Kết nối của bạn đã bị ngắt, có muốn kết nối lại không?": bấm Xác nhận. Chạm vùng trống không đóng được.
ASK_AT = {"region": [415, 300, 860, 345]}
NET_ASK, NET_ASK_OK = "net_ask", (758, 407)
UPDATE = "game_update"  # hộp "Phát hiện phiên bản mới": chỉ đóng được bằng cách mở lại game
SUPPORT_REACH = 420         # nút hỗ trợ dính ở mép màn hình, bảng của nó mở ra rộng tới đây
SUPPORT_SLOTS = (585, 420)  # độ cao để đỗ nút hỗ trợ: giữa Shop và avatar; chỗ thứ hai dùng khi cần bấm đúng đó
PAY_ZONES = ([630, 18, 650, 38], [195, 12, 255, 54], [0, 90, 190, 600])  # thanh tiêu đề, nút về sảnh, menu trái
STORE = "com.android.vending"
DIALOGS = ("assistant_title", "lixi_title")  # hộp thoại đóng bằng cách chạm ra ngoài
DIM_ANCHORS = ("home_icons", HOME_BUTTON)
VN = timezone(timedelta(hours=7))
RESET_HOUR = 5


class FlowError(RuntimeError):
    pass


class StuckError(FlowError):
    """Không về được sảnh: game kẹt ở một màn ứng dụng không biết."""


class StuckRun(FlowError):
    """Mở lại game rồi mà vẫn kẹt: chạy tiếp các mục sau cũng chỉ lỗi theo, nên dừng cả lượt."""


class NotOpened(DeviceError):
    """Đã bảo mở game mà game không lên."""


class AlreadyDone(Exception):
    """Nhiệm vụ ngày này không còn nút Chuyển đến: đã làm xong."""


class Stopped(Exception):
    pass


def checkpoint(bot):
    """Gọi giữa hai trận hoặc hai mục: dừng ở đây nếu người dùng đã bấm "Dừng sau trận này"."""
    after = getattr(getattr(bot, "stop", None), "after", None)
    if after is not None and after.is_set():
        raise Stopped()


def report(bot, done, total=None):
    """Báo số trận đã xong cho giao diện; total None là không biết trước bao nhiêu trận."""
    send = getattr(bot, "on_report", None)
    if send:
        send(done, total)


def game_day(now=None):
    """Ngày trong game, đổi lúc 5h sáng giờ Việt Nam."""
    now = now or datetime.now(VN)
    return (now.astimezone(VN) - timedelta(hours=RESET_HOUR)).date().isoformat()


STEP_KINDS = {"sweep", "odin_ready", "plaza", "realm", "spy", "classroom", "skip_battle", "explore", "guild_war", "round_table", "sword", "workshop", "buy", "pvp", "gift", "scan_tap", "repeat", "note", "goto_task", "tap_random", "tap", "tap_xy", "tap_all", "wait", "swipe", "sleep", "home", "wait_home"}


def option_value(opt, label):
    """Giá trị của tùy chọn. "range": [6, 99] là ô nhập số, "choices" là các ô tick (tối đa "max"), còn lại là danh sách "values"."""
    if "choices" in opt:
        picked = label if isinstance(label, list) else opt["default"]
        return [c for c in opt["choices"] if c in picked][:opt["max"]]
    if "range" in opt:
        low, high = opt["range"]
        text = str(label if label is not None else opt["default"])
        return min(high, max(low, int(text if text.isdecimal() else opt["default"])))
    return opt["values"][label if isinstance(label, str) and label in opt["values"] else opt["default"]]


def resolve(flow, chosen=None):
    """Thay ${khóa} trong các bước bằng giá trị của tùy chọn người dùng đã chọn."""
    values = {}
    for opt in flow.get("options", []):
        values[opt["key"]] = option_value(opt, (chosen or {}).get(opt["key"]))

    def fill(x):
        if isinstance(x, dict):
            return {k: fill(v) for k, v in x.items()}
        if isinstance(x, list):
            return [fill(v) for v in x]
        if isinstance(x, str):
            whole = re.fullmatch(r"\$\{(\w+)\}", x)
            if whole:
                return values[whole[1]]  # giữ nguyên kiểu, vd. số lần là số
            return re.sub(r"\$\{(\w+)\}", lambda m: str(values[m[1]]), x)
        return x

    # "spends_if": chỉ tốn Kim Cương khi tùy chọn đó khác 0.
    spends = bool(values[flow["spends_if"]]) if "spends_if" in flow else flow.get("spends", False)
    return {**flow, "spends": spends, "steps": fill(flow["steps"])}


def is_trade(flow):
    """Mục có mua bán hoặc có thể tốn Kim Cương: không bao giờ chạy ở tốc độ nhanh."""
    return bool(flow.get("spends") or "spends_if" in flow or any(s["do"] in ("buy", "workshop") for s in flow["steps"]))


def mark_fixed(steps):
    """Giữ nguyên thời gian chờ ở những chỗ bấm sớm có thể bấm hai lần: bước cuối, và bước mà
    bước sau lại bấm đúng nút đó."""
    out = []
    for i, step in enumerate(steps):
        step = dict(step)
        following = steps[i + 1] if i + 1 < len(steps) else None
        if following is None or (step.get("image") and following.get("image") == step.get("image")):
            step.setdefault("fixed", True)
        if "steps" in step:
            step["steps"] = mark_fixed(step["steps"])
        out.append(step)
    return out


# Đối Kháng Vô Song: mùa giải 2 tuần, kết thúc 22:00 chủ nhật. Ngày đó chỉ đánh ngay trước khi reset.
SEASON_END = date(2026, 12, 13)
SEASON_FROM, SEASON_TO = "21:50", "22:00"


def _since_reset(clock):
    hour, minute = map(int, clock.split(":"))
    return ((hour - RESET_HOUR) * 60 + minute) % 1440


def is_season_end(now=None):
    """Ngày game này có phải chủ nhật chốt mùa không."""
    return (date.fromisoformat(game_day(now)) - SEASON_END).days % 14 == 0


def in_season_final(now=None):
    """Đang trong những phút cuối mùa, lúc đánh hết vé."""
    now = (now or datetime.now(VN)).astimezone(VN)
    return is_season_end(now) and _since_reset(SEASON_FROM) <= _since_reset(f"{now:%H:%M}") < _since_reset(SEASON_TO)


def opens_at(flow, now=None):
    """Giờ mở của mục trong ngày game này, hoặc None nếu mở cả ngày."""
    if flow.get("season") and is_season_end(now):
        return SEASON_FROM
    return flow.get("opens")


def is_open(flow, now=None):
    """Mục có 'opens': "10:00" chỉ mở từ giờ đó tới lúc game sang ngày mới."""
    now = (now or datetime.now(VN)).astimezone(VN)
    opens = opens_at(flow, now)
    return opens is None or _since_reset(f"{now:%H:%M}") >= _since_reset(opens)


def is_closed(flow, now=None):
    """Mục có "closed": [4] nghỉ cả ngày thứ 6 (0 là thứ 2), tính theo ngày game."""
    return date.fromisoformat(game_day(now)).weekday() in flow.get("closed", ())


def is_hidden(flow, now=None):
    """Mục có "hide_closed": true thì ngày nghỉ không hiện trong danh sách chạy."""
    return bool(flow.get("hide_closed")) and is_closed(flow, now)


def closed_for_today(closes, now=None):
    """Đã tới giờ đóng cửa 'closes' trong ngày game này chưa."""
    now = (now or datetime.now(VN)).astimezone(VN)
    return _since_reset(f"{now:%H:%M}") >= _since_reset(closes)


def is_missed(flow, now=None):
    """Mục có "closes": "20:15" mà đã qua giờ đó."""
    return "closes" in flow and closed_for_today(flow["closes"], now)


def is_live(flow, now=None):
    """Mục có giờ đóng cửa và đang diễn ra."""
    return "closes" in flow and is_open(flow, now) and not is_closed(flow, now) and not is_missed(flow, now)


def _check_steps(name, steps):
    for i, step in enumerate(steps, 1):
        kind = step.get("do")
        if kind not in STEP_KINDS:
            raise FlowError(f"{name}, bước {i}: không hiểu lệnh '{kind}'")
        if kind in ("tap_xy", "swipe") and not step.get("require"):
            raise FlowError(f"{name}, bước {i}: '{kind}' phải có 'require' để không chạm nhầm màn hình")
        if kind == "scan_tap" and not (step.get("require") and step.get("region")):
            raise FlowError(f"{name}, bước {i}: 'scan_tap' phải có 'require' và 'region'")
        if kind in ("scan_tap", "tap", "tap_all", "wait", "goto_task", "tap_random", "note", "skip_battle") and not step.get("image"):
            raise FlowError(f"{name}, bước {i}: '{kind}' thiếu 'image'")
        if kind == "buy" and not (step.get("item") and step.get("count")):
            raise FlowError(f"{name}, bước {i}: 'buy' thiếu 'item' hoặc 'count'")
        if kind == "gift" and step.get("mode") not in ("tree", "mail", "free", "welfare", "cards", "stone", "roll", "void", "matrix", "diary", "element"):
            raise FlowError(f"{name}, bước {i}: 'gift' sai 'mode'")
        if kind == "sword" and not {"sword", "close", "rally", "fight"} <= step.keys():
            raise FlowError(f"{name}, bước {i}: 'sword' thiếu 'sword', 'close', 'rally' hoặc 'fight'")
        if kind == "plaza" and not {"place", "flag", "rally", "fight", "goal", "close"} <= step.keys():
            raise FlowError(f"{name}, bước {i}: 'plaza' thiếu 'place', 'flag', 'rally', 'fight', 'goal' hoặc 'close'")
        if kind == "spy" and not {"count", "wait"} <= step.keys():
            raise FlowError(f"{name}, bước {i}: 'spy' thiếu 'count' hoặc 'wait'")
        if kind == "workshop" and not {"fill", "cap"} <= step.keys():
            raise FlowError(f"{name}, bước {i}: 'workshop' thiếu 'fill' hoặc 'cap'")
        if kind == "explore" and not (step.get("mode") == "stamina" or step.get("mode") in ("highway", "story") and "minutes" in step):
            raise FlowError(f"{name}, bước {i}: 'explore' sai 'mode' hoặc thiếu 'minutes'")
        if kind == "sweep" and not {"buttons", "page", "total", "chests"} <= step.keys():
            raise FlowError(f"{name}, bước {i}: 'sweep' thiếu 'buttons', 'page', 'total' hoặc 'chests'")
        if kind == "pvp":
            needs = {"like": ("who",), "academy": ("count",), "duel": ("keep", "final_keep")}.get(step.get("mode"))
            if needs is None or any(key not in step for key in needs):
                raise FlowError(f"{name}, bước {i}: 'pvp' sai 'mode' hoặc thiếu số lượng")
        if kind == "repeat":
            if not step.get("times") or not step.get("steps"):
                raise FlowError(f"{name}, bước {i}: 'repeat' thiếu 'times' hoặc 'steps'")
            _check_steps(f"{name}, bước {i}", step["steps"])


def load_flow(path):
    flow = json.loads(Path(path).read_text(encoding="utf-8"))
    flow.setdefault("id", Path(path).stem)
    for key in ("name", "steps"):
        if key not in flow:
            raise FlowError(f"{Path(path).name}: thiếu '{key}'")
    _check_steps(Path(path).name, flow["steps"])
    resolve(flow)  # tùy chọn viết sai thì báo ngay khi mở
    return flow


def load_flows(folder=FLOWS):
    flows = [load_flow(p) for p in sorted(Path(folder).glob("*.json"))]
    return sorted(flows, key=lambda f: f.get("order", 100))


class State:
    """Nhớ quy trình nào đã xong trong ngày game hiện tại."""

    def __init__(self, path=DATA / "state.json"):
        self.path = Path(path)

    def today(self):
        data = store.load(self.path)
        return data.get("done", {}) if data.get("day") == game_day() else {}

    def mark(self, flow_id, status):
        done = self.today()
        done[flow_id] = status
        store.save(self.path, {"day": game_day(), "done": done})


class Bot:
    def __init__(self, device, log=print, stop=None, templates=None, speed=FAST, after_tap=1):
        self.dev = device
        self.log = log
        self.stop = stop  # threading.Event
        self.tpl = templates or Templates()

    # ---- tiện ích ---------------------------------------------------------
        self.speed = speed  # nhân với các khoảng chờ cố định; nhỏ hơn là nhanh hơn
        self.after_tap = after_tap  # hệ số cho khoảng chờ ngay sau một cú chạm
        self.careful = False  # mục mua bán: luôn giữ đủ khoảng chờ
        self._tapped = False
        self.progress = {}  # số lượt đã xong của quy trình đang chạy
        self.auto_lixi = False  # tự nhận lì xì nổi ở sảnh giữa các mục
        self.close_manager = False  # mở được máy ảo thì đóng cửa sổ quản lý MuMuPlayer
        self.launched = None  # pid của máy ảo do lượt này mở
        self.on_report = None  # hàm(số trận xong, tổng số trận)
        self.restarts = 0  # số lần đã mở lại game vì kẹt màn trong lượt này
        self.rebooted = False  # đã tắt và mở lại máy ảo trong lượt này chưa
        self.phase = ""    # quy trình đang chạy: "" chưa làm bước nào, "đang làm", "xong" các bước
        self.fence = None   # các vùng được phép chạm khi ở màn bán gói; None là không giới hạn

    def check_stop(self):
        if self.stop is not None and self.stop.is_set():
            raise Stopped()

    def sleep(self, sec):
        # Chỉ rút ngắn lần chờ ngay sau cú chạm; chờ trong vòng lặp dò màn hình thì giữ nguyên, kẻo hết giờ sớm.
        if self._tapped and not self.careful and self.fence is None:
            sec = max(min(sec, 0.3), sec * self.after_tap)
        self._tapped = False
        if self.stop is None:
            time.sleep(sec)
        elif self.stop.wait(sec):
            raise Stopped()

    def shot(self):
        """Ảnh màn hình. Đang mất mạng thì chờ game nối lại xong mới trả về."""
        img = self._shot()
        if OFFLINE not in self.tpl.names() or not self.see(img, OFFLINE, OFFLINE_AT):
            return img
        self.log("  Game đang kết nối lại server, chờ...")
        end = time.monotonic() + OFFLINE_WAIT
        while time.monotonic() < end:
            self.sleep(2)
            img = self._shot()
            if not self.see(img, OFFLINE, OFFLINE_AT):
                return img
        raise StuckError("Game mất kết nối server quá lâu.")

    def _shot(self):
        for _ in range(15):
            self.check_stop()
            self._wait_memory()
            img = self.dev.screenshot()
            try:
                self.dev.check_resolution(img)
            except DeviceError:
                self._cancel_payment()
                raise
            # Game treo thì Android hỏi Close app / Wait. Hộp này đè lên mọi màn hình: luôn chọn Wait.
            frozen = self.see(img, ANR) if ANR in self.tpl.names() else None
            if not frozen:
                return img
            self.log("  Game đang treo, bấm Wait")
            self.dev.tap(*frozen.center)
            self.sleep(5)
        raise FlowError("game treo quá lâu, hãy khởi động lại game")

    def _wait_memory(self):
        for i in range(60):
            if free_commit_mb() >= MIN_FREE_MB:
                return
            if i == 0:
                self.log("  Máy sắp hết bộ nhớ, tạm chờ. Hãy đóng bớt chương trình.")
            self.sleep(2)
        raise FlowError("máy hết bộ nhớ, hãy đóng bớt chương trình rồi chạy lại")

    def _expect(self, s, again):
        """Bước có 'expect': chờ màn mới hiện; màn cũ vẫn còn (cú bấm bị mất vì lag) thì bấm lại."""
        look = {"popups": s.get("popups", True), "threshold": s.get("expect_threshold", DEFAULT_THRESHOLD), "timeout": 12}
        for attempt in range(3):
            if self.wait_for(s["expect"], look):
                return
            if attempt == 2 or not again():
                break
        if not self.wait_for(s["expect"], look):
            raise FlowError(f"bấm rồi mà không thấy '{s['expect']}'")

    def see(self, screen, name, step=None):
        step = step or {}
        if isinstance(name, list):  # một trong các ảnh
            return next((m for m in (self.see(screen, n, step) for n in name) if m), None)
        return self.tpl.find(screen, name, step.get("threshold", DEFAULT_THRESHOLD), step.get("region"), step.get("any_color", False))

    def _cancel_payment(self):
        """Hộp thanh toán Google Play xoay dọc màn hình. Hủy bằng phím Back, không bao giờ chạm vào nó."""
        if self.dev.foreground_package() == STORE:
            self.dev.shell("input keyevent 4")
            raise FlowError("hộp thanh toán Google Play hiện ra: đã hủy, chưa mua gì")

    def blank(self, screen):
        """Chỗ trống để chạm đóng popup trên màn này."""
        # any_color: tiêu đề bị popup phủ mờ vẫn phải nhận ra.
        pay = self.fence is not None or any(
            self.tpl.find_all(screen, p, region=[60, 8, 190, 48], any_color=True) for p in PAY_PAGES if p in self.tpl.names())
        return PAY_BLANK if pay else BLANK

    def tap(self, x, y):
        self.check_stop()
        if self.fence is not None and not any(a <= x <= c and b <= y <= d for a, b, c, d in self.fence):
            raise FlowError(f"chặn cú chạm ({x}, {y}) ở màn bán gói")
        self._clear_support(x, y)
        self.dev.tap(x, y)
        self._tapped = True

    def _clear_support(self, x, y):
        """Nút hỗ trợ nổi của game che chỗ sắp bấm thì kéo nó đi. Không bao giờ bấm các nút trong bảng của nó (có nút Nạp)."""
        if SUPPORT_REACH < x < SCREEN_W - SUPPORT_REACH:
            return
        for _ in range(3):
            box = self.dev.support_button()
            if not box or not (box[0] <= x <= box[2] and box[1] <= y <= box[3]):
                return
            x1, y1, x2, y2 = box
            left, middle = x1 < SCREEN_W // 2, (y1 + y2) // 2
            if x2 - x1 > 200:  # bảng đang mở thì không kéo được: chạm mặt mèo để thu lại
                self.dev.tap(x1 + 60 if left else x2 - 60, middle)
                self.sleep(1.5)
                continue
            self.log("  Nút hỗ trợ của game che chỗ cần bấm, kéo sang chỗ khác")
            slot = next(s for s in SUPPORT_SLOTS if abs(s - y) > 75)
            self.dev.swipe(15 if left else SCREEN_W - 15, middle, 200, slot, 1000)  # thả ra nó tự dính vào mép trái
            self.sleep(1.5)
        raise FlowError("nút hỗ trợ của game che chỗ cần bấm, không kéo đi được")

    def save_error(self, label):
        try:
            path = DATA / "errors" / f"{datetime.now():%Y%m%d_%H%M%S}_{label}.png"
            write_image(path, self.dev.screenshot())
            self.log(f"Đã lưu ảnh lỗi: data/errors/{path.name}")
        except Exception as e:  # ảnh lỗi chỉ để tra cứu, không được che lỗi gốc
            self.log(f"Không lưu được ảnh lỗi: {e}")

    # ---- popup và điều hướng ----------------------------------------------
    def dismiss_popup(self, screen):
        """popup_blank_*: chạm vùng trống. popup_tap_*: chạm vào chính hình mẫu.

        Popup chưa có mẫu thì nhận ra nhờ màn hình phía sau bị phủ mờ.
        """
        # Bảng này cũng khớp popup_blank_battle_end nên phải xét trước.
        back = self.see(screen, RETURN, RETURN_AT) if RETURN in self.tpl.names() else None
        if back:
            self.log("  Thua cuộc, bấm Trở về")
            self.tap(*back.center)
            self._tapped = False
            self.sleep(3)
            return True
        if UPDATE in self.tpl.names() and self.see(screen, UPDATE, ASK_AT):
            raise StuckError("Game có phiên bản mới, phải mở lại.")
        if NET_ASK in self.tpl.names() and self.see(screen, NET_ASK, ASK_AT):
            self.log("  Mất kết nối server, bấm kết nối lại")
            self.tap(*NET_ASK_OK)
            self._tapped = False
            self.sleep(3)
            return True
        if AD in self.tpl.names() and self.see(screen, AD, AD_AT):
            self.log("  Đóng bảng mời mua gói")
            self.tap(*AD_CLOSE)
            self._tapped = False
            self.sleep(1.5)
            return True
        if NOTICE in self.tpl.names() and self.see(screen, NOTICE, NOTICE_AT):
            self.log("  Đóng bảng thông báo của game")
            self.tap(*NOTICE_CLOSE)
            self._tapped = False
            self.sleep(2)
            return True
        ad = self.see(screen, AD_REMOVE) if AD_REMOVE in self.tpl.names() else None
        if ad:
            self.log("  Đóng quảng cáo (bấm X cạnh nhãn Remove Ads)")
            self.tap(ad.center[0] + AD_REMOVE_X, ad.center[1])
            self._tapped = False
            self.sleep(1.5)
            return True
        if AD_DOWNLOAD in self.tpl.names() and self.see(screen, AD_DOWNLOAD):
            self.log("  Đóng quảng cáo tải game (không bấm Download)")
            self.tap(*AD_DOWNLOAD_CLOSE)
            self._tapped = False
            self.sleep(1.5)
            return True
        for name in self.tpl.names():
            if not name.startswith("popup_"):
                continue
            if name.startswith("popup_blank_partner"):  # nền đổi màu theo độ hiếm R/SR/SSR
                m = next(iter(self.tpl.find_all(screen, name, 0.8, any_color=True)), None)
            else:
                m = self.see(screen, name)
            if m:
                self.log(f"  Đóng popup ({name})")
                self.tap(*(self.blank(screen) if name.startswith("popup_blank_") else m.center))
                self._tapped = False  # chờ đủ cho popup tắt hẳn, kẻo bấm lần hai trúng màn phía sau
                self.sleep(1.5)
                return True
        if any(self.tpl.is_dimmed(screen, a) for a in DIM_ANCHORS) and not any(self.see(screen, d) for d in DIALOGS):
            self.sleep(0.4)
            again = self.shot()
            if not any(self.tpl.is_dimmed(again, a) for a in DIM_ANCHORS):
                return True  # chỉ là hiệu ứng chuyển cảnh, không chạm
            self.log("  Đóng popup (màn hình bị phủ mờ)")
            self.tap(*self.blank(again))
            self._tapped = False
            self.sleep(2)
            return True
        return False

    def go_home(self, timeout=90):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            screen = self.shot()
            if self.see(screen, HOME):
                self.fence = None
                return
            if "kv_switch" in self.tpl.names() and self.see(screen, "kv_switch"):
                self.tap(518, 406)  # "Hủy" chuyển sang kiếm khác
                self.sleep(2)
                continue
            if "kv_leave" in self.tpl.names() and self.see(screen, "kv_leave"):
                self.tap(758, 415)  # "Xác nhận" rời bản đồ liên server
                self.sleep(3)
                continue
            # Ứng dụng bị tắt giữa trận Ai Là Gián Điệp: chờ hết trận rồi thoát, trận đó vẫn được tính.
            if "gd_exit" in self.tpl.names():
                from . import gian_diep
                if gian_diep.in_match(self, screen):
                    gian_diep.sit_out(self)
                    self.log(f"  Xong trận Ai Là Gián Điệp thứ {gian_diep.add_match()} của tuần này")
                    end = time.monotonic() + timeout
                    continue
            # Ứng dụng bị tắt giữa lớp Lớp Học Tư Bản: chờ hết lớp rồi thoát.
            if "lh_day" in self.tpl.names():
                from . import lop_hoc
                if lop_hoc.in_match(self, screen):
                    lop_hoc.sit_out(self)
                    self.log("  Xong một lớp Lớp Học Tư Bản")
                    end = time.monotonic() + timeout
                    continue
            # Mục trước bị ngắt giữa trận: không có nút về sảnh, phải bỏ qua trận trước.
            fight = self.see(screen, "battle_skip", SKIP_AT) if "battle_skip" in self.tpl.names() else None
            if fight:
                self.log("  Còn trận đang đánh dở, bấm bỏ qua trận")
                self.tap(*fight.center)
                self.sleep(2)
                continue
            # Odin bị ngắt lúc đang chọn chiến lợi phẩm: phải chọn xong mới ra được.
            if "odin_pick" in self.tpl.names() and self.see(screen, "odin_pick"):
                from .odin import prepare
                prepare(self)
                continue
            if self.dismiss_popup(screen):
                continue
            button = self.see(screen, HOME_BUTTON)
            # Khi Kiếm Vực đang diễn ra, bản đồ và màn chọn kiếm chỉ có nút lùi, không có nút về sảnh.
            if not button and "kv_area" in self.tpl.names() and self.see(screen, ["kv_area", "kv_map"]):
                self.tap(32, 33)
                self.sleep(3)
                continue
            # Màn chờ Ai Là Gián Điệp: đang ghép thì hủy trước, rồi lùi ra.
            if not button and "gd_start" in self.tpl.names():
                queueing = self.see(screen, "gd_cancel")
                if queueing or self.see(screen, "gd_start"):
                    self.tap(*(queueing.center if queueing else (32, 33)))
                    self.sleep(3)
                    continue
            # Màn mở lớp của Lớp Học Tư Bản chỉ có nút lùi.
            if not button and "lh_open" in self.tpl.names() and self.see(screen, "lh_open"):
                self.tap(32, 33)
                self.sleep(3)
                continue
            # Danh sách Không Gian Ma Trận cũng chỉ có nút lùi.
            if not button and "mt_quick" in self.tpl.names() and self.see(screen, "mt_quick"):
                self.tap(32, 33)
                self.sleep(3)
                continue
            if button:
                self.tap(*button.center)
                # Chờ màn cũ biến mất: bấm lần hai lúc đã về sảnh sẽ trúng khung chat.
                for _ in range(12):
                    self.sleep(0.5)
                    if not self.see(self.shot(), HOME_BUTTON):
                        break
            elif any(self.see(screen, d) for d in DIALOGS):
                self.tap(*BLANK)
                self.sleep(2)
            else:
                self.sleep(2)  # đang tải hoặc màn hình lạ: chỉ chờ, không chạm bừa
        raise StuckError("Không về được sảnh chính (màn hình lạ).")

    def restart_game(self):
        """Kẹt ở màn lạ: tắt hẳn game rồi mở lại cho về sảnh. Không được nữa thì StuckRun."""
        self.check_stop()
        self.save_error("ket_man")  # để sau này thêm mẫu cho màn này
        if self.restarts >= MAX_RESTARTS:
            raise StuckRun(f"game lại kẹt sau {MAX_RESTARTS} lần mở lại, dừng lượt chạy. Hãy xem ảnh ket_man trong data/errors")
        self.restarts += 1
        self.log(f"Kẹt ở màn hình lạ, tắt và mở lại game (lần {self.restarts}/{MAX_RESTARTS})...")
        try:
            self.fence = None
            self.dev.stop_game()
            for _ in range(10):
                if not self.dev.game_running():
                    break
                self.sleep(1)
            else:
                raise DeviceError("không tắt được game")
            self.ensure_ready(retry=False)
        except StuckRun:
            raise
        except (FlowError, DeviceError) as e:
            raise StuckRun(f"đã mở lại game mà vẫn không về được sảnh, dừng lượt chạy ({e})") from e

    def recover_device(self):
        """Mất kết nối máy ảo giữa chừng: nối lại rồi về sảnh. Không được thì StuckRun, kẻo mọi mục sau đều lỗi theo."""
        self.check_stop()
        if self.restarts >= MAX_RESTARTS:
            raise StuckRun(f"máy ảo lại mất kết nối sau {MAX_RESTARTS} lần cứu, dừng lượt chạy")
        self.restarts += 1
        self.log(f"Mất kết nối máy ảo, đang nối lại (lần {self.restarts}/{MAX_RESTARTS})...")
        try:
            self.fence = None
            self.ensure_ready()
        except StuckRun:
            raise
        except (FlowError, DeviceError) as e:
            raise StuckRun(f"không nối lại được máy ảo, dừng lượt chạy ({e})") from e

    def ensure_ready(self, retry=True):
        """Máy ảo và game sẵn sàng, đang ở sảnh. retry: mở game mà kẹt thì được tắt đi mở lại."""
        self.dev.mumu_info()  # thiếu MuMuManager thì báo ngay, không thử mở lại máy ảo
        try:
            self._start_device()
        except DeviceError as e:
            if self.rebooted:
                raise
            self.rebooted = True
            self.log(f"Máy ảo không trả lời ({e}) Tắt và mở lại máy ảo...")
            self._stop_device()
            self._start_device()
        if self.dev.game_running():
            try:
                self.go_home()
            except StuckError:
                if not retry:
                    raise
                self.restart_game()
            return
        self.log("Mở game...")
        try:
            self.dev.launch_game()
            self._wait_landscape(120)
            self.go_home(timeout=240)
        except (StuckError, NotOpened):
            if not retry:
                raise
            self.restart_game()

    def _stop_device(self):
        self.dev.shutdown_mumu()
        for wait in (30, 15):
            end = time.monotonic() + wait
            while time.monotonic() < end:
                if not self.dev.mumu_info().get("is_process_started"):
                    return
                self.sleep(2)
            self.dev.kill_mumu()
        if self.dev.mumu_info().get("is_process_started"):
            raise DeviceError("Không tắt được máy ảo đang treo, hãy khởi động lại MuMu.")

    def _start_device(self):
        info = self.dev.mumu_info()
        opened = not info.get("is_process_started")
        if opened:
            self.log("Mở MuMu...")
            self.dev.launch_mumu()
        end = time.monotonic() + 240
        while True:
            info = self.dev.mumu_info()
            if opened:  # ghi ngay: bị dừng giữa lúc khởi động thì vẫn biết máy ảo này do ứng dụng mở
                self.launched = info.get("pid") or self.launched
            if info.get("is_android_started"):
                break
            if time.monotonic() > end:
                raise DeviceError("MuMu không khởi động xong sau 4 phút.")
            self.sleep(4)
        self.log(f"Đã kết nối {self.dev.connect()}")
        if opened and self.close_manager and power.close_manager():
            self.log("Đã đóng cửa sổ quản lý MuMuPlayer.")

    def _wait_landscape(self, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.check_stop()
            img = self.dev.screenshot()
            if img.shape[1] > img.shape[0] and self.dev.game_running():
                return
            self.sleep(3)
        raise NotOpened("Game không mở lên được.")

    # ---- chạy quy trình ---------------------------------------------------
    def wait_for(self, name, step=None):
        step = step or {}
        end = time.monotonic() + step.get("timeout", 12)
        while True:
            screen = self.shot()
            m = self.see(screen, name, step)
            if m:
                return m
            if time.monotonic() > end:
                return None
            # "popups": false khi bảng đang chạy cũng có nút X, đóng nó là hủy giữa chừng.
            if not step.get("popups", True) or not self.dismiss_popup(screen):
                self.sleep(max(0.2, 0.8 * self.speed))

    def _wait_still(self, s):
        """Chờ ảnh hiện và đứng yên: bấm lúc màn hình còn đang trượt vào thì game không nhận."""
        m = self.wait_for(s["image"], s)
        for _ in range(8):
            if not m:
                return None
            self.sleep(0.1)
            now = self.see(self.shot(), s["image"], s)
            if now and abs(now.x - m.x) + abs(now.y - m.y) <= 2:
                return now
            m = now or self.wait_for(s["image"], s)
        return m

    def run_flow(self, flow):
        if self.progress.get("flow") != flow.get("id"):
            self.progress = {"flow": flow.get("id")}
        self.careful = is_trade(flow)
        self.phase = ""
        self.go_home()
        self.phase = "đang làm"
        for i, step in enumerate(mark_fixed(flow["steps"]), 1):
            try:
                self._step(step)
            except AlreadyDone:
                self.log("  Nhiệm vụ này hôm nay đã xong.")
                break
            except KeyError as e:
                raise FlowError(f"bước {i}: {e.args[0]}") from e
            except FlowError as e:
                raise type(e)(f"bước {i}: {e}") from e  # giữ loại lỗi: StuckError phải mở lại game
        self.progress = {}
        self.phase = "xong"
        self.go_home()

    def _step(self, s):
        kind = s["do"]
        if "unless" in s and self.see(self.shot(), s["unless"], {"threshold": s.get("unless_threshold", DEFAULT_THRESHOLD)}):
            return  # ảnh này đang hiện nghĩa là bước không cần làm nữa
        if kind == "tap":
            m = self._wait_still(s)
            if not m:
                if s.get("optional"):
                    return
                raise FlowError(f"không thấy '{s['image']}'")
            self.tap(*m.center)
        elif kind in ("tap_xy", "swipe"):
            if not self.wait_for(s["require"], {"timeout": s.get("timeout", 12), "threshold": s.get("threshold", DEFAULT_THRESHOLD),
                                                 "popups": s.get("popups", True), "any_color": s.get("any_color", False)}):
                raise FlowError(f"không đúng màn hình (cần thấy '{s['require']}')")
            if kind == "tap_xy":
                self.tap(*s["at"])
            else:
                self.dev.swipe(*s["from"], *s["to"], s.get("ms", 600))
        elif kind == "wait":
            if not self.wait_for(s["image"], s) and not s.get("optional"):
                raise FlowError(f"chờ mãi không thấy '{s['image']}'")
            return
        elif kind == "skip_battle":
            self._skip_battle(s)
            return
        elif kind == "tap_all":
            self._tap_all(s)
            return
        elif kind == "buy":
            from .shop import buy  # shop.py cần bot.py, nên nạp ở đây
            buy(self, s)
            return
        elif kind == "gift":
            from .gift import run
            run(self, s)
            return
        elif kind == "workshop":
            from .workshop import run
            run(self, s)
            return
        elif kind == "sword":
            from .kiem_vuc import run
            run(self, s)
            return
        elif kind == "plaza":
            from .ngay_tu_do import run
            run(self, s)
            return
        elif kind == "spy":
            from .gian_diep import run
            run(self, s)
            return
        elif kind == "classroom":
            from .lop_hoc import run
            run(self, s)
            return
        elif kind == "guild_war":
            from .doi_khang_hoi import run
            run(self, s)
            return
        elif kind == "round_table":
            from .ban_tron import run
            run(self, s)
            return
        elif kind == "realm":
            from .hu_canh import run
            run(self, s)
            return
        elif kind == "odin_ready":
            from .odin import prepare
            prepare(self)
            return
        elif kind == "explore":
            from .explore import run
            run(self, s)
            return
        elif kind == "sweep":
            from .explore import sweep
            sweep(self, s)
            return
        elif kind == "pvp":
            from .pvp import run
            run(self, s)
            return
        elif kind == "scan_tap":
            self._scan_tap(s)
            return
        elif kind == "repeat":
            self._repeat(s)
            return
        elif kind == "note":
            found = self.wait_for(s["image"], {"timeout": 4, **s})
            text = s.get("found" if found else "missing")
            if text:
                self.log(f"  {text}")
            return
        elif kind == "tap_random":
            if not self.wait_for(s["image"], s):
                raise FlowError(f"không thấy '{s['image']}'")
            found = self.tpl.find_all(self.shot(), s["image"], s.get("threshold", DEFAULT_THRESHOLD), s.get("region"))
            if not found:
                raise FlowError(f"'{s['image']}' vừa biến mất")
            pick = random.choice(found)
            self.log(f"  Chọn ngẫu nhiên 1 trong {len(found)}")
            self.tap(*pick.center)
        elif kind == "goto_task":
            self._goto_task(s)
            return
        elif kind == "sleep":
            self.sleep(s["sec"])
            return
        elif kind == "home":
            self.go_home()
            return
        elif kind == "wait_home":
            self.go_home(s.get("timeout", 600))
            return
        after = s.get("after", 1.5)
        # Không có 'expect' thì không ai kiểm tra lại màn mới: bước "fixed" phải chờ đủ.
        if s.get("fixed") and "expect" not in s:
            self._tapped = False
        self.sleep(after if s.get("fixed") else max(0.3, after * self.speed))
        if "expect" in s:
            def again():
                source = s.get("require") or s["image"]
                m = self.see(self.shot(), source, s)
                if m:
                    self.tap(*(s["at"] if kind == "tap_xy" else m.center))
                    self.sleep(s.get("after", 1.5))
                return m
            self._expect(s, again)

    def _skip_battle(self, s):
        """Bấm bỏ qua trận tới khi bảng kết quả 'image' hiện ra: lúc trận vừa mở, game hay nuốt mất cú bấm."""
        end = time.monotonic() + s.get("timeout", 150)
        while time.monotonic() < end:
            screen = self.shot()
            if self.see(screen, s["image"], s):
                return
            button = self.see(screen, "battle_skip", SKIP_AT)
            if button:
                self.tap(*button.center)
                self._tapped = False
            self.sleep(1.5 if button else 0.5)
        raise FlowError("bấm bỏ qua mà trận vẫn chưa kết thúc")

    def _scan_tap(self, s):
        """Cuộn danh sách từ đầu tới cuối, bấm mọi nút khớp mẫu trên đường đi."""
        x1, y1, x2, y2 = s["region"]
        count, previous = 0, None
        for _ in range(s.get("pages", 20)):
            if not self.wait_for(s["require"]):
                raise FlowError(f"không đúng màn hình (cần thấy '{s['require']}')")
            for _ in range(8):
                m = self.see(self.shot(), s["image"], s)
                if not m:
                    break
                self.tap(*m.center)
                count += 1
                self.sleep(2)
                if not self.wait_for(s["require"]):
                    raise FlowError(f"không đúng màn hình (cần thấy '{s['require']}')")
            view = self.shot()[y1:y2, x1:x2].astype("int16")
            if previous is not None and abs(view - previous).mean() < 2:
                break
            previous = view
            self.dev.swipe(*s["from"], *s["to"], 700)
            self.sleep(1.3)
        self.log(f"  Đã bấm '{s['image']}' {count} lần")

    def _repeat(self, s):
        """Lặp 'times' lần, dừng sớm khi thấy 'until' hoặc khi không còn thấy 'while'.

        Số lần đã xong được nhớ lại: game crash rồi chạy lại thì chỉ làm nốt phần còn thiếu.
        """
        key = s.get("key", "repeat")
        while self.progress.get(key, 0) < s["times"]:
            checkpoint(self)
            report(self, self.progress.get(key, 0), s["times"])
            if "while" in s and not self.wait_for(s["while"], {"timeout": s.get("while_timeout", 12),
                                                               "threshold": s.get("while_threshold", DEFAULT_THRESHOLD),
                                                               "region": s.get("while_region"),
                                                               "any_color": s.get("while_any_color", False)}):
                self.log(f"  Không còn lượt nữa (đã làm {self.progress.get(key, 0)})")
                break
            if "until" in s and self.wait_for(s["until"], {"timeout": 2, "threshold": s.get("until_threshold", DEFAULT_THRESHOLD),
                                                           "region": s.get("until_region")}):
                break
            for step in s["steps"]:
                self._step(step)
            self.progress[key] = self.progress.get(key, 0) + 1
            self.log(f"  Xong lượt {self.progress[key]}/{s['times']}")

    def _goto_task(self, s):
        """Mở Nhiệm Vụ Ngày, tìm đúng nhiệm vụ theo tên rồi bấm Chuyển đến cùng hàng."""
        self._step({"do": "tap_xy", "at": [41, 187], "require": HOME, "after": 3})
        if not self.wait_for("tasks_title"):
            raise FlowError("không mở được Nhiệm Vụ Ngày")
        area = (slice(150, 555), slice(576, 860))
        previous = None
        for _ in range(25):
            screen = self.shot()
            # any_color: nhiệm vụ đã nhận thưởng bị xám màu nhưng vẫn cần nhận ra tên.
            rows = self.tpl.find_all(screen, s["image"], region=[560, 140, 870, 562], any_color=True)
            if rows:
                y = rows[0].center[1]
                go = self.see(screen, "task_go", {"region": [1050, max(140, y - 45), 1250, min(562, y + 45)]})
                if go:
                    self.tap(*go.center)
                    self.sleep(s.get("after", 4))
                    return
                if 170 < y < 515:  # cả hàng đang hiện trọn (hàng đầu ở y=184)
                    raise AlreadyDone()
            view = screen[area].astype("int16")
            if previous is not None and abs(view - previous).mean() < 2:
                break  # vuốt mà danh sách không nhúc nhích: đã tới cuối
            previous = view
            self._step({"do": "swipe", "from": [700, 490], "to": [700, 290], "ms": 800, "require": "tasks_title", "after": 1.2, "fixed": True})
        raise FlowError(f"không tìm thấy nhiệm vụ '{s['image']}' trong danh sách")

    def _tap_all(self, s):
        count = misses = 0
        while count < s.get("max", 15) and misses < 2:
            screen = self.shot()
            if "until" in s and self.see(screen, s["until"], {"threshold": s.get("until_threshold", DEFAULT_THRESHOLD),
                                                              "region": s.get("until_region")}):
                self.log("  Đã hết lượt hôm nay")
                break
            m = self.see(screen, s["image"], s)
            if m:
                dx, dy = s.get("offset", (0, 0))  # bấm lệch khỏi ảnh mẫu, vd. ảnh là chấm đỏ ở góc ô quà
                self.tap(m.center[0] + dx, m.center[1] + dy)
                count += 1
                misses = 0
                self.sleep(s.get("after", 2))
            elif not self.dismiss_popup(screen):
                misses += 1
                self.sleep(1)
        self.log(f"  Đã bấm '{s['image']}' {count} lần")


def _attempt(bot, flow):
    """Chạy một quy trình; game crash hoặc kẹt ở màn lạ thì mở lại và làm lại một lần.

    Quy trình có thể tốn Kim Cương mà đã làm dở thì không làm lại, để không bao giờ trả tiền hai lần.
    """
    try:
        bot.run_flow(flow)
    except (FlowError, DeviceError) as e:
        try:
            running = bot.dev.game_running()
        except DeviceError:
            phase = bot.phase
            bot.recover_device()
            if phase == "xong":
                return
            if phase and flow.get("spends"):
                raise FlowError("máy ảo mất kết nối giữa chừng; không tự chạy lại vì quy trình này có thể tốn Kim Cương") from e
            bot.run_flow(flow)
            return
        if running:
            if not isinstance(e, StuckError):
                raise
            phase = bot.phase
            bot.restart_game()
            if phase == "xong":  # làm hết các bước rồi mới kẹt lúc về sảnh
                return
            if phase and flow.get("spends"):
                raise FlowError(f"{e} Đã mở lại game; không tự chạy lại vì quy trình này có thể tốn Kim Cương") from e
            bot.run_flow(flow)
            return
        bot.log("Game đã bị tắt hoặc crash, đang mở lại...")
        bot.ensure_ready()
        if flow.get("spends"):
            raise FlowError("game crash giữa chừng; không tự chạy lại vì quy trình này có thể tốn Kim Cương")
        bot.run_flow(flow)


def _grab_lixi(bot):
    """Nhận lì xì nổi giữa hai mục. Chỉ là phần thêm: có lỗi thì bỏ qua, không làm hỏng lượt chạy."""
    if getattr(bot, "auto_lixi", False):
        from .li_xi import grab
        try:
            grab(bot)
        except (FlowError, DeviceError) as e:
            bot.log(f"Không nhận được lì xì nổi: {e}")


def run_flows(bot, flows, state=None, allow_spend=False, on_status=lambda fid, st: None, force=False, options=None, skip=()):
    """Chạy lần lượt; một quy trình lỗi không làm dừng các quy trình sau. Trả về {id: trạng thái}."""
    state = state or State()
    result = {}

    def status(fid, st):
        result[fid] = st
        on_status(fid, st)

    take_skip = getattr(getattr(bot, "stop", None), "take_skip", lambda: False)
    queue = list(flows)
    again = set()  # mục phải làm lại dù hôm nay đã xong
    while queue:
        take_skip()  # bấm bỏ qua đúng lúc mục trước vừa xong: không được bỏ nhầm mục sau
        checkpoint(bot)
        # Mục chỉ mở trong ít phút mà đang mở thì chen lên trước, kẻo lỡ giờ.
        flow = next((f for f in queue if is_live(f)), queue[0])
        queue.remove(flow)
        fid = flow["id"]
        flow = resolve(flow, (options or {}).get(fid))
        if fid in skip and fid not in again:  # đã xong trong lượt chạy vừa bị ngắt
            continue
        if fid in getattr(getattr(bot, "stop", None), "dropped", ()):
            status(fid, "xong" if state.today().get(fid) == "xong" else "bỏ qua")
            bot.log(f"↷ Bỏ qua {flow['name']} theo yêu cầu của bạn.")
            continue
        if is_closed(flow):
            status(fid, CLOSED)
            bot.log(f"Bỏ qua {flow['name']}: hôm nay không mở.")
            continue
        if is_missed(flow):
            status(fid, "xong" if state.today().get(fid) == "xong" else MISSED)
            bot.log(f"Bỏ qua {flow['name']}: chỉ mở {opens_at(flow)}–{flow['closes']}.")
            continue
        if not is_open(flow):
            status(fid, WAITING)
            bot.log(f"Bỏ qua {flow['name']}: {opens_at(flow)} mới mở, hãy chạy lại sau giờ đó.")
            continue
        if not force and fid not in again and not flow.get("repeat") and state.today().get(fid) == "xong":
            status(fid, "xong")
            bot.log(f"Bỏ qua {flow['name']}: hôm nay đã làm.")
            continue
        if flow.get("spends") and not allow_spend:
            status(fid, "bỏ qua")
            bot.log(f"Bỏ qua {flow['name']}: có thể tốn Kim Cương mà bạn chưa cho phép trong Cài đặt.")
            continue
        _grab_lixi(bot)  # trước "đang chạy": lúc đó mới bắt đầu đo Kim Cương của mục
        started = False
        try:
            status(fid, "đang chạy")
            started = True
            bot.log(f"▶ {flow['name']}")
            _attempt(bot, flow)
        except Stopped:
            # Bỏ qua giữa chừng cũng ghi "đã dừng": mục tốn Kim Cương phải được xem lại như khi bị ngắt.
            if started:
                status(fid, "đã dừng")
            if not take_skip():
                raise
            bot.log(f"↷ Bỏ qua {flow['name']}, sang mục kế.")
        except (FlowError, DeviceError) as e:
            status(fid, "lỗi")
            state.mark(fid, "lỗi")
            bot.log(f"✖ {flow['name']}: {e}")
            bot.save_error(fid)
            if isinstance(e, StuckRun):
                raise
        else:
            status(fid, "xong")
            state.mark(fid, "xong")
            bot.log(f"✔ {flow['name']}")
            # "then": mục phải chạy lại sau mục này, vd. nhận Tín Chỉ sau Giải Đấu. Còn trong hàng đợi thì giữ nguyên chỗ.
            after = flow.get("then")
            if after:
                again.add(after)
                if not any(f["id"] == after for f in queue):
                    queue[:0] = [f for f in load_flows() if f["id"] == after]
    _grab_lixi(bot)
    return result
