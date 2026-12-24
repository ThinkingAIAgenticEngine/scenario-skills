# User-property Recommendation Library

Evidence: full statistics over the user-property sheets of 84 plans (parentheses carry the covering-plan count). User properties are inventoried and recommended on equal footing with events. The display names are localized in the final report. Keep the property identifiers unchanged.

## Generic base (recommended for games and internet products)

| Property | Display name | Count | Purpose |
|---|---|---|---|
| first_login_time | First login time | 66 | new-vs-existing split |
| last_login_time | Last login time | 70 | churn/activity classification |
| register_time | Registration time | 44 | registration channel analysis |
| channel | Registration channel | 42 | channel quality analysis |
| platform | Platform | 62 | platform distribution |
| client_version | Client version | 61 | version penetration |
| device_id | Device ID | 67 | device-dimension analysis |
| network_type | Network type | 55 | network-environment analysis |

## Generic game properties

| Property | Display name | Count | Purpose |
|---|---|---|---|
| role_id / role_name | Player ID/Character name | 61/62 | role-dimension analysis |
| server_id / server_time | Server ID/Server launch time | 59/54 | server-ecosystem analysis |
| vip_level / vip_exp | VIP level/Experience | 47/42 | payment tiering |
| current_level | Current level | 38 | growth distribution |
| power | Combat power | 43 | strength tiering |
| total_login_day / continuous_login_day | Total login days/Login streak | 61/58 | stickiness analysis |
| total_pay_amount / total_pay_num | Total spend/Total purchases | 41/37 | payment tiering |
| first_pay_time / last_pay_time | First payment time/Last payment time | 66/64 | first-pay conversion, payment recall |
| main_task | Current quest ID | 44 | main-quest stuck-point analysis |
| gold / diamond | Gold balance/Diamonds | 36/35 | economy stock analysis |

## Category / business-model additions

- **Monthly-pass / battle-pass model**: `current_monthpass` (36), `current_pass` (31)
- **Ad monetization**: `total_ad_num` (35, cumulative rewarded-ad views)
- **Wheel/lottery gameplay**: `total_spin_times` (28)

## Recommendation output rules

- Never re-suggest user properties that already exist; list only the missing ones.
- In the undetermined state, suggest only the generic-base table; with a confirmed category, add the generic-game and business-model additions.
- Every suggestion carries its purpose so the user can judge business relevance.
