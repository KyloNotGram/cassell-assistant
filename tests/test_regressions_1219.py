"""Các lỗi ngày 2026-12-19: mẫu ảnh phải nhận ra đúng chỗ game thật hiện ra."""
import numpy as np

from drdaily import bot as B
from drdaily import odin
from drdaily.vision import Templates


def canvas(name, at, fill=0):
    """Màn hình trống, dán mẫu 'name' vào đúng toạ độ góc trên trái 'at'."""
    t = Templates()
    screen = np.full((720, 1280, 3), fill, np.uint8)
    tpl = t.get(name)
    h, w = tpl.shape[:2]
    screen[at[1]:at[1] + h, at[0]:at[0] + w] = tpl
    return t, screen


def test_odin_retry_button_counts_as_ready():
    t, screen = canvas("odin_retry", (1033, 644))
    assert t.find(screen, "odin_retry", 0.8, odin.READY_AT)


def test_rank_up_screen_is_a_popup():
    t, screen = canvas("popup_blank_rank_up", (208, 210))
    assert t.find(screen, "popup_blank_rank_up")


def test_round_table_summary_is_a_popup():
    t, screen = canvas("popup_blank_rt_summary", (115, 112))
    assert t.find(screen, "popup_blank_rt_summary")


def test_free_recruit_text_ignores_glowing_background():
    t, screen = canvas("free_recruit_text", (703, 672))
    screen[660:700, 690:790][screen[660:700, 690:790].sum(axis=2) == 0] = (40, 120, 220)  # nền cam khác mẫu
    assert t.find(screen, "free_recruit_text", 0.8, any_color=True)
