# PotionBot

<div align="center">
  <img src="logo.png" alt="PotionBot Logo" width="200" height="200">
</div>

PotionBot is a World of Warcraft addon that maintains two macros for health and mana. It scans your bags and selects combat items, food and water using your saved preferences.

## Features

- **Automatic bag scans** find food, water, health and mana potions, Healthstones and Mana Gems.
- **Combat priorities** can be set independently for health and mana. Healthstones and Mana Gems come first by default.
- **Food and water** are ranked by restoration per second, including percentage meals such as Candy Corn and Bobbing Apple. Conjured items break ties by default.
- **Well Fed** preferences let you save buff food and prioritize Stamina, Strength, Agility, Intellect, Spirit, Spell power, Attack power and Healing.
- **WoW Forever beta** is the target client. The addon reads English tooltips. Older client targets remain unverified in-game.

## Settings

Open `/pb`. Changes apply immediately outside combat. During combat, updates wait until combat ends. Your settings and food stat order survive `/reload`.

### Macros

Use the arrows on each **In combat** row to choose a rule.

| Choice | How it selects an item |
| --- | --- |
| Healthstones first / Mana Gems first | Prefer the special item, then fall back to potions. |
| Potions first | Prefer a potion, then fall back to a Healthstone or Mana Gem. |
| Most health / mana restored | Compare instant restoration across both types. |
| Healthstones only / Mana Gems only | Leave the combat action empty when no special item is available. |
| Potions only | Leave the combat action empty when no potion is available. |
| Off | Remove the combat action and keep the out-of-combat setting. |

Under **Out of combat**, turn food and water on or off separately. For example, switch off **Food for health** to make HealthPotionBot a combat-only button. Unchecking **HealthPotionBot** under **Update macros** stops all updates to that macro and leaves its existing contents intact.

You can prefer conjured food and water even when they restore less per second. Food buff preferences and stat order still come first. By default, ties between different foods favor the smaller stack. Turn this off to break remaining ties by item ID. WoW chooses which stack to consume when several stacks share one item ID.

### Food buffs

By default, the health macro prefers buff food when Well Fed is missing and plain food otherwise. Use **Up** and **Down** to rank food stats. Turn off the preference to ignore buff stats and use the recovery, conjured and stack rules instead.

Enable **Save buff food** to exclude buff meals from both macros while Well Fed is active or its status is unknown. This also protects meals that restore mana, even when no other drink is available.

## Slash Commands

- `/pb`, `/pp`, or `/potionbot` - Opens the configuration panel
- `/pb status` - Shows selected items, active settings and food stat priorities
- `/pb scan` - Rescans your bags
- `/pb enable` - Enables both macros
- `/pb diagnose` - Shows why consumables were selected or skipped

## How It Works

1. The addon scans your bags for consumable items
2. Identifies food, water, potions, Healthstones, and Mana Gems through tooltip analysis
3. Applies your combat rules, meal preferences and food stat priorities
4. Creates/updates macros with the best available items outside combat
5. Updates when your bag contents or Well Fed buff change; changes during combat wait until combat ends

## Macro Usage

- **HealthPotionBot**: Food outside combat; Healthstone or health potion in combat
- **ManaPotionBot**: Water outside combat; Mana Gem or mana potion in combat
- Use either macro by clicking its action-bar button or pressing its keybind
- The macro tooltip shows the item for your current combat state

## Installation

After a release is published, select your WoW Forever installation in WowUp,
choose **Get Addons → Install from URL**, and enter
`https://github.com/twids/PotionBot`. Beta releases may require the Beta channel.
See [releases](https://github.com/twids/PotionBot/releases) for available versions.

Alternatively, download the Forever ZIP from a published release and extract its
`PotionBot` folder into `Interface/AddOns/`. Restart WoW or use `/reload`, then
configure the addon with `/pb` and drag "HealthPotionBot" and "ManaPotionBot"
from `/macro` to your action bars.

## Credits

Created and maintained by twids.
