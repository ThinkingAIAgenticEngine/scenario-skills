# Plan-library Statistics (Evidence Base)

2026-11-30 full extraction over the customer tracking-plan library: 126 xlsx files, 93 clean plans entered the statistics (mis-extracted property documents and data-generation config sheets excluded).

## Cross-plan event frequency (Top)

| Count | Events |
|---|---|
| 69 | ta_app_install / ta_app_start / ta_app_end |
| 64 | login / logout / ta_app_crash |
| 53 | resource_change |
| 52 | current_online |
| 51 | item_change |
| 46-48 | open_system / add_friend / level_up / repetition_work / main_work / store_buy |
| 41-43 | register / openid_register / chat / apply_friend / delete_friend |
| 31-40 | order_init / payment / payment_fail / guide_completed(30) / guide_complete(29) / achievement_unlock / send_gift / receive_gift / store_refresh |

## Naming-variant evidence (basis for the alias tables)

| Semantic | Variants and plan counts |
|---|---|
| register | register 41 / openid_register 41 / role_register 22 / AccountRegister 3 |
| login | login 64 / role_login 12 / Login 12 |
| payment success | payment 31 / recharge_success 22 / order_finish 7 |
| payment initiation | order_init 32 / recharge 23 / init_order 6 |
| tutorial completion | guide_completed 30 / guide_complete 29 / guide 3 |
| card draw | draw_card 22 / lottery 20 / recruit 8 / wish 3 |
| battle | combat 24 / battle_start 4 / battle 3 |
| VIP level-up | vip_levelup 24 / vip_level_up 20 |

## User-property frequency

See the count columns in `user-properties.md`.

## Extraction-quality notes

- Plan file formats vary: the standard event data sheet dominates, with three variants — blank event-name column (content in the display-name column), custom `Events_name` column, and process-style requirement documents.
- A few official documents and backend property documents are property-level lists (over a thousand rows per file); they are not event plans and were excluded.
- Template instruction rows (upload notes etc.) pollute the event-name column and were ignored during counting.
