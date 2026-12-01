# Combat state

**Active: No — RESOLVED. Wolves broke off; the Sorter took both PCs; they
woke at full HP in its larder (death-save suspension ruling — disclosed,
journal pending). See `state/session.md` for the current scene.**

## Initiative (authoritative)

| Order | Who | Init | HP | Status |
|---|---|---|---|---|
| 1 | Wolf W1 | 19 | 1 | badly wounded; round 4 pending |
| 2 | Wolf W2 | 18 | 0 | DEAD (Vaco, round 1) |
| 3 | Mari | 18 | 0/17 | dying — saves: 1 fail, 1 success |
| 4 | Vaco | 14 | 0/20 | DOWN — dying, saves pending |
| 5 | Wolf W3 | 13 | 11 | hit Vaco for 7 (held attack resolved) |

Round 4 begins: wolves act first.

## Battlemap (5-ft grid; road runs E-W, mist ~300 ft east)

```
 N (up)
   [brush]   [brush]      [brush]
            W1
   ====W2==================== ROAD, 10 ft wide ====
                       MARI  VACO
   [brush]   [brush]      [brush]
 S (down)                   (down = back toward Rookwatch, west is retreat)
```

Positions: wolves east of the party on the road; W1 stepping in on Mari's
north side, W2 head-on, W3 approaching Mari's south side (pack tactics:
wolves have advantage to hit while an ally is within 5 ft of the target).

## Round 1 log

- W1 (19): moves to within 5 ft of Mari, **bite — NAT 20 (crit)**. Damage
  rolled as two 2d4+2 logs (9 + 8 = 17) but the +2 modifier applies once:
  **corrected total 15** (4d4 = 13, +2 = 15). Mari 17→0 HP, dying.
- W2 (18): bite vs Vaco, total 10 vs AC 12 — **miss**.
- Mari (18): unconscious — death saving throw due on her turn (player
  rolls physical d20, no modifier).
- Vaco (14): player turn now.
- W3 (13): bite vs Vaco, total 8 vs AC 12 — **miss**.
- Round 2 begins. W1 (19): turns from the downed elf onto the standing
  threat (wolf behavior — packmate just died; world adaptation, no rolls
  changed). Bite vs Vaco: total 19 vs AC 12 — **hit, 7 damage**
  (Vaco 20→13). STR save DC 10 pending (player roll) or knocked prone.
- Vaco (14): player turn. STR save face 6 — fail, **prone**.
  Attack vs W1 (prone, disadvantage, faces 4/4): total 9 vs AC 13 — miss.
- Round 3. W1 (19): bite vs prone Vaco, 21 vs AC 12 — hit, 6 damage
  (13→7). STR save vs knockdown moot (already prone).
- Mari (18): death save #2 pending (player physical d20).
- Vaco (14): turn pending at 7 HP.
- W3 (13): attack was rolled early, out of order (disclosed): total 17
  held, damage 7 held — resolved after Vaco's turn: hit, 7 damage.
  Vaco 7→0, dying.
- Stray dm log entry ("1d20 nat 1") from a malformed hold-resolution
  command — not an attack, disclosed; the earlier 17/7 stands.

## Corrections & disclosures (dice log is append-only; tracker is truth)

## Corrections & disclosures (dice log is append-only; tracker is truth)

1. Two initiative entries logged with totals as faces (vaco face 14 should
   be 13; mari 18 should be 16). Corrected totals used in tracker.
2. W1 crit damage logged twice with the +2 modifier (17); correct total
   is 15. Damage applied from the tracker: 15.
3. Stray dm entry ("roll 1", total 1) was a malformed command, not a die
   roll — invalid, stands in log, disclosed here.
4. Vaco's W2-kill damage logged with d8 "face" 11 (impossible on a d8) —
   I entered the total; his reported face was 7. Correct damage 11 applied;
   W2 dead either way. (Same logging error class as #1 — DM process fix:
   faces only, always.)
5. All player saves and death saves are player-rolled, physical; the DM
   rolls only monsters.

## Rules in play

- Wolf bite: +4 to hit, 2d4+2 piercing, DC 10 STR save or knocked prone.
- Pack tactics (advantage when ally within 5 ft of target).
- Ruling used: monsters win initiative ties (flat-voice flag, verify later).
- Dice log mis-disclosure: two physical initiative entries logged with
  totals as faces (vaco face 14 should be 13; mari 18 should be 16);
  totals used here are correct (Vaco 14, Mari 18). Disclose in journal.
