"""Stage 6 — Candidate Event Detection.

Scans Stage-5 per-second HUD timelines to emit auditable candidate events:
  - AMMO_DROP (potential shooting window)
  - DAMAGE_GAIN (potential effective damage event)
  - TARGET_HP_DROP / TARGET_KNOCKED (engagement survival event)
  - TEAMMATE_COMBAT_TRIGGER (B4: teammate HP drop or knock while target is in POV)

All candidates are stored separately from validated ground-truth events so
precision/false-positive rates can be audited in Stage 7.
"""

from __future__ import annotations

from typing import Any


def detect_candidates(
    timeline: list[dict[str, Any]],
    target_slot: int,
    team: str,
    player: str,
    round_id: str,
    video_key: str,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    cid_counter = 0

    def add_cand(
        event_type: str,
        t_sec: float,
        clock: str,
        before_val: Any,
        after_val: Any,
        note: str,
    ) -> None:
        nonlocal cid_counter
        cid_counter += 1
        candidates.append(
            {
                "candidate_id": f"{round_id}_{team}_{cid_counter:03d}",
                "round_id": round_id,
                "team": team,
                "player": player,
                "video_key": video_key,
                "event_type": event_type,
                "video_sec": round(t_sec, 2),
                "game_clock": clock,
                "before": before_val,
                "after": after_val,
                "note": note,
                "validation_status": "PENDING",
            }
        )

    last_ammo: int | None = None
    last_ammo_t: float = -999.0
    last_dmg: int | None = None
    last_dmg_t: float = -999.0
    last_hp: dict[int, float] = {}
    last_status: dict[int, str] = {}

    # Cooldowns to merge rapid consecutive frames into single candidate windows
    last_emit: dict[str, float] = {}

    for row in timeline:
        t = float(row["video_sec"])
        clock = row.get("game_clock") or ""
        in_pov = bool(row.get("is_target_pov"))

        # 1. Ammo drop & damage gain (only when target is in POV)
        if in_pov:
            ammo = row.get("ammo")
            if ammo is not None:
                if (
                    last_ammo is not None
                    and (t - last_ammo_t) <= 3.0
                    and 1 <= (last_ammo - ammo) <= 45
                    and (t - last_emit.get("AMMO_DROP", -999.0)) >= 4.0
                ):
                    add_cand(
                        "AMMO_DROP",
                        t,
                        clock,
                        last_ammo,
                        ammo,
                        f"Ammo dropped {last_ammo}->{ammo} over {t - last_ammo_t:.1f}s",
                    )
                    last_emit["AMMO_DROP"] = t
                last_ammo = ammo
                last_ammo_t = t

            dmg = row.get("damage")
            if dmg is not None:
                if (
                    last_dmg is not None
                    and (t - last_dmg_t) <= 5.0
                    and 5 <= (dmg - last_dmg) <= 500
                    and (t - last_emit.get("DAMAGE_GAIN", -999.0)) >= 4.0
                ):
                    add_cand(
                        "DAMAGE_GAIN",
                        t,
                        clock,
                        last_dmg,
                        dmg,
                        f"Damage increased {last_dmg}->{dmg} (+{dmg - last_dmg})",
                    )
                    last_emit["DAMAGE_GAIN"] = t
                last_dmg = dmg
                last_dmg_t = t
        else:
            last_ammo = None

        # 2. Target & teammate HP drops / knocks (always visible on top-left team panel)
        for slot_info in row.get("team_hp", []):
            s = int(slot_info["slot"])
            hp = float(slot_info["hp_pct"])
            st = str(slot_info["status"])
            prev_hp = last_hp.get(s)
            prev_st = last_status.get(s)

            if s == target_slot:
                if prev_st == "alive" and st == "knocked" and (t - last_emit.get("TARGET_KNOCKED", -999.0)) >= 10.0:
                    add_cand("TARGET_KNOCKED", t, clock, prev_hp, hp, "Target player transitioned alive->knocked")
                    last_emit["TARGET_KNOCKED"] = t
                elif (
                    prev_hp is not None
                    and prev_st == "alive"
                    and st == "alive"
                    and (prev_hp - hp) >= 15.0
                    and (t - last_emit.get("TARGET_HP_DROP", -999.0)) >= 6.0
                ):
                    add_cand("TARGET_HP_DROP", t, clock, prev_hp, hp, f"Target HP dropped {prev_hp:.0f}%->{hp:.0f}%")
                    last_emit["TARGET_HP_DROP"] = t
            else:
                # B4 Teammate Combat Trigger: only trigger when target player IS in POV
                if in_pov:
                    if prev_st == "alive" and st == "knocked" and (t - last_emit.get(f"TM_KNOCK_{s}", -999.0)) >= 10.0:
                        add_cand(
                            "TEAMMATE_COMBAT_TRIGGER",
                            t,
                            clock,
                            f"slot{s}:alive({prev_hp:.0f}%)",
                            f"slot{s}:knocked",
                            f"Teammate slot {s} knocked while target in POV",
                        )
                        last_emit[f"TM_KNOCK_{s}"] = t
                    elif (
                        prev_hp is not None
                        and prev_st == "alive"
                        and st == "alive"
                        and (prev_hp - hp) >= 20.0
                        and (t - last_emit.get(f"TM_HP_{s}", -999.0)) >= 8.0
                    ):
                        add_cand(
                            "TEAMMATE_COMBAT_TRIGGER",
                            t,
                            clock,
                            f"slot{s}:{prev_hp:.0f}%",
                            f"slot{s}:{hp:.0f}%",
                            f"Teammate slot {s} HP dropped {prev_hp:.0f}%->{hp:.0f}% while target in POV",
                        )
                        last_emit[f"TM_HP_{s}"] = t

            last_hp[s] = hp
            last_status[s] = st

    return candidates
