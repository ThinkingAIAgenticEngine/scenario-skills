# Category Signal Library

Evidence base: full statistics over 93 customer tracking plans (`library-stats.md`). Judgment rule: propose a category when **≥1 strong signal** or **≥2 weak signals** hit — **user confirmation is mandatory**; when nothing fits, enter the undetermined state instead of forcing a guess.

## Generic game signals (first decide "is it a game")

Strong-signal events: `level_up`, `guide_completed`/`guide_complete`, `power` (user prop), `server_id` (user prop, game server), `role_id`/`role_name`, `vip_level`.
Note: `server_id` + `role_name` + `power` together almost certainly means a game; internet products rarely have these three.

## Game subcategories

| Category | Strong-signal events | Weak signals | Framework |
|---|---|---|---|
| Card/idle | `draw_card`, `lottery`, `recruit`, `wish`, `hero_*` (upgrade/star-up) | team formation, gallery unlock | card-game |
| SLG | `join_guild`/`add_guild`, `expedition`, `troops_training`, `resource_exploitation` | hospital, research, bank | slg-game |
| Simulation/management | shop/guest/building events (`shop_manage`, `guest_*`, `building_*`, `house_extend`), trade-war | confidant, pet, fish pond | sim-management |
| Casual/hyper-casual | level-based (`level_start`/`level_end`/`combat_start`), ad series (`ad_request`/`ad_show`), cash-out (rewarded earning) | daily sign-in, revive, energy | casual-game |
| MMO | guild (`guild_*`), dungeon (`pve_*`), arena (`arena_*`), idle (`hang`) | costumes, titles, seasons | mmo-game |
| Fishing | `catch_fish`, `fishing`/`fish` events | turret, multiplier, boss fish | fishing-game |

## Internet-product signals

| Type | Strong signals | Framework |
|---|---|---|
| Music/audio | `play_music`, `search` + `song`/score | internet-app |
| Live streaming / voice chat | room, gift, mic-link | internet-app |
| E-commerce | `order` + `cart` + `pay`, item spu/sku | (to be built) |
| Tools | treat as tool when no strong signal | internet-app |

## Undetermined-state rules

- No strong signal or conflicting signals → undetermined; **tell the user honestly that identification failed** and ask them to specify; when the user is also unsure, proceed in the undetermined state.
- In the undetermined state, use only the generic skeleton (base-game or internet-app, decided by the is-game signal check); restrict suggestions to base-metric events + base user properties, and **never emit gameplay/progression suggestions**.
- The identification evidence (which signals hit) must be recorded in the report appendix.
