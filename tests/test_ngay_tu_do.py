from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from drdaily import bot as B
from drdaily import ngay_tu_do as N
from drdaily.vision import Match, Templates, read_image

SCREEN = np.zeros((720, 1280, 3), np.uint8)


def flow():
    return next(f for f in B.load_flows() if f["id"] == "ngay_tu_do")


@pytest.mark.parametrize("day,clock,live", [
    (13, "19:54", False), (13, "19:55", True), (13, "20:19", True), (13, "20:20", False), (12, "20:00", False), (14, "20:00", False)])
def test_only_live_on_sunday_evening(day, clock, live):
    assert B.is_live(flow(), datetime.fromisoformat(f"2026-12-{day} {clock}").replace(tzinfo=B.VN)) == live


def test_options_reach_the_step():
    step = B.resolve(flow())["steps"][0]
    assert (step["place"], step["flag"], step["fight"], step["close"], step["goal"]) == ("Bắc", "Cờ Chủ", 1, flow()["closes"], 600)
    assert step["rally"] == 1
    assert B.resolve(flow(), {"tap_ket": "Không"})["steps"][0]["rally"] == 0
    _, place, flag, _, _ = flow()["options"]
    assert set(place["values"]) == set(N.PLACES) and set(flag["values"]) == set(N.FLAGS)


class Game:
    """Game giả: mỗi lượt hiện một màn, hết kịch bản thì sự kiện đóng."""
    stop = None

    def __init__(self, monkeypatch, script, seconds=1.5):
        self.script, self.i, self.now, self.taps, self.seconds = script, -1, 0.0, [], seconds
        self.flag = self.outer = False  # Hội đã đặt điểm tập kết; đang đứng ở Ngoại Vi
        monkeypatch.setattr(N.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(N, "checkpoint", lambda bot: None)

    def over(self):
        return self.i + 1 >= len(self.script)

    def shot(self):
        self.i += 1
        return SCREEN

    def see(self, screen, name, step=None):
        at, region = self.script[self.i], (step or {}).get("region")
        if name == "kv_fight":  # hai địch, nút ở y 232 và 311
            rows = [y for y in (232, 311) if region[1] <= y - 13 and y + 13 <= region[3]]
            return Match(1214, rows[0] - 13, 30, 26, 1.0) if at == "cờ" and rows else None
        if name == "kv_rally":
            return Match(1088, 655, 88, 28, 1.0)
        seen = {"kv_flag": self.flag, "td_outer": self.outer, "td_rest": at == "hồi phục",
                "td_flags": at == "bảng", "td_go": at == "bảng", "td_page": at == "bản đồ",
                "td_map": region == N.MAP_NEAR and at == "cờ" or region == N.MAP_FAR and at == "đường"}
        return Match(0, 0, 10, 10, 1.0) if seen.get(name) else None

    class tpl:
        get = staticmethod(lambda name: SCREEN)

    def tap(self, x, y):
        self.taps.append((x, y))

    def sleep(self, sec):
        self.now += self.seconds

    def log(self, text):
        pass


def play(game, **step):
    game.left = N.stay(game, {"place": "Bắc", "flag": "Cờ Chủ", "rally": 0, "fight": 0, "goal": 0, **step}, game.over)
    return game.taps


def test_walks_from_the_map_to_the_flag(monkeypatch):
    game = Game(monkeypatch, ["bản đồ", None, "đường", "bảng", "đường", "cờ"])
    assert play(game, flag="Cờ Phải") == [N.PLACES["Bắc"], (60, 160), N.FLAGS["Cờ Phải"]]


def test_only_ever_enters_the_chosen_plaza(monkeypatch):
    taps = play(Game(monkeypatch, ["bản đồ"] * 40))
    assert len(taps) > 2 and set(taps) == {N.PLACES["Bắc"]}


def test_goes_back_at_once_after_running_out_of_stamina(monkeypatch):
    assert play(Game(monkeypatch, ["bảng", "cờ", None, "đường"])) == [N.FLAGS["Cờ Chủ"], (60, 160)]


def test_fights_the_weakest_and_waits_out_the_cooldown(monkeypatch):
    game = Game(monkeypatch, ["cờ"] * 20)
    assert play(game, fight=1) == [(1229, 311)] * 2
    assert play(Game(monkeypatch, ["cờ"] * 20)) == []


def test_reports_being_thrown_out(monkeypatch):
    with pytest.raises(B.FlowError):
        play(Game(monkeypatch, [None] * 60))


@pytest.mark.parametrize("scores,left", [
    ([590, 598, 602, 604], True), ([590, 602], True), ([596, 598], False),
    ([602], False),                       # mới đọc một lần thì chưa tin
    ([360, 866, 364, 368], False),        # đọc sai một lần
    ([598, None, None, 602], True)])      # thông báo che mất số vài lần
def test_leaves_at_the_goal(monkeypatch, scores, left):
    game = Game(monkeypatch, ["cờ"] * len(scores))
    feed = iter(scores)
    monkeypatch.setattr(N, "points", lambda reader, screen: next(feed))
    play(game, goal=600)
    assert game.left is left


def digits(text):
    """Dòng số như trong game, ghép từ các mẫu chữ số."""
    reader = N.Reader()
    glyphs = dict(reversed([g for g in reader.glyphs if g[0].isdigit()]))
    screen, x = SCREEN.copy(), N.POINTS[0] + 1
    for c in text:
        g = glyphs[c]
        screen[98:98 + g.shape[0], x:x + g.shape[1]] = g[..., None]
        x += g.shape[1]
    return N.points(reader, screen)


def test_reads_the_score():
    assert [digits(t) for t in ("38", "204", "366", "602")] == [38, 204, 366, 602]
    assert N.points(N.Reader(), SCREEN) is None


def real(name):
    return read_image(Path(__file__).parent / "ngay_tu_do" / f"{name}.png")


class Eyes:
    tpl = Templates()
    see = B.Bot.see


@pytest.mark.parametrize("name,place,score,enemy", [
    ("co_50", "cờ", 50, True), ("co_134", "cờ", 134, None), ("duong_0", "đường", None, None),
    ("bang", "bảng", None, None), ("ban_do", "bản đồ", None, None), ("bi_che", "cờ", None, None)])
def test_real_screens(name, place, score, enemy):
    screen = real(name)
    assert N.where(Eyes(), screen) == place
    assert N.points(N.Reader(), screen) == score
    if place == "cờ" and enemy:
        assert 370 < N.weakest(Eyes(), screen)[1] < 410  # người cuối danh sách 3 địch


def test_reads_366():
    assert N.points(N.Reader(), real("x_366")) == 366


RALLY_AT = (1132, 669)


def rally_game(monkeypatch, script):
    game = Game(monkeypatch, script)
    game.flag = True
    return game


def test_follows_the_rally_instead_of_the_chosen_plaza(monkeypatch):
    game = rally_game(monkeypatch, ["bản đồ", None, "đường", "đường"] + ["cờ"] * 30)
    assert play(game, rally=1) == [RALLY_AT]  # tới nơi rồi thì không bấm nữa


def test_never_taps_rally_when_switched_off(monkeypatch):
    assert RALLY_AT not in play(rally_game(monkeypatch, ["bản đồ", "đường", "cờ"] * 20), rally=0)


def test_uses_the_chosen_plaza_until_the_guild_sets_a_rally(monkeypatch):
    assert play(Game(monkeypatch, ["bản đồ", "bản đồ"]), rally=1) == [N.PLACES["Bắc"]]


def test_gives_up_on_an_unreachable_rally_for_a_while(monkeypatch):
    taps = play(rally_game(monkeypatch, ["bản đồ"] * 45), rally=1)
    assert taps[:4] == [RALLY_AT] * 3 + [N.PLACES["Bắc"]]


def test_goes_back_to_the_rally_after_recovering(monkeypatch):
    game = rally_game(monkeypatch, ["đường"] + ["cờ"] * 15 + ["hồi phục"] * 10 + ["đường", "cờ"])
    assert play(game, rally=1) == [RALLY_AT] * 2


def test_follows_when_the_guild_moves_the_rally(monkeypatch):
    game = rally_game(monkeypatch, ["đường"] + ["cờ"] * 30)
    moved = SCREEN.copy()
    moved[600:646, 1045:1145] = 255
    shot = game.shot
    game.shot = lambda: shot() if game.i < 19 else (shot(), moved)[1]
    assert play(game, rally=1) == [RALLY_AT] * 2


def test_leaves_the_outer_plaza_when_not_following(monkeypatch):
    game = Game(monkeypatch, ["đường"])
    game.outer = True
    assert play(game) == [(32, 33)]


def test_taps_nothing_while_recovering(monkeypatch):
    assert play(rally_game(monkeypatch, ["hồi phục"] * 10), rally=1, fight=1) == []


def test_real_rally_and_recovery_screens():
    assert N.where(Eyes(), real("hoi_phuc")) == "hồi phục" and N.where(Eyes(), real("ngoai_vi")) == "đường"
    title = {"region": [60, 6, 190, 48]}
    assert Eyes().see(real("ngoai_vi"), "td_outer", title) and not Eyes().see(real("duong_0"), "td_outer", title)
    game = Eyes()
    game.log = lambda text: None
    x, y = N.Rally().look(game, real("ngoai_vi"), "đường", 0)
    assert 992 < x < 1272 and 650 < y < 692


def cross():
    return next(f for f in B.load_flows() if f["id"] == "ngay_tu_do_ls")


@pytest.mark.parametrize("day,clock,live", [
    (27, "20:44", False), (27, "20:45", True), (27, "21:09", True), (27, "21:10", False), (26, "20:50", False)])
def test_cross_server_round_is_its_own_entry(day, clock, live):
    assert B.is_live(cross(), datetime.fromisoformat(f"2026-12-{day} {clock}").replace(tzinfo=B.VN)) == live
    step = B.resolve(cross())["steps"][0]
    assert step["close"] == cross()["closes"] and "start" in step and "start" not in B.resolve(flow())["steps"][0]
    assert not cross()["default"] and cross()["options"] == flow()["options"]


@pytest.mark.parametrize("scores,left", [
    ([1201, 1201, 1201], False),               # điểm còn lại của vòng 19:55
    ([1201, 10, 20, 590, 598, 602], True)])
def test_cross_server_ignores_the_score_of_the_first_round(monkeypatch, scores, left):
    game = Game(monkeypatch, ["cờ"] * len(scores))
    feed = iter(scores)
    monkeypatch.setattr(N, "points", lambda reader, screen: next(feed))
    play(game, goal=600, start="20:51")
    assert game.left is left


@pytest.mark.parametrize("titles,over,opened", [([True], False, True), ([False, False, True], False, True), ([False], True, False)])
def test_waits_for_the_cross_server_map(monkeypatch, titles, over, opened):
    game = Game(monkeypatch, [None] * 5)
    game.see = lambda screen, name, step=None: titles[game.i]
    monkeypatch.setattr(N, "closed_for_today", lambda closes, now: over)
    assert N.cross_open(game, {"start": "20:51"}) is opened


def test_real_cross_server_screens():
    eyes = Eyes()
    title = {"region": N.TITLE}
    assert all(eyes.see(real(n), "td_ls_title", title) for n in ("ls_chua_dat", "ls_ban_do"))
    assert not eyes.see(real("ban_do"), "td_ls_title", title)
    assert [N.where(eyes, real(n)) for n in ("ls_ban_do", "ls_chuan_bi", "ls_doi_diem")] == ["bản đồ", "cờ", "cờ"]
    assert [N.points(N.Reader(), real(n)) for n in ("ls_chuan_bi", "ls_doi_diem")] == [1201, 223]  # số đầu là 2 sát mép trái


def test_follows_the_rally_on_the_yellow_cross_server_label():
    logs, bot = [], Eyes()
    bot.log = logs.append
    rally = N.Rally()
    assert rally.look(bot, real("ls_chua_dat"), "bản đồ", 0) is None
    assert rally.look(bot, real("ls_ban_do"), "bản đồ", 0) == (1133, 668)
    assert rally.look(bot, real("ls_chuan_bi"), "cờ", 5) is True and rally.arrived
    assert rally.look(bot, real("ls_doi_diem"), "cờ", 9) == (1133, 668)  # Hội dời từ Ngoại Vi sang Tây
    assert len(logs) == 2


def test_stays_when_a_player_title_covers_the_map_label(monkeypatch):
    game = Game(monkeypatch, [None] * 100)
    monkeypatch.setattr(N, "points", lambda reader, screen: 343)
    assert play(game) == [] and game.left is False


def test_map_label_on_a_bright_background_still_means_the_flag():
    assert N.where(Eyes(), real("ls_nen_sang")) == "cờ"
    assert N.where(Eyes(), (real("ls_nen_sang") * 0.3).astype(np.uint8)) is None  # bị phủ mờ
