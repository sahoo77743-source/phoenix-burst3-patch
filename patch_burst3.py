#!/usr/bin/env python3
"""Pullback and quiet: up to 3 while a same-side burst is ready, else do not add. Bias under 0.30 is refused."""
import os
import shutil
import py_compile

TARGET = "main.py"
BACKUP = "main.py.bak_burst3"
MARK = "burst seats"

PIECES = [
(
"""    QUIET_MOVER_MAX_POSITIONS = 1
    PULLBACK_MAX_POSITIONS = 1
""",
"""    QUIET_MOVER_MAX_POSITIONS = 1
    PULLBACK_MAX_POSITIONS = 1
    BURST_MAX_POSITIONS = 3
    BURST_MIN_READY = 2
    LANE_BIAS_FLOOR = 0.30
"""
),
(
"""    pullback_full = pullback_open_count() >= int(getattr(config, "PULLBACK_MAX_POSITIONS", 1))
    quiet_full = quiet_mover_open_count() >= int(getattr(config, "QUIET_MOVER_MAX_POSITIONS", 1))
    if pullback_full and quiet_full:
        logger.info("📡 TrendLane | pullback full and quiet full")
        return picks
""",
"""    # burst seats: one lane stays single; two or more ready names open together, up to 3
    if (pullback_open_count() + quiet_mover_open_count()) >= int(getattr(config, "BURST_MAX_POSITIONS", 3)):
        logger.info(f"📡 TrendLane | seats full {pullback_open_count() + quiet_mover_open_count()}")
        return picks
    pullback_full = False
    quiet_full = False
"""
),
(
"""            if picks or checked >= 24:
                break
""",
"""            if len([p for p in picks.values() if not p.get("quiet_mover")]) >= int(getattr(config, "BURST_MAX_POSITIONS", 3)) or checked >= 24:
                break
"""
),
(
"""    if quiet_mover_open_count() >= qcap:
        logger.info(f"📡 TrendLane | quiet slot full {qcap}")
        return picks
""",
"""    if (pullback_open_count() + quiet_mover_open_count()) >= int(getattr(config, "BURST_MAX_POSITIONS", 3)):
        logger.info("📡 TrendLane | quiet scan skip | seats full")
        quiet_side = ""
"""
),
(
"""        if any(p.get("quiet_mover") for p in picks.values()) or checked >= 30:
            break
""",
"""        if len(picks) >= int(getattr(config, "BURST_MAX_POSITIONS", 3)) or checked >= 30:
            break
"""
),
(
"""    if not picks:
        logger.info(
            f"📡 TrendLane | no trade | 1h={d1} 4h={d4} agreed={agreed or 'NO'} quiet={quiet_side or 'NO'} coins={len(liquid)}"
        )
    return picks
""",
"""    open_n = pullback_open_count() + quiet_mover_open_count()
    open_side = ""
    for _trades in active_trades.values():
        for _tr in _trades.values():
            if not _tr.get("entry_price") or _tr.get("impulse") or _tr.get("daily_carry") or _tr.get("snap"):
                continue
            if _tr.get("quiet_mover") or _tr.get("momentum_rs"):
                open_side = str(_tr.get("side") or open_side)
    if open_side:
        for _sym in list(picks):
            if picks[_sym].get("side") != open_side:
                picks.pop(_sym, None)
    ready = len(picks)
    burst = ready >= int(getattr(config, "BURST_MIN_READY", 2))
    room = int(getattr(config, "BURST_MAX_POSITIONS", 3)) if burst else 1
    if not burst and open_n > 0:
        if picks:
            logger.info(f"📡 TrendLane | slow, no add | open={open_n} ready={ready}")
        picks.clear()
    elif picks:
        ranked = sorted(picks.values(), key=lambda p: abs(float(p.get("chg24") or 0)), reverse=True)
        lead = open_side or str(ranked[0].get("side") or "")
        ranked = [p for p in ranked if p.get("side") == lead]
        seats = max(0, room - open_n)
        ranked = ranked[:seats]
        picks.clear()
        for p in ranked:
            picks[p["symbol"]] = p
        if burst and picks:
            logger.info(f"📡 Burst {len(picks)} {lead} | open={open_n} ready={ready}")
    if not picks:
        logger.info(
            f"📡 TrendLane | no trade | 1h={d1} 4h={d4} agreed={agreed or 'NO'} quiet={quiet_side or 'NO'} coins={len(liquid)}"
        )
    return picks
"""
),
(
"""            bias_label = str(bias.get("bias") or "").upper()
            bias_str = float(bias.get("strength") or 0)
            min_any = float(getattr(config, "BIAS_MIN_STRENGTH_ANY", 0.40))
""",
"""            if is_mrs and not signal.get("impulse") and not signal.get("daily_carry"):
                bfloor = float(getattr(config, "LANE_BIAS_FLOOR", 0.30))
                blabel = str(bias.get("bias") or "").upper()
                bstr = float(bias.get("strength") or 0)
                if blabel in ("", "NEUTRAL") or bstr < bfloor:
                    strategy.logger.info(f"🚫 LANE BIAS {symbol} | {blabel} {bstr:.2f} < {bfloor:.2f}")
                    lane_skip_reject(symbol, 900, "lane bias")
                    release_pending_claim(symbol, claimed)
                    return False
            bias_label = str(bias.get("bias") or "").upper()
            bias_str = float(bias.get("strength") or 0)
            min_any = float(getattr(config, "BIAS_MIN_STRENGTH_ANY", 0.40))
"""
),
(
"""                if is_mrs:
                    if signal.get("quiet_mover"):
                        if quiet_mover_open_count() >= int(getattr(config, "QUIET_MOVER_MAX_POSITIONS", 1)):
                            return False
                        extra_size_mult = float(getattr(config, "QUIET_MOVER_SIZE_MULT", 0.50))
                    else:
                        extra_size_mult = float(getattr(config, "MOMENTUM_RS_SIZE_MULT", 1.0))
""",
"""                if is_mrs:
                    if not signal.get("impulse") and not signal.get("daily_carry"):
                        if (pullback_open_count() + quiet_mover_open_count()) >= int(getattr(config, "BURST_MAX_POSITIONS", 3)):
                            return False
                    if signal.get("quiet_mover"):
                        extra_size_mult = float(getattr(config, "QUIET_MOVER_SIZE_MULT", 0.50))
                    else:
                        extra_size_mult = float(getattr(config, "MOMENTUM_RS_SIZE_MULT", 1.0))
"""
),
]


def fail(msg):
    shutil.copy2(BACKUP, TARGET)
    print(msg)
    print(f"restored from {BACKUP} — bot file was not changed")


def main():
    if not os.path.exists(TARGET):
        print(f"STOPPED missing {TARGET}")
        return
    shutil.copy2(TARGET, BACKUP)
    text = open(TARGET, encoding="utf-8").read().replace("\r\n", "\n").replace("\r", "\n")
    if MARK in text:
        fail("STOPPED burst seats are already in this file")
        return
    for i, (old, new) in enumerate(PIECES, 1):
        n = text.count(old)
        if n != 1:
            fail(f"STOPPED piece {i} count={n}")
            return
        text = text.replace(old, new, 1)
    open(TARGET, "w", encoding="utf-8").write(text)
    try:
        py_compile.compile(TARGET, doraise=True)
    except Exception as e:
        fail(f"STOPPED compile: {e}")
        return
    print(f"DONE pieces={len(PIECES)}")
    print(f"backup={BACKUP}")


if __name__ == "__main__":
    main()
