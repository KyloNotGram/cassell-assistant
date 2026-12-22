"""Lỗi ngày 2026-12-21: popup Thưởng Xếp Hạng che lobby làm hỏng mọi mục sau đó.

Popup này chỉ đóng bằng nút Nhận, chạm vùng trống không đóng, nên mẫu là chính nút Nhận.
"""
import numpy as np

from drdaily.vision import Templates


def test_rank_reward_button_is_recognised_where_the_game_draws_it():
    t = Templates()
    tpl = t.get("popup_tap_rank_reward")
    screen = np.full((720, 1280, 3), 0, np.uint8)
    h, w = tpl.shape[:2]
    screen[516:516 + h, 545:545 + w] = tpl  # đúng chỗ nút Nhận trong ảnh lỗi thật
    m = t.find(screen, "popup_tap_rank_reward")
    assert m and m.center == (625, 538)


def test_rank_reward_button_not_matched_on_empty_screen():
    t = Templates()
    screen = np.full((720, 1280, 3), 0, np.uint8)
    assert not t.find(screen, "popup_tap_rank_reward")
