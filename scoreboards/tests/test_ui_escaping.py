"""Player names are user input (free text or imported backups) and are
interpolated into unsafe_allow_html markup — they must never reach the
browser unescaped."""
import ui_common

HOSTILE = '<img src=x onerror=alert(1)>"&'


def test_esc_neutralizes_html():
    out = ui_common.esc(HOSTILE)
    assert "<" not in out and ">" not in out and '"' not in out
    assert "&lt;img" in out


def test_player_card_escapes_name_in_every_template():
    for template in ("parlor", "minimal", "tactical"):
        html = ui_common.player_card(1, HOSTILE, 42, HOSTILE, None, template,
                                     stat_line=HOSTILE)
        assert "<img" not in html
        assert "onerror=alert(1)>" not in html


def test_player_card_escapes_name_when_out():
    html = ui_common.player_card(1, HOSTILE, 42, "Out", None, "parlor", out=True)
    assert "<img" not in html
