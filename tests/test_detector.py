"""Unit tests for Stage 6 candidate detector (ammo, damage, HP, B4 triggers)."""

from src.detection.candidate_detector import detect_candidates


def _mk_row(t: float, in_pov: bool, ammo=None, dmg=None, hps=None):
    hps = hps or [("alive", 100.0)] * 4
    return {
        "video_sec": t,
        "game_clock": f"05:{int(t) % 60:02d}",
        "is_target_pov": in_pov,
        "ammo": ammo,
        "damage": dmg,
        "team_hp": [{"slot": i, "status": st, "hp_pct": hp} for i, (st, hp) in enumerate(hps)],
    }


def test_detects_ammo_damage_and_teammate_trigger() -> None:
    tl = [
        _mk_row(10.0, True, ammo=40, dmg=100, hps=[("alive", 100), ("alive", 100), ("alive", 100), ("alive", 100)]),
        _mk_row(11.0, True, ammo=28, dmg=175, hps=[("alive", 100), ("alive", 100), ("alive", 60), ("alive", 100)]),
        _mk_row(12.0, True, ammo=28, dmg=175, hps=[("alive", 100), ("knocked", 90), ("alive", 60), ("alive", 100)]),
    ]
    cands = detect_candidates(tl, target_slot=1, team="TEC", player="33Svan", round_id="R04", video_key="vk")
    types = {c["event_type"] for c in cands}
    assert "AMMO_DROP" in types
    assert "DAMAGE_GAIN" in types
    assert "TEAMMATE_COMBAT_TRIGGER" in types
    assert "TARGET_KNOCKED" in types
