from pathlib import Path

import pytest

from drdaily import bot as B
from drdaily import gift, plan
from drdaily.vision import Templates, read_image

img = lambda n: read_image(Path(__file__).parent / "gift" / f"{n}.png")


class Fake(B.Bot):
    """Màn hình đổi theo từng cú chạm, lấy lần lượt từ danh sách."""

    def __init__(self, *screens):
        super().__init__(None, log=lambda *_: None, templates=Templates())
        self.screens, self.taps = list(screens), []

    def shot(self): return self.screens[0].copy()
    def sleep(self, s): pass
    def _step(self, s): pass

    def tap(self, *at):
        self.taps.append(at)
        if len(self.screens) > 1:
            self.screens.pop(0)


@pytest.fixture(autouse=True)
def short_waits(monkeypatch):
    wait = B.Bot.wait_for
    monkeypatch.setattr(B.Bot, "wait_for", lambda self, name, step=None: wait(self, name, {**(step or {}), "timeout": 0}))


def test_ready_milestones():
    ready = lambda n: [p for p, (flower, _) in gift.MILESTONES.items() if gift.is_ready(Fake(), img(n), flower)]
    assert ready("tree") == [500, 1000]


def test_tree_claims_lit_milestones_and_never_waters():
    lit, box = img("tree"), img("tree_box")
    half, done = lit.copy(), lit.copy()
    half[325:370, 180:225] = done[325:370, 180:225] = done[180:225, 235:280] = 90
    b = Fake(lit, box, half, box, done)
    gift.tree(b)
    assert [t[0] for t in b.taps] == [90, pytest.approx(818, abs=5), 143, pytest.approx(818, abs=5)]
    assert not any(1024 <= x <= 1206 and 605 <= y <= 655 for x, y in b.taps)


def test_mail_taps_claim_once_and_never_delete():
    b = Fake(img("mail"), img("mail_done"))
    gift.mail(b)
    assert len(b.taps) == 1 and abs(b.taps[0][0] - 310) < 5 and abs(b.taps[0][1] - 577) < 5
    cleared = img("mail")
    cleared[555:600, 150:466] = img("mail_done")[555:600, 150:466]  # nút đã thành "Xóa nhanh"
    b = Fake(cleared)
    gift.mail(b)
    assert b.taps == []


def test_gift_flows_run_again_every_time():
    flows = {f["id"]: f for f in B.load_flows()}
    assert all(flows[i]["repeat"] and plan.section_of(flows[i]) == "nhan_thuong" for i in ("cay_anh_dao", "thu"))


def test_guild_map_is_not_confused_with_other_screens():
    t = Templates()
    assert t.find(img("guild"), "guild_tree") and not any(t.find(img(n), "guild_tree") for n in ("tree", "tree_box", "mail", "mail_done"))


# ---- màn có gói bán tiền --------------------------------------------------
class Dev:
    def __init__(self, front="com.vnlz.gp"):
        self.front, self.taps, self.cmds = front, [], []

    def tap(self, *at): self.taps.append(at)
    def support_button(self): return None
    def shell(self, cmd): self.cmds.append(cmd)
    def foreground_package(self): return self.front
    def screenshot(self): return None

    def check_resolution(self, img):
        raise B.DeviceError("màn hình dọc")


def guarded():
    b = B.Bot(Dev(), log=lambda *_: None, templates=Templates())
    b.fence = list(B.PAY_ZONES)
    return b


@pytest.mark.parametrize("at", [(640, 665), (617, 264), (990, 473), (1195, 320), (1110, 30), (820, 587), (1240, 30)])
def test_fence_blocks_every_pack_and_top_up_button(at):
    b = guarded()
    with pytest.raises(B.FlowError, match="chặn"):
        b.tap(*at)
    assert b.dev.taps == []


def test_fence_allows_tabs_home_and_title_bar():
    b = guarded()
    for at in (B.PAY_BLANK, (224, 33), (92, 170), (92, 216), (92, 264)):
        b.tap(*at)
    assert len(b.dev.taps) == 5


def test_one_tap_then_locked_again():
    b = guarded()
    gift.tap_once(b, 617, 264)
    with pytest.raises(B.FlowError):
        b.tap(617, 264)
    assert b.dev.taps == [(617, 264)]


def test_popups_on_pay_pages_are_closed_at_title_bar_even_when_dimmed():
    b = B.Bot(Dev(), log=lambda *_: None, templates=Templates())
    for n in ("x2", "n1", "n2", "n3", "p2", "p3"):  # n1: bảng thưởng đang phủ mờ
        assert b.blank(img(n)) == B.PAY_BLANK, n
    assert b.blank(img("tree")) == b.blank(img("mail")) == B.BLANK


def test_payment_box_is_cancelled_with_back_key_not_touched():
    b = B.Bot(Dev(B.STORE), log=lambda *_: None, templates=Templates())
    b._wait_memory = lambda: None
    with pytest.raises(B.FlowError, match="chưa mua"):
        b.shot()
    assert b.dev.cmds == ["input keyevent 4"] and b.dev.taps == []


def test_free_button_only_on_free_gifts():
    assert gift.free_button(Fake(img("n2")), *gift.CARD)
    assert gift.free_button(Fake(img("n3")), *gift.ROW)
    for n in ("x2", "n1", "n3"):  # x2: quà đã nhận, đúng chỗ đó là gói 55.000đ
        assert gift.free_button(Fake(img(n)), *gift.CARD) is None, n
    for n in ("x2", "n2"):
        assert gift.free_button(Fake(img(n)), *gift.ROW) is None, n


def test_price_under_a_free_label_is_refused():
    screen = img("n2")
    screen[245:285, 540:716] = img("x2")[245:285, 540:716]  # nhãn miễn phí nhưng nút ghi 55.000đ
    assert gift.free_button(Fake(screen), *gift.CARD) is None


def test_home_screen_lifts_the_fence(monkeypatch):
    b = guarded()
    monkeypatch.setattr(b, "shot", lambda: None)
    monkeypatch.setattr(b, "see", lambda screen, name, step=None: name == B.HOME)
    b.go_home()
    assert b.fence is None


def test_waits_for_sliding_card():
    still = img("n2")
    sliding = still.copy()
    sliding[104:] = still[100:-4]
    b = Fake()
    shots = iter([sliding, still, still])
    b.shot = lambda: next(shots)
    assert gift.free_button(b, *gift.CARD) == (618, 265)


def test_contract_taps_only_the_open_day(monkeypatch):
    monkeypatch.setattr(gift, "close_reward", lambda *a: True)
    b = Fake(img("contract"))
    assert gift.contract(b) and len(b.taps) == 1
    x, y = b.taps[0]
    assert abs(x - 1080) < 8 and abs(y - 351) < 8
    b = Fake(img("p3"))
    assert not gift.contract(b) and b.taps == []


def test_ice_box_is_not_unticked():
    assert not gift.is_ticked(img("p3")) and gift.is_ticked(img("ice_done"))
    b = Fake(img("ice_done"))
    assert not gift.ice(b) and b.taps == []


def test_cards_claim_once_and_never_buy(monkeypatch):
    monkeypatch.setattr(gift, "close_reward", lambda *a: True)
    b = Fake(img("deal_done"), img("card"), img("card_done"))
    gift.cards(b)
    (tx, ty), (x, y) = b.taps  # tab, rồi đúng một cú vào Nhận Ngay
    assert tx < 190 and abs(ty - 263) < 5 and abs(x - 1110) < 5 and abs(y - 657) < 5


def test_cards_already_claimed_or_button_turned_into_a_price():
    assert gift.card_button(Fake(img("card"))) and gift.card_button(Fake(img("card_done"))) is None
    screen = img("card")
    screen[630:682, 1030:1190] = screen[540:592, 590:750]  # chỗ nút thành "đ109000 mua Thẻ Tháng"
    assert gift.card_button(Fake(screen)) is None


def test_stone_uses_only_the_stamina_stone():
    b = Fake(img("stone"), img("stone"), img("stone_box"), img("n1"))
    gift.stone(b)
    assert [(round(x, -1), round(y, -1)) for x, y in b.taps] == [(270, 140), (1150, 660), (790, 500)]


def test_stone_without_energy_or_other_stone_is_left_alone():
    b = Fake(img("stone_low"))
    gift.stone(b)
    assert len(b.taps) == 1 and b.taps[0][0] < 320  # chỉ chọn đá, không bấm Dùng
    none = img("stone")
    none[85:190, 215:320] = none[85:190, 600:705]  # không có Đá Thể Lực
    b = Fake(none)
    gift.stone(b)
    assert b.taps == []


def test_vip_section_has_cards_and_stone():
    flows = {f["id"]: f for f in B.load_flows()}
    assert {i for i, f in flows.items() if plan.section_of(f) == "vip"} == {"the_vip", "da_the_luc", "da_tap_luyen"}


def test_element_claims_then_closes_away_from_the_buttons():
    b = Fake(*map(img, ("kh_ready", "kh_reward", "kh_ready")))
    gift.element(b)
    assert b.taps == [(1066, 520), (160, 600)]


def test_element_with_nothing_to_claim_is_fine():
    b = Fake(img("kh_ready"))
    gift.element(b)
    assert b.taps == [(1066, 520)] * 2
    assert Templates().find(img("kh_support"), "kh_entry") and not Templates().find(img("kh_ready"), "kh_entry")


def test_diary_claims_once():
    b = Fake(*map(img, ("nk_manor", "nk_news", "nk_ready", "nk_reward")))
    gift.diary(b)
    assert b.taps[:2] == [(1225, 679), (330, 244)] and len(b.taps) == 3
    assert abs(b.taps[2][0] - 970) < 5 and abs(b.taps[2][1] - 539) < 5


def test_diary_without_rewards_never_taps_the_grey_button():
    b = Fake(*map(img, ("nk_manor", "nk_news", "nk_empty")))
    gift.diary(b)
    assert len(b.taps) == 2


def test_diary_stops_when_the_tab_does_not_open():
    b = Fake(*map(img, ("nk_manor", "nk_news")))
    with pytest.raises(B.FlowError, match="thẻ"):
        gift.diary(b)


def test_matrix_uses_stone_then_leaves_and_joins_again():
    b = Fake(*map(img, ("mt_in", "mt_energy", "mt_in", "nk_reward", "mt_in", "mt_leave", "mt_basic", "mt_list", "mt_new")))
    gift.matrix(b)
    assert b.taps[2:4] == [(135, 645), B.PAY_BLANK]  # nhận thưởng sau khi cộng giờ, trước khi thoát
    assert [(round(x, -1), round(y, -1)) for x, y in b.taps[:2] + b.taps[4:]] == [
        (1150, 240), (840, 510), (1240, 120), (760, 420), (1070, 650), (890, 650)]


def test_matrix_without_energy_stays():
    b = Fake(*map(img, ("mt_in", "mt_empty", "mt_in", "nk_reward", "mt_in")))
    gift.matrix(b)
    assert b.taps[1:] == [(943, 179), (135, 645), B.PAY_BLANK]  # đóng hộp rồi vẫn nhận thưởng, không thoát


def test_matrix_stays_when_someone_else_owns_it():
    b = Fake(*map(img, ("mt_new", "mt_not_owner")))
    gift.matrix(b)
    assert len(b.taps) == 1


def test_matrix_resumes_from_the_basic_matrix():
    b = Fake(*map(img, ("mt_basic", "mt_list", "mt_new", "mt_empty", "mt_new")))
    gift.matrix(b)
    assert len(b.taps) == 4 and b.taps[-1] == (943, 179)


def test_go_home_leaves_the_matrix_list_by_the_back_button():
    b = Fake(img("mt_list"), img("n1"))
    with pytest.raises(B.FlowError):
        b.go_home(timeout=0.5)
    assert b.taps[0] == (32, 33)


def used_roll():
    """Màn roll sau khi hết lượt miễn phí: nhãn mất, giá thành 1."""
    return img("ph_used")


def test_roll_taps_the_free_button_once():
    b = Fake(img("event_hall"), img("ph_free_roll"), img("ph_reward"), used_roll())
    gift.roll(b)
    assert len(b.taps) == 3
    assert 765 < b.taps[0][0] < 1075  # thẻ Đá Triết Gia
    assert abs(b.taps[1][0] - 871) < 5 and abs(b.taps[1][1] - 637) < 5
    assert b.taps[2] == B.PAY_BLANK


def test_roll_without_a_free_turn_never_taps():
    b = Fake(img("event_hall"), used_roll())
    gift.roll(b)
    assert len(b.taps) == 1  # chỉ mở thẻ


def test_roll_needs_both_free_label_and_zero_price():
    free, used = img("ph_free_roll"), used_roll()
    assert gift.free_roll(Fake(free))
    price = free.copy()
    price[655:690, 945:990] = used[655:690, 945:990]
    label = free.copy()
    label[685:708, 780:900] = used[685:708, 780:900]
    assert gift.free_roll(Fake(price)) is None and gift.free_roll(Fake(label)) is None


def test_roll_is_once_a_day_in_event_section():
    flow = next(f for f in B.load_flows() if f["id"] == "roll_da_triet_gia")
    assert plan.section_of(flow) == "su_kien" and not flow.get("repeat") and not flow["spends"]


def test_roll_reports_an_unreadable_label_instead_of_done():
    screen = img("ph_free_roll")
    screen[685:708, 780:900] = used_roll()[685:708, 780:900]  # giá 0 nhưng không thấy nhãn
    b = Fake(img("event_hall"), screen)
    with pytest.raises(B.FlowError, match="Miễn phí"):
        gift.roll(b)
    assert len(b.taps) == 1


VOID_PATH = ("hc_recruit", "hc_algo", "hc_shop3", "hc_free")


def test_void_gift_claims_only_the_free_box():
    b = Fake(*map(img, (*VOID_PATH, "hc_box", "hc_used")))
    gift.void(b)
    assert [(round(x, -1), round(y, -1)) for x, y in b.taps] == [(110, 490), (1190, 180), (150, 130), (570, 200), (780, 500)]


def test_void_gift_already_claimed_is_left_alone():
    b = Fake(*map(img, (*VOID_PATH[:3], "hc_used")))
    gift.void(b)
    assert len(b.taps) == 3


def test_void_stage_3_is_never_mistaken_for_stage_1():
    b = Fake(img("hc_recruit"), img("hc_algo"), img("hc_shop3"))  # bấm Giai đoạn 1 mà shop vẫn ở giai đoạn 3
    with pytest.raises(B.FlowError, match="Giai đoạn 1"):
        gift.void(b)
    assert gift.free_button(Fake(img("hc_shop3")), *gift.VOID) is None


def test_void_box_with_another_price_is_closed_not_bought():
    box = img("hc_box")
    box[484:520, 656:740] = box[440:476, 656:740]  # mất chữ "Miễn phí"
    b = Fake(*map(img, VOID_PATH), box, img("hc_free"))
    with pytest.raises(B.FlowError, match="không bấm Mua"):
        gift.void(b)
    assert abs(b.taps[-1][0] - 929) < 5 and abs(b.taps[-1][1] - 185) < 5


def test_contract_already_open_when_first_in_menu(monkeypatch):
    """Khế Ước đứng đầu menu thì game mở sẵn: không cần tab, nhận luôn ngày 1."""
    monkeypatch.setattr(gift, "close_reward", lambda *a: True)
    monkeypatch.setattr(gift, "enter_pay_page", lambda *a: None)
    monkeypatch.setattr(gift, "ice", lambda *a: False)
    b = Fake(img("contract_open"))
    with pytest.raises(B.FlowError):  # ảnh đứng yên nên không mở được tab kế
        gift.welfare(b)
    x, y = b.taps[0]
    assert abs(x - 572) < 8 and abs(y - 298) < 8
