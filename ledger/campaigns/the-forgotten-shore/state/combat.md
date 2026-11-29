---
campaign: the-forgotten-shore
active: false        # true only while a combat is running
last_combat: { session: 2, location: "the beach", result: victory }
---

# Combat Tracker

*(Inert when `active: false`. The DM rewrites this file wholesale when combat
starts: initiative table, battlemap, conditions, concentrations. Resume-after-
interrupt works because everything needed is here.)*

## Example — as it looked in session 2 (beach ambush)

### Initiative

| # | Name                  | Init | AC | HP (cur/max) | Conditions      | Concentration |
|---|-----------------------|------|----|--------------|-----------------|---------------|
| 1 | Sahuagin raider A     | 16   | 12 | 0/22  ☠      | dead            | —             |
| 2 | Thorn Ironheart       | 12   | 18 | 14/20        | —               | —             |
| 3 | Sahuagin raider B     | 9    | 12 | 8/22         | —               | —             |
| 4 | Mirael Dawnwhisper    | 4    | 16 | 16/16        | —               | bless         |

### Battlemap (5 ft squares)

```
        1 2 3 4 5 6 7 8 9 10
   A    . . . ~ ~ ~ ~ ~ ~ ~
   B    . . T . ~ ~ ~ ~ . .      T = Thorn      M = Mirael
   C    . . . a . . . . . .      a = sahuagin A (dead)
   D    . . M . . b . . . .      b = sahuagin B
   E    . . . . . . . . . .      ~ = deep water (difficult terrain, swim DC 10)
```

### Pending effects

- **Bless** (Mirael, concentration): Thorn and Mirael add d4 to attacks/saves.
- Sahuagin B is 15 ft from Mirael — opportunity attack if she disengages poorly.
