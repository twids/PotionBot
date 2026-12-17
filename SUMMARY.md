# PotionBot

Two automatically maintained macros for WoW Forever beta:

| Macro | Out of combat | In combat |
| --- | --- | --- |
| HealthPotionBot | Food | Healthstone or healing potion |
| ManaPotionBot | Water | Mana gem or mana potion |

Secure combat/nocombat conditions choose the action. Bag selections and macro
writes happen outside combat. Healthstones and mana gems have priority by default.

Open /pb to set combat priorities, turn food or water on or off and choose
whether to favor conjured meals and smaller food stacks. The Food buffs tab
lets you rank food stats and save buff meals while Well Fed is active or
unknown. Settings and stat order are saved.

Install under Interface/AddOns/PotionBot, /reload, and put the macros on your
action bars. Use /pb status or /pb diagnose for selection details.

Targets Forever Interface 16001 with English tooltip parsing. Local Lua 5.1
tests pass; live compatibility still requires in-game checks. See README.md
for validation, fallback behavior, supported stats and limitations.
