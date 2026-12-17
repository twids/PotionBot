from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.tools'))
from lupa.lua51 import LuaRuntime

root = Path(__file__).resolve().parents[1]
lua = LuaRuntime(unpack_returned_tuples=True)
setup = r'''
timers, frames, macros, bags, items = {}, {}, {}, {}, {}
combat = false
auras = {}
C_UnitAuras = {GetAuraDataByIndex=function(_, index) return auras[index] end}
UIParent, SlashCmdList = {}, {}
NUM_BAG_SLOTS = 4
function CreateFrame(kind, name, parent, template)
    assert(legacyTest or kind ~= 'GameTooltip', 'Must use tooltip data API')
    assert(template ~= 'InterfaceOptionsCheckButtonTemplate', 'Removed options template')
    local frame = {kind=kind, parent=parent, enabled=true, shown=true}
    function frame:RegisterEvent(event) end
    function frame:SetScript(event, callback) self[event] = callback end
    function frame:Hide() self.shown = false end
    function frame:Show() self.shown = true; if self.OnShow then self.OnShow(self) end end
    function frame:IsVisible() return self.shown and (not self.parent or self.parent:IsVisible()) end
    function frame:SetOwner() end
    function frame:ClearLines() end
    function frame:SetPoint(...) self.anchor = {...} end
    function frame:SetAllPoints(target) self.anchor = {target} end
    function frame:SetText(text) self.text = text end
    function frame:SetTextColor() end
    function frame:SetSize() end
    function frame:SetEnabled(value) self.enabled = value end
    function frame:SetChecked(value) self.checked = value end
    function frame:GetChecked() return self.checked end
    function frame:HookScript(event, callback) self[event] = callback end
    function frame:CreateFontString(name, layer)
        assert(name == nil and layer == 'ARTWORK', 'FontString must be anonymous with valid layer')
        return CreateFrame('FontString', nil, self)
    end
    function frame:SetHyperlink(link)
        local id = tonumber(link:match('item:(%d+)'))
        for i=1,10 do
            local text = items[id].lines[i]
            _G['TooltipScanTextLeft' .. i] = {GetText=function() return text end}
        end
    end
    frames[#frames+1] = frame
    return frame
end
function control(label, occurrence)
    occurrence = occurrence or 1
    for _, frame in ipairs(frames) do
        if frame.text == label then
            occurrence = occurrence - 1
            if occurrence == 0 then return frame.kind == 'FontString' and frame.parent or frame end
        end
    end
    error('Missing control: ' .. label)
end
function click(label, occurrence)
    local frame = control(label, occurrence)
    assert(frame:IsVisible() and frame.enabled and frame.anchor, 'Inaccessible control: ' .. label)
    if frame.kind == 'CheckButton' then frame:SetChecked(not frame:GetChecked()) end
    frame:OnClick()
end
C_Timer = {After = function(_, callback) timers[#timers+1] = callback end}
function flush()
    local callbacks = timers; timers = {}
    for _, callback in ipairs(callbacks) do callback() end
end
function fire(event, ...) frames[1].OnEvent(frames[1], event, ...) end
function InCombatLockdown() return combat end
function UnitLevel() return 60 end
function UnitRace() return 'Human', 'Human', 1 end
function UnitHealthMax() return 1000 end
function UnitPowerMax() return 800 end
function GetBuildInfo() return '1.60.1', '70374', 'Oct 2026', 16001 end
function GetLocale() return 'enUS' end
function issecretvalue(value) return value == secret end
secret = {}
C_Container = {
    GetContainerNumSlots = function(bag) return bag == 0 and #bags or 0 end,
    GetContainerItemID = function(_, slot) return bags[slot] end,
    GetContainerItemInfo = function(_, slot) return {stackCount=items[bags[slot]].stackCount or 1} end,
    GetContainerItemLink = function(_, slot) return 'item:' .. bags[slot] end,
}
C_Item = {
    GetItemInfo = function(id)
        local item = items[id]
        if not item or item.uncached then return nil end
        return item.name or 'item', 'item:'..id, 1, 1, item.level or 1,
            item.itemType or 'Consumable', item.itemSubType or 'Potion', 20, '', 134830, 0, item.classID or 0, item.subclass or 1
    end,
    RequestLoadItemDataByID = function(id) requested = id end,
    GetItemInfoInstant = function(link) return tonumber(tostring(link):match('item:(%d+)')) or link end,
    GetItemCount = function(id) for _, bagID in ipairs(bags) do if bagID == id then return 1 end end; return 0 end,
}
C_TooltipInfo = {GetBagItem = function(_, slot)
    local lines = {}
    for _, text in ipairs(items[bags[slot]].lines) do lines[#lines+1] = {leftText=text} end
    if items[bags[slot]].noTooltip then return nil end
    return {lines=lines}
end}
function GetMacroIndexByName(name) return macros[name] and name or 0 end
function GetNumMacros() return macroCount or 0, characterMacroCount or 0 end
function GetMacroInfo(name) return name, nil, macros[name] end
function CreateMacro(name, _, body, perCharacter)
    assert(not combat, 'Macro creation in combat')
    if not rejectMacroWrite then macros[name] = body end
    usedCharacterSlot = perCharacter
end
function EditMacro(name, _, _, body)
    assert(not combat, 'Macro update in combat')
    macros[name] = body
end
DEFAULT_CHAT_FRAME = {AddMessage=function(_, message) warned = true; lastMessage = message end}
Constants = {MacroConsts={MAX_ACCOUNT_MACROS=120, MAX_CHARACTER_MACROS=30}}
Settings = {
    RegisterCanvasLayoutCategory=function() return {GetID=function() return 123 end} end,
    RegisterAddOnCategory=function() end,
    OpenToCategory=function(id) opened = id end,
}
'''
lua.execute(setup)
# Reuse the exact same API setup for the new and original addon.
legacy = LuaRuntime(unpack_returned_tuples=True)
legacy.execute(setup)
legacy.execute('legacyTest = true')
# Source from twids/PotionBot commit 54f4f23977a56fb4829621af3593848e370fe4e9; trailing whitespace normalized.
original = root.joinpath('tests/fixtures/PotionBot-5.1.0.lua').read_text(encoding='utf-8')
legacy.execute(original, 'PotionBot')
legacy.execute(r'''
items[118] = {lines={'Minor Healing Potion', 'Use: Restores 70 to 90 health.'}}
items[2455] = {lines={'Minor Mana Potion', 'Use: Restores 140 to 180 mana.'}}
bags = {118,2455}; flush()
assert(select(6, C_Item.GetItemInfo(118)) == 'Consumable')
assert(select(7, C_Item.GetItemInfo(118)) == 'Potion')
assert(macros.HealthPotionBot:find('item:0', 1, true), 'Reproduce original empty health macro')
assert(macros.ManaPotionBot:find('item:0', 1, true), 'Reproduce original empty mana macro')
''')
print('PASS: Original addon reproduces empty health and mana macros with real GetItemInfo field order')
lua.execute(root.joinpath('PotionBot.lua').read_text(encoding='utf-8'), 'PotionBot')
lua.execute(r'''
items[118] = {lines={'Minor Healing Potion', 'Use: Restores 70 to 90 health.'}}
items[858] = {lines={'Lesser Healing Potion', 'Use: Restores 140 to 180 health.'}}
items[2455] = {lines={'Minor Mana Potion', 'Use: Restores 140 to 180 mana.'}}
items[5512] = {subclass=0, lines={'Healthstone', 'Use: Restores 100 health.'}}
items[5514] = {subclass=0, lines={'Mana Agate', 'Conjured Item', 'Use: Restores 100 to 120 mana.'}}
bags = {118,858,2455}
fire('ADDON_LOADED', 'PotionBot'); flush()
assert(macros.HealthPotionBot:find('item:858', 1, true))
assert(macros.ManaPotionBot:find('item:2455', 1, true))
assert(macros.HealthPotionBot:find('/use [combat] item:858', 1, true), 'Combat item restricted to combat, with no mouse-only condition')
bags = {118,5512,5514,2455}
fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:5512', 1, true))
assert(macros.ManaPotionBot:find('item:5514', 1, true), 'Mana Agate priority')
combat = true; bags = {858}
fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:5512', 1, true))
combat = false; fire('PLAYER_REGEN_ENABLED'); flush()
assert(macros.HealthPotionBot:find('item:858', 1, true))
assert(macros.ManaPotionBot == '#showtooltip', 'Clear exhausted items')
fire('BAG_UPDATE_DELAYED'); combat = true; bags = {}; flush()
assert(macros.HealthPotionBot:find('item:858', 1, true), 'Timer must recheck combat')
combat = false; fire('PLAYER_REGEN_ENABLED'); flush()
assert(macros.HealthPotionBot == '#showtooltip')
items[858].uncached = true; bags = {858}
fire('BAG_UPDATE_DELAYED'); flush(); assert(requested == 858)
items[858].uncached = false; fire('GET_ITEM_INFO_RECEIVED',858,true); flush()
assert(macros.HealthPotionBot:find('item:858', 1, true))
items[858].level = 61
fire('PLAYER_LEVEL_UP'); flush(); assert(macros.HealthPotionBot == '#showtooltip')
items[858].level = 1; items[858].lines = {secret}
fire('BAG_UPDATE_DELAYED'); flush(); assert(macros.HealthPotionBot == '#showtooltip')
items[858].lines = {'Use: Restores 1,400 to 1,800 health.'}
items[118].lines = {'Use: Restores 900 health.'}
bags = {858,118}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:858', 1, true), 'Comma-delimited range')
items[858].lines = {'Use: Restores 5000 health over 20 sec.'}
fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:118', 1, true), 'Exclude periodic healing')
SlashCmdList.PotionBot(); assert(opened == 123)
frames[2]:Show() -- Exercise settings construction, not just category registration.
PotionBotVariables.healthPotionChecked = false
bags = {}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:118', 1, true), 'Respect disabled macro')
macros = {}; macroCount = 120; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.ManaPotionBot and usedCharacterSlot, 'Use free character macro slots')
macros = {}; characterMacroCount = 30; fire('BAG_UPDATE_DELAYED'); flush()
assert(warned and macros.ManaPotionBot == nil)
macroCount,characterMacroCount = 0,0
SlashCmdList.PotionBot('enable'); flush()
items[858].lines = {'Use: Restores 150 health and 200 mana.'}
bags = {858}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:858', 1, true) and macros.ManaPotionBot:find('item:858', 1, true))
items[5512].lines = {'Use: Instantly restores 20% of your total health.'}
bags = {5512,118}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot:find('item:5512', 1, true))
items[858].noTooltip = true; bags = {858}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.missingTooltips == 1)
items[858].noTooltip = false; flush()
assert(macros.HealthPotionBot:find('item:858', 1, true), 'Retry asynchronously missing tooltip')
items[858].noTooltip = true; fire('BAG_UPDATE_DELAYED'); flush(); flush(); flush(); flush(); flush()
assert(#timers == 0, 'Missing tooltip retries are bounded')
items[858].noTooltip = false; fire('BAG_UPDATE_DELAYED'); flush()
SlashCmdList.PotionBot('diagnose')
assert(PotionBotDiagnostics.macros.HealthPotionBot.verified)
assert(PotionBotDiagnostics.build == '70374' and #PotionBotDiagnostics.items == 1)
assert(PotionBotDiagnostics.items[1].reason == 'candidate')
assert(PotionBotDiagnostics.items[1].lines[1] == 'Use: Restores 150 health and 200 mana.')
macros = {}; rejectMacroWrite = true; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.macros.HealthPotionBot.error == 'Macro write did not take effect')
rejectMacroWrite = false
local savedAPI = C_TooltipInfo; C_TooltipInfo = nil
fire('BAG_UPDATE_DELAYED'); flush()
assert(not PotionBotDiagnostics.lastError and PotionBotDiagnostics.missingTooltips == 1, 'Missing tooltip API is a bounded cache miss')
C_TooltipInfo = savedAPI
local savedContainerAPI = C_Container; C_Container = nil
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.lastError, 'Record a real scan API failure')
C_Container = savedContainerAPI
items[117] = {subclass=5, lines={'Tough Jerky', 'Use: Restores 61.2 health over 18 sec.'}}
items[159] = {subclass=5, lines={'Refreshing Spring Water', 'Use: Restores 151 mana over 18 sec.'}}
items[858].lines = {'Use: Restores 140 to 180 health.'}
bags = {117,159,858,2455}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:858; [nocombat] item:117')
assert(macros.ManaPotionBot == '#showtooltip\n/use [combat] item:2455; [nocombat] item:159')
assert(PotionBotDiagnostics.food == 117 and PotionBotDiagnostics.water == 159)
items[90007] = {subclass=5, stackCount=2, lines={'Other Jerky', 'Use: Restores 61.2 health over 18 sec.'}}
items[117].stackCount = 10
bags = {117,90007,159,858,2455}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 90007, 'Prefer the smaller stack for equivalent food')
items[90007].lines = {'Other Jerky', 'Use: Restores 30 health over 18 sec.'}
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 117, 'Restoration takes priority over stack size')
bags = {117,159,858,2455}; fire('BAG_UPDATE_DELAYED'); flush()
local preparedMacro = macros.HealthPotionBot
combat = true; fire('PLAYER_REGEN_DISABLED'); flush()
assert(macros.HealthPotionBot == preparedMacro, 'Combat condition must work without rewriting macro')
combat = false; fire('PLAYER_REGEN_ENABLED'); flush()
items[90001] = {subclass=5, lines={'Combined Meal', 'Use: Restores 180 health and 360 mana over 18 sec.'}}
bags = {90001,117,159,858}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:858; [nocombat] item:90001')
assert(PotionBotDiagnostics.food == 90001 and PotionBotDiagnostics.water == 90001, 'Rank each meal resource by rate; avoid duplicate use')
bags = {117}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot == '#showtooltip\n/use [nocombat] item:117', 'Food-only fallback')
bags = {159}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot == '#showtooltip', 'Health macro must not substitute water for missing food')
assert(macros.ManaPotionBot == '#showtooltip\n/use [nocombat] item:159', 'Water stays on mana macro')
bags = {858}; fire('BAG_UPDATE_DELAYED'); flush()
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:858', 'Never substitute potions for missing food/water')
items[117].level = 61; bags = {117,159}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 0 and PotionBotDiagnostics.water == 159)
items[117].level = 1; items[117].subclass = 2 -- An elixir must not be classified as food.
fire('BAG_UPDATE_DELAYED'); flush(); assert(PotionBotDiagnostics.food == 0)
items[117].subclass = 5
items[90002] = {subclass=5, lines={'Buff Food', 'Use: Restores 30 health over 18 sec. If you spend 10 seconds eating you will become well fed.'}}
bags = {117,159,858,2455,90002}; auras = {}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.wellFed == 'missing' and PotionBotDiagnostics.food == 90002, 'Prefer buff food despite slower regeneration when Well Fed is missing')
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:858; [nocombat] item:90002')
assert(macros.ManaPotionBot == '#showtooltip\n/use [combat] item:2455; [nocombat] item:159')
auras = {{name='Well Fed'}}; fire('UNIT_AURA', 'player'); flush()
assert(PotionBotDiagnostics.wellFed == 'present' and PotionBotDiagnostics.food == 117, 'Use plain food when already Well Fed')
auras = {}; fire('UNIT_AURA', 'player'); flush()
assert(PotionBotDiagnostics.food == 90002, 'Reselect buff food after expiration')
PotionBotVariables.preferWellFedChecked = false; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 117, 'Preference can be disabled')
PotionBotVariables.preferWellFedChecked = true
auras = {{name=secret}}; fire('UNIT_AURA', 'player'); flush()
assert(PotionBotDiagnostics.wellFed == 'unknown' and PotionBotDiagnostics.food == 117, 'Secret aura must not be treated as missing Well Fed')
auras = {{name='Well Fed'}}; bags = {90002}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 90002, 'Buff food remains a fallback if no plain food exists')
combat=true; auras={}; fire('UNIT_AURA','player'); flush()
assert(PotionBotDiagnostics.wellFed == 'present', 'No aura inspection or macro edits during combat')
combat=false; fire('PLAYER_REGEN_ENABLED'); flush()
assert(PotionBotDiagnostics.wellFed == 'missing')
-- Exact public tooltip captured from the user's Forever build 70374.
items[2888] = {subclass=5, lines={'Beer Basted Boar Ribs', 'Use: Restores 58 health over 18 sec.  Must remain seated while eating. If you spend at least 10 sec eating, you will become well fed and gain 1 Strength for 15 min. Additionally, experience gained from kills is increased by 5%. (1 |4Sec:Sec; Cooldown)'}}
items[90003] = {subclass=5, lines={'Spirit Meal', 'Use: Restores 40 health over 18 sec. You will become well fed and gain 8 Spirit for 15 min.'}}
items[90004] = {subclass=5, lines={'Stamina Meal', 'Use: Restores 50 health over 18 sec. You will become well fed and gain 4 Stamina for 15 min.'}}
items[90005] = {subclass=5, lines={'Shared Meal', 'Use: Restores 45 health over 18 sec. You will become well fed and gain 4 Stamina and Spirit for 15 min.'}}
bags = {2888,90003,90004,90005}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 90005, 'With equal primary Stamina, Spirit is a tiebreaker before regeneration')
assert(PotionBotDiagnostics.items[1].foodStats.strength == 1, 'Parse real Forever Strength tooltip without mistaking XP bonus for stats')
assert(PotionBotDiagnostics.items[4].foodStats.spirit == 4 and PotionBotDiagnostics.items[4].foodStats.stamina == 4)
assert(not control('Up'):IsVisible() and control('Food for health'):IsVisible())
click('Food buffs')
assert(control('Up'):IsVisible() and not control('Food for health'):IsVisible())
local up, down = {}, {}
for _, frame in ipairs(frames) do
    if frame.text == 'Up' then up[#up+1] = frame end
    if frame.text == 'Down' then down[#down+1] = frame end
end
assert(#up == 8 and #down == 8 and not up[1].enabled and not down[8].enabled)
for position=5,2,-1 do click('Up', position) end -- Move Spirit to the top through the real GUI callbacks.
assert(PotionBotVariables.foodStatPriority[1] == 'spirit')
assert(PotionBotDiagnostics.food == 90003, 'GUI priority edit immediately reselects the Spirit meal')
local count = #frames; frames[2]:Show()
assert(#frames == count and PotionBotVariables.foodStatPriority[1] == 'spirit', 'Reopening settings preserves priority without duplicating controls')
auras={{name='Well Fed'}}; bags={117,2888,90003}; fire('UNIT_AURA','player'); flush()
assert(PotionBotDiagnostics.food == 117, 'Stat priority must not waste buff food when already Well Fed')
auras={}; bags={117,2888}; fire('UNIT_AURA','player'); flush()
assert(PotionBotDiagnostics.food == 2888, 'Fall back to another available buff stat when preferred stat is missing')
PotionBotVariables.foodStatPriority = {'spirit','spirit','invalid','intellect'}
fire('BAG_UPDATE_DELAYED'); flush()
assert(#PotionBotVariables.foodStatPriority == 8 and PotionBotVariables.foodStatPriority[1] == 'spirit' and PotionBotVariables.foodStatPriority[2] == 'intellect', 'Normalize saved priority while preserving valid user order')
-- A new addon load must retain the user's saved order.
fire('ADDON_LOADED','PotionBot'); flush()
assert(PotionBotVariables.foodStatPriority[1] == 'spirit')
''')
lua.execute(r'''
-- Percentage meals: use each resource's maximum and compare rates, not duration.
items[20416] = {subclass=5, lines={'Bobbing Apple', 'Use: Restores 3% of your health and mana per second for 25 sec. Must remain seated while eating.'}}
items[20389] = {subclass=8, lines={'Candy Corn', 'Use: Restores 3% of your health and mana per second for 25 sec. Must remain seated while eating.'}}
auras = {}; bags = {20416,117,159,858,2455}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 20416 and PotionBotDiagnostics.water == 20416)
assert(PotionBotDiagnostics.items[1].health == 30 and PotionBotDiagnostics.items[1].mana == 24)
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:858; [nocombat] item:20416')
assert(macros.ManaPotionBot == '#showtooltip\n/use [combat] item:2455; [nocombat] item:20416')
bags = {20389}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 20389 and PotionBotDiagnostics.water == 20389)
-- Exact Bobbing Apple tooltip and metadata saved by Forever build 70450.
items[20516] = {subclass=5, lines={'Bobbing Apple', 'Soulbound', 'Unique (5)', 'Use: Restores 2% of your health per second for 24 sec.  Must remain seated while eating.  If you spend at least 10 seconds eating you will become well fed and gain Stamina and Spirit for 15 min.'}}
bags = {20516,159}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 20516 and PotionBotDiagnostics.water == 159)
assert(PotionBotDiagnostics.items[1].health == 20 and PotionBotDiagnostics.items[1].mana == nil)
items[90006] = {subclass=5, lines={'Faster Health Meal', 'Use: Restores 720 health over 18 sec.'}}
bags = {20416,90006}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 90006 and PotionBotDiagnostics.water == 20416, 'Compare health and mana rates independently')
items[20416].lines = {'Use: Restores 3% of your health and 2% of your mana per second for 25 sec.'}
bags = {20416}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.items[1].health == 30 and PotionBotDiagnostics.items[1].mana == 16, 'Separate percentages must not borrow another resource value')
items[20416].lines = {'Use: Restores 3% of your health per second for 25 sec.'}
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.food == 20416 and PotionBotDiagnostics.water == 0, 'Health-only meal must not restore mana')
items[20416].lines = {'Use: Restores 6% of your health and mana every 2 sec for 25 sec.'}
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.items[1].health == 30 and PotionBotDiagnostics.items[1].mana == 24, 'Normalize periodic ticks')
items[20416].lines = {'Use: Restores 75% of your health and mana over 25 sec.'}
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.items[1].health == 30 and PotionBotDiagnostics.items[1].mana == 24, 'Shared total percentage')
local healthMax, powerMax = UnitHealthMax, UnitPowerMax
UnitHealthMax = function() return 2000 end; UnitPowerMax = function() return 0 end
fire('UNIT_MAXHEALTH','player'); flush()
assert(PotionBotDiagnostics.items[1].health == 60 and PotionBotDiagnostics.water == 0)
UnitHealthMax = function() return secret end; UnitPowerMax = function() return secret end
fire('UNIT_MAXPOWER','player'); flush()
assert(PotionBotDiagnostics.food == 0 and PotionBotDiagnostics.water == 0, 'Restricted maxima must not be read arithmetically')
UnitHealthMax, UnitPowerMax = healthMax, powerMax
items[20416].subclass = 1
items[20416].lines = {'Use: Restores 3% of your health and mana per second for 25 sec.'}
bags = {20416,858,2455}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.health == 858 and PotionBotDiagnostics.mana == 2455, 'Periodic effects must stay out of combat slots')
''')
print('PASS: Percentage meals, shared and separate resources, per-second and tick rates, food ranking, macro bodies, changing/restricted maxima and combat exclusion')

lua.execute(r'''
-- Exact Healthstone tooltip and subclass saved by Forever build 70450.
items[5512] = {name='Minor Healthstone', subclass=8, lines={'Minor Healthstone', 'Conjured Item', 'Unique', 'Use: Instantly restores 120 life.', '<Made by Lil Wrenchgleam>'}}
items[118].lines = {'Minor Healing Potion', 'Use: Restores 70 to 90 health.'}
bags = {5512,118}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.health == 5512, 'Real life wording must select Healthstone over potion')
assert(PotionBotDiagnostics.items[1].health == 120)
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:5512', 'Verify actual health macro body')
items[5511] = {name='Lesser Healthstone', subclass=8, lines={'Lesser Healthstone', 'Conjured Item', 'Use: Instantly restores 250 life.'}}
items[118].lines = {'Use: Restores 900 health.'}
bags = {118,5512,5511}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.health == 5511, 'Best stone must beat even a larger potion')
assert(macros.HealthPotionBot == '#showtooltip\n/use [combat] item:5511')
bags = {118}; fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.health == 118, 'Fall back when stones are exhausted')
''')
print('PASS: Captured Forever life tooltip, Minor/Lesser Healthstone priority and actual macro body')

lua.execute(r'''
local original = C_TooltipInfo.GetBagItem
items[118].lines = {'Use: Restores 70 to 90 health.'}
items[2455].lines = {'Use: Restores 140 to 180 mana.'}
bags = {118,2455}
C_TooltipInfo.GetBagItem = function(bag, slot)
    if slot == 1 then error('Tooltip unavailable on this client') end
    return original(bag, slot)
end
fire('BAG_UPDATE_DELAYED'); flush()
assert(not PotionBotDiagnostics.lastError, 'One tooltip failure must not abort the scan')
assert(PotionBotDiagnostics.health == 0 and PotionBotDiagnostics.mana == 2455)
assert(PotionBotDiagnostics.missingTooltips == 1)
for i=1,5 do flush() end
assert(#timers == 0, 'Unavailable tooltip retries remain bounded')
C_TooltipInfo.GetBagItem = function(bag, slot)
    if slot == 1 then return {lines={{leftText='Use: Restores 900 health.'},{leftText=secret}}} end
    return original(bag, slot)
end
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.health == 0, 'Do not rank a partially restricted tooltip')
C_TooltipInfo.GetBagItem = original
fire('BAG_UPDATE_DELAYED'); flush()
assert(PotionBotDiagnostics.health == 118 and PotionBotDiagnostics.mana == 2455, 'Recover when tooltip becomes readable')
''')
print('PASS: Isolated tooltip API errors, no partial rankings, bounded retries and recovery')

lua.execute(r'''
click('Macros')
local db = PotionBotVariables
assert(db.healthMode == 'specialFirst' and db.manaMode == 'specialFirst')
assert(db.useFood and db.useWater and db.preferSmallFoodStacks and not db.preferConjuredMeals and not db.saveBuffFood)
click('HealthPotionBot')
assert(not control('>', 1).enabled and not control('Food for health').enabled and control('>', 2).enabled)
SlashCmdList.PotionBot('enable'); flush()
assert(control('HealthPotionBot'):GetChecked() and control('>', 1).enabled and control('Food for health').enabled)

local function scan(...)
    bags = {...}; fire('BAG_UPDATE_DELAYED'); flush()
    assert(not PotionBotDiagnostics.lastError)
end
local function nextMode(mode, health, mana)
    click('>', 1); click('>', 2)
    assert(db.healthMode == mode and db.manaMode == mode, mode)
    assert(PotionBotDiagnostics.health == health and PotionBotDiagnostics.mana == mana, mode)
end
items[90008] = {lines={'Use: Restores 90 health and 200 mana.'}}
scan(5512,5514,90008)
nextMode('potionFirst', 90008, 90008)
scan(5512,5514)
assert(PotionBotDiagnostics.health == 5512 and PotionBotDiagnostics.mana == 5514, 'First allows fallback')
scan(90008,5512,5514)
nextMode('strongest', 5512, 90008)
nextMode('specialOnly', 5512, 5514)
scan(90008)
assert(macros.HealthPotionBot == '#showtooltip' and macros.ManaPotionBot == '#showtooltip', 'No potion fallback')
assert(PotionBotDiagnostics.items[1].reason == 'excluded by combat settings')
click('>', 1)
assert(PotionBotDiagnostics.health == 90008 and PotionBotDiagnostics.mana == 0, 'Independent dual potion branches')
click('>', 2)
assert(PotionBotDiagnostics.mana == 90008)
scan(5512,5514)
assert(macros.HealthPotionBot == '#showtooltip' and macros.ManaPotionBot == '#showtooltip', 'No stone or gem fallback')
scan(5512,5514,90008,117,159)
nextMode('off', 0, 0)
assert(macros.HealthPotionBot == '#showtooltip\n/use [nocombat] item:117')
assert(macros.ManaPotionBot == '#showtooltip\n/use [nocombat] item:159')
nextMode('specialFirst', 5512, 5514)
combat = true
click('<', 1); click('Water for mana')
assert(db.healthMode == 'off' and not db.useWater)
assert(macros.HealthPotionBot:find('item:5512') and macros.ManaPotionBot:find('item:159'), 'Wait for combat end')
combat = false; fire('PLAYER_REGEN_ENABLED'); flush()
assert(macros.HealthPotionBot == '#showtooltip\n/use [nocombat] item:117')
assert(macros.ManaPotionBot == '#showtooltip\n/use [combat] item:5514')
fire('ADDON_LOADED','PotionBot'); flush(); frames[2]:Show()
assert(db.healthMode == 'off' and not control('Water for mana'):GetChecked() and db.foodStatPriority[1] == 'spirit')
click('Food for health')
assert(macros.HealthPotionBot == '#showtooltip' and PotionBotDiagnostics.water == 0)
assert(PotionBotDiagnostics.items[4].reason == 'disabled by food and drink settings')
click('Food for health'); click('Water for mana')

items[90007].lines = items[117].lines
scan(117,90007)
assert(PotionBotDiagnostics.food == 90007)
click('Use smaller food stacks first on a tie')
assert(PotionBotDiagnostics.food == 117, 'Break ties by item ID when stack preference is off')
items[90009] = {subclass=5, lines={'Conjured Item', 'Use: Restores 20 health and 30 mana over 18 sec.'}}
scan(117,159,90009)
assert(PotionBotDiagnostics.food == 117 and PotionBotDiagnostics.water == 159)
click('Prefer conjured food and water over faster recovery')
assert(PotionBotDiagnostics.food == 90009 and PotionBotDiagnostics.water == 90009)
scan(90009,2888)
assert(PotionBotDiagnostics.food == 2888, 'Buff food still takes precedence')

click('Food buffs')
click('Prefer buff food when Well Fed is missing')
assert(not control('Up', 2).enabled and PotionBotDiagnostics.food == 90009)
items[90010] = {subclass=5, lines={'Use: Restores 180 health and 360 mana over 18 sec. You will become well fed.'}}
auras = {{name='Well Fed'}}; scan(90010)
assert(PotionBotDiagnostics.food == 90010 and PotionBotDiagnostics.water == 90010)
click('Save buff food while Well Fed or if its status is unknown')
assert(macros.HealthPotionBot == '#showtooltip' and macros.ManaPotionBot == '#showtooltip')
assert(PotionBotDiagnostics.saveBuffFood and PotionBotDiagnostics.items[1].reason == 'saving Well Fed food')
auras = {{name=secret}}; scan(90010,117,159)
assert(PotionBotDiagnostics.wellFed == 'unknown' and PotionBotDiagnostics.food == 117 and PotionBotDiagnostics.water == 159)
auras = {}; fire('UNIT_AURA','player'); flush()
assert(PotionBotDiagnostics.food == 90010 and PotionBotDiagnostics.water == 90010, 'Release saved meals when Well Fed expires')
db.healthMode, db.useWater, db.saveBuffFood = 'invalid', 'yes', 1
fire('ADDON_LOADED','PotionBot'); flush()
assert(db.healthMode == 'specialFirst' and db.useWater == true and db.saveBuffFood == false)
assert(not db.preferWellFedChecked and not db.preferSmallFoodStacks and db.preferConjuredMeals, 'Preserve valid toggles')
''')
print('PASS: Settings pages and callbacks, combat modes, meal choices, buff protection, saved preferences and combat deferral')

print('PASS: Real Forever food stat text, shared stat values, primary/secondary ranking, GUI Up/Down callbacks, immediate reselection, reopening settings, saved priority validation and reload persistence')
print('PASS: Health uses food, mana uses water, conditional Well Fed priority, buff gained/lost, preference disabled, secret aura and combat deferral')
print('PASS: Food and water, decimal restoration, secure combat/nocombat branches, no macro rewrites at combat start, combined meals, missing food/water, level and non-food filtering')
print('PASS: Lua 5.1 load, potion ranking, conjured priority, combat deferral, timer race, empty bags, item cache, level, secret text, ranges, periodic exclusion, actual settings construction, disabled macro, account/character macro slots, dual effects, percentages, bounded tooltip retries, persisted diagnosis, failed macro writes and API errors')
