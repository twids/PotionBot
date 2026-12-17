-- PotionBot: select bag consumables out of combat; the player activates the macros.
local addonName = ... or "PotionBot"
local VERSION = "5.6.0-forever-beta"
local PotionBot = CreateFrame("Frame")
local pending, queued = false, false
local healthPotionCurrent, manaPotionCurrent = 0, 0
local foodCurrent, waterCurrent = 0, 0
local PotionBotDB
local report, waitingItems = {}, {}
local tooltipRetries = 0
local statOptions = {
    {key="stamina", label="Stamina", terms={"stamina"}},
    {key="strength", label="Strength", terms={"strength"}},
    {key="agility", label="Agility", terms={"agility"}},
    {key="intellect", label="Intellect", terms={"intellect"}},
    {key="spirit", label="Spirit", terms={"spirit"}},
    {key="spellpower", label="Spell power", terms={"spell power", "spell damage"}},
    {key="attackpower", label="Attack power", terms={"attack power"}},
    {key="healing", label="Healing", terms={"healing"}},
}
local statByKey = {}
for _, option in ipairs(statOptions) do statByKey[option.key] = option end

local function Message(text)
    DEFAULT_CHAT_FRAME:AddMessage("|cff69ccf0PotionBot|r: " .. text)
end

local function NewReport()
    local version, build, _, interface = GetBuildInfo()
    report = {version=VERSION, client=version, build=build, interface=interface,
        locale=GetLocale(), items={}, macros={}, scanned=0, missingTooltips=0}
    PotionBotDiagnostics = report
end

-- Classic conjured items have names such as Mana Ruby, rather than "mana gem".
local healthstones = {
    [5512]=true, [5511]=true, [5509]=true, [5510]=true, [9421]=true,
    [19004]=true, [19005]=true, [19006]=true, [19007]=true,
    [19008]=true, [19009]=true, [19010]=true, [19011]=true,
    [19012]=true, [19013]=true,
}
-- Forever classifies Hallow's End Candy Corn as Other rather than Food & Drink.
local seasonalMeals = { [20389]=true }
local manaGems = { [5514]=true, [5513]=true, [8007]=true, [8008]=true }

local toggleDefaults = {
    healthPotionChecked=true, manaPotionChecked=true,
    useFood=true, useWater=true, preferConjuredMeals=false, preferSmallFoodStacks=true,
    preferWellFedChecked=true, saveBuffFood=false,
}
local combatModes = {
    {key="specialFirst", health="Healthstones first", mana="Mana Gems first"},
    {key="potionFirst", health="Healing potions first", mana="Mana potions first"},
    {key="strongest", health="Most health restored", mana="Most mana restored"},
    {key="specialOnly", health="Healthstones only", mana="Mana Gems only"},
    {key="potionOnly", health="Healing potions only", mana="Mana potions only"},
    {key="off", health="Off", mana="Off"},
}
local function CombatModeIndex(key)
    for index, mode in ipairs(combatModes) do
        if key == mode.key then return index end
    end
    return 1
end

local function InitializePotionBotDB()
    if type(PotionBotVariables) ~= "table" then PotionBotVariables = {} end
    for key, default in pairs(toggleDefaults) do
        if type(PotionBotVariables[key]) ~= "boolean" then PotionBotVariables[key] = default end
    end
    for _, key in ipairs({"healthMode", "manaMode"}) do
        PotionBotVariables[key] = combatModes[CombatModeIndex(PotionBotVariables[key])].key
    end
    local order, seen = {}, {}
    if type(PotionBotVariables.foodStatPriority) == "table" then
        for _, key in ipairs(PotionBotVariables.foodStatPriority) do
            if statByKey[key] and not seen[key] then order[#order+1] = key; seen[key] = true end
        end
    end
    for _, option in ipairs(statOptions) do
        if not seen[option.key] then order[#order+1] = option.key end
    end
    PotionBotVariables.foodStatPriority = order
    PotionBotDB = PotionBotVariables
end

local function IsPublic(value)
    return not issecretvalue or not issecretvalue(value)
end

local function WellFedState()
    if not C_UnitAuras or not C_UnitAuras.GetAuraDataByIndex then return "unknown" end
    local unknown = false
    for index = 1, 255 do
        local ok, aura = pcall(C_UnitAuras.GetAuraDataByIndex, "player", index, "HELPFUL")
        if not ok or not IsPublic(aura) then return "unknown" end
        if not aura then return unknown and "unknown" or "missing" end
        if IsPublic(aura.name) and type(aura.name) == "string" then
            if aura.name:lower() == "well fed" then return "present" end
        else
            unknown = true
        end
    end
    return "unknown"
end

local function TooltipLines(bag, slot)
    local lines = {}
    -- A missing/restricted tooltip is a cache miss, not a failed bag scan.
    -- The caller already bounds retries for empty tooltips.
    local ok = pcall(function()
        if not (C_TooltipInfo and C_TooltipInfo.GetBagItem) then return end
        local data = C_TooltipInfo.GetBagItem(bag, slot)
        if not IsPublic(data) or type(data) ~= "table" or not IsPublic(data.lines) or type(data.lines) ~= "table" then return end
        for _, line in ipairs(data.lines) do
            if not IsPublic(line) or type(line) ~= "table" then error("Unreadable tooltip line") end
            if not IsPublic(line.leftText) then error("Restricted tooltip text") end
            if type(line.leftText) == "string" then
                lines[#lines + 1] = line.leftText:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")
            end
        end
    end)
    return ok and lines or {}
end

local function Amount(text, resource, meal)
    text = text:lower():gsub("\194\160", " ")
    -- Forever Healthstones use "life" where other items use "health".
    text = text:gsub("%f[%a]life%f[%A]", "health")
    -- Meals are compared by restoration per second; combat items by instant amount.
    if not (text:find("restor") or text:find("heals? ")) then return nil end
    local seconds = text:match("over ([%d%.]+) sec")
    local tick = text:match("every ([%d%.]+) sec")
    local perSecond = text:find("per second", 1, true) or text:find("per sec", 1, true)
    if meal then
        seconds = perSecond and 1 or tonumber(tick or seconds)
        if not seconds or seconds <= 0 then return nil end
    else
        if seconds or tick or perSecond then return nil end
        seconds = 1
    end
    -- A percentage may apply to both resources, or each may have its own value.
    -- Stop at the next number so a health percentage cannot absorb a mana value.
    for percent, effect in text:gmatch("([%d%.]+)%%([^%d%%%.]*)") do
        effect = effect:gsub("^%s*of%s+", ""):gsub("^%s*your%s+", "")
            :gsub("^%s*total%s+", ""):gsub("^%s*maximum%s+", ""):gsub("^%s+", "")
        local applies = effect:match("^" .. resource .. "%f[%A]")
            or effect:match("^health and " .. resource .. "%f[%A]")
            or effect:match("^mana and " .. resource .. "%f[%A]")
        if applies then
            local maximum
            if resource == "health" then maximum = UnitHealthMax("player") else maximum = UnitPowerMax("player", 0) end
            if IsPublic(maximum) and type(maximum) == "number" and maximum > 0 then
                return maximum * tonumber(percent) / 100 / seconds
            end
            return nil
        end
    end
    -- Match each resource independently, including dual-resource potions.
    local low, high = text:match("([%d,%.]+) to ([%d,%.]+) " .. resource)
    if low then return (tonumber((low:gsub(",", ""))) + tonumber((high:gsub(",", "")))) / 2 / seconds end
    local fixed = text:match("([%d,%.]+) " .. resource)
    if fixed then return tonumber((fixed:gsub(",", ""))) / seconds end
end

local function Better(candidate, current)
    if not current then return true end
    if candidate.preferred ~= current.preferred then return candidate.preferred end
    if candidate.amount ~= current.amount then return candidate.amount > current.amount end
    if candidate.conjured ~= current.conjured then return candidate.conjured end
    if candidate.stackCount and current.stackCount and candidate.stackCount ~= current.stackCount then
        return candidate.stackCount < current.stackCount
    end
    return candidate.id < current.id
end

local function SelectCombatItem(current, id, amount, conjured, special, mode)
    if mode == "off" or (mode == "specialOnly" and not special) or (mode == "potionOnly" and special) then
        return current, false
    end
    local preferred = (mode == "specialFirst" and special) or (mode == "potionFirst" and not special)
    local item = {id=id, amount=amount, preferred=preferred, conjured=conjured}
    return Better(item, current) and item or current, true
end

local function FoodStats(text)
    local stats = {}
    -- Read the benefit after Well Fed, not the food name or health/mana restoration.
    local benefit = text:match("well[%s%-]+fed(.*)")
    if not benefit then return stats end
    for _, option in ipairs(statOptions) do
        for _, term in ipairs(option.terms) do
            local value = benefit:match("([%d,%.]+)%s+" .. term .. "%f[%A]")
                or benefit:match(term .. " by ([%d,%.]+)")
            if value then
                stats[option.key] = math.max(stats[option.key] or 0, tonumber((value:gsub(",", ""))) or 0)
            end
        end
    end
    -- Classic food commonly shares a value: "gain 8 Stamina and Spirit".
    local amount, first, second = benefit:match("([%d,%.]+)%s+(%a+)%s+and%s+(%a+)")
    if amount and statByKey[first] and statByKey[second] then
        local value = tonumber((amount:gsub(",", "")))
        if value then stats[first] = stats[first] or value; stats[second] = stats[second] or value end
    end
    local spellBonus = benefit:match("damage done by magical spells and effects by up to ([%d,]+)")
        or benefit:match("damage and healing done by magical spells and effects by up to ([%d,]+)")
    if spellBonus then stats.spellpower = tonumber((spellBonus:gsub(",", ""))) end
    local healingBonus = benefit:match("healing done by spells and effects by up to ([%d,]+)")
    if healingBonus then stats.healing = tonumber((healingBonus:gsub(",", ""))) end
    return stats
end

local function BetterBuffFood(candidate, current)
    if not current then return true end
    for _, key in ipairs(PotionBotDB.foodStatPriority) do
        local a, b = candidate.stats[key] or 0, current.stats[key] or 0
        if a ~= b then return a > b end
    end
    return Better(candidate, current)
end

local function MealCandidates(entry, text, conjured, wellFed)
    if not entry.health and not entry.mana then return end
    entry.wellFedFood = text:find("well[%s%-]+fed") ~= nil
    -- Check before splitting a combined meal so the mana macro cannot spend saved food.
    if entry.wellFedFood and PotionBotDB.saveBuffFood and wellFed ~= "missing" then
        entry.reason = "saving Well Fed food"
        return
    end

    local food, water
    local preferred = PotionBotDB.preferConjuredMeals and conjured
    if entry.health and PotionBotDB.useFood then
        food = {id=entry.id, amount=entry.health, preferred=preferred, conjured=conjured}
        if PotionBotDB.preferSmallFoodStacks then
            local info = C_Container.GetContainerItemInfo(entry.bag, entry.slot)
            if info and IsPublic(info.stackCount) then food.stackCount = info.stackCount end
        end
        if entry.wellFedFood then
            food.stats = FoodStats(text)
            entry.foodStats = food.stats
        end
    end
    if entry.mana and PotionBotDB.useWater then
        water = {id=entry.id, amount=entry.mana, preferred=preferred, conjured=conjured}
    end
    if not food and not water then entry.reason = "disabled by food and drink settings" end
    return food, water
end

local function ScanBags()
    NewReport()
    local bestHealth, bestMana, bestFood, bestWater, bestBuffFood, bestPlainFood
    local wellFed = WellFedState()
    report.wellFed, report.preferWellFed = wellFed, PotionBotDB.preferWellFedChecked
    report.foodStatPriority = PotionBotDB.foodStatPriority
    report.healthMode, report.manaMode = PotionBotDB.healthMode, PotionBotDB.manaMode
    report.useFood, report.useWater = PotionBotDB.useFood, PotionBotDB.useWater
    report.preferConjuredMeals = PotionBotDB.preferConjuredMeals
    report.preferSmallFoodStacks = PotionBotDB.preferSmallFoodStacks
    report.saveBuffFood = PotionBotDB.saveBuffFood
    local level = UnitLevel("player")
    local bagSlots = NUM_BAG_SLOTS or (Constants and Constants.InventoryConstants and Constants.InventoryConstants.NumBagSlots) or 4
    for bag = 0, bagSlots do
        for slot = 1, C_Container.GetContainerNumSlots(bag) do
            local id = C_Container.GetContainerItemID(bag, slot)
            if id then
                report.scanned = report.scanned + 1
                local name, _, _, _, minLevel, _, _, _, _, _, _, classID, subclassID = C_Item.GetItemInfo(id)
                local entry = {id=id, bag=bag, slot=slot, name=name, minLevel=minLevel,
                    classID=classID, subclassID=subclassID}
                if not name then
                    entry.reason = "waiting for item data"
                    if not waitingItems[id] then
                        waitingItems[id] = true
                        C_Item.RequestLoadItemDataByID(id)
                    end
                elseif minLevel and minLevel > level then
                    entry.reason = "requires higher level"
                else
                    local lines = TooltipLines(bag, slot)
                    local text = table.concat(lines, "\n"):lower()
                    local itemName = name:lower()
                    local stone = healthstones[id] or itemName:find("healthstone", 1, true) ~= nil
                    local gem = manaGems[id] or itemName:find("mana gem", 1, true) ~= nil
                    -- Class/subclass IDs are independent of the client's language.
                    local potion = classID == 0 and subclassID == 1
                    local meal = classID == 0 and (subclassID == 5 or seasonalMeals[id])
                    entry.reason = "not a restoration consumable"
                    if potion or stone or gem or meal then
                        entry.lines = lines
                        local health, mana
                        for _, line in ipairs(lines) do
                            health = Amount(line, "health", meal) or health
                            mana = Amount(line, "mana", meal) or mana
                        end
                        local conjured = text:find("conjured", 1, true) ~= nil
                        entry.health, entry.mana = health, mana
                        entry.reason = (health or mana) and "candidate" or "no readable restoration effect"
                        entry.kind = meal and "food/drink" or "combat item"
                        if #lines == 0 then
                            entry.reason = "waiting for tooltip"
                            report.missingTooltips = report.missingTooltips + 1
                        end
                        if meal then
                            local food, water = MealCandidates(entry, text, conjured, wellFed)
                            if food then
                                if entry.wellFedFood then
                                    if BetterBuffFood(food, bestBuffFood) then bestBuffFood = food end
                                elseif Better(food, bestPlainFood) then
                                    bestPlainFood = food
                                end
                                if Better(food, bestFood) then bestFood = food end
                            end
                            if water and Better(water, bestWater) then bestWater = water end
                        elseif health or mana then
                            local healthAllowed, manaAllowed
                            if health and not gem then
                                bestHealth, healthAllowed = SelectCombatItem(bestHealth, id, health, conjured, stone, PotionBotDB.healthMode)
                            end
                            if mana and not stone then
                                bestMana, manaAllowed = SelectCombatItem(bestMana, id, mana, conjured, gem, PotionBotDB.manaMode)
                            end
                            if not healthAllowed and not manaAllowed then entry.reason = "excluded by combat settings" end
                        end
                    end
                end
                if (#report.items < 80) and (not name or classID == 0 or healthstones[id] or manaGems[id]) then
                    report.items[#report.items + 1] = entry
                end
            end
        end
    end
    healthPotionCurrent = bestHealth and bestHealth.id or 0
    manaPotionCurrent = bestMana and bestMana.id or 0
    if PotionBotDB.preferWellFedChecked then
        if wellFed == "missing" then
            bestFood = bestBuffFood or bestPlainFood
        else
            -- An unreadable aura is not evidence that Well Fed is absent.
            bestFood = bestPlainFood or bestBuffFood
        end
    end
    foodCurrent = bestFood and bestFood.id or 0
    waterCurrent = bestWater and bestWater.id or 0
    report.health, report.mana = healthPotionCurrent, manaPotionCurrent
    report.food, report.water = foodCurrent, waterCurrent
    report.healthEnabled, report.manaEnabled = PotionBotDB.healthPotionChecked, PotionBotDB.manaPotionChecked
end

local function UpdateMacro(name, combatID, restID)
    local index = GetMacroIndexByName(name)
    -- Secure conditions choose the action and tooltip without editing during combat.
    local choices = {}
    if combatID > 0 then choices[#choices + 1] = "[combat] item:" .. combatID end
    if restID > 0 then choices[#choices + 1] = "[nocombat] item:" .. restID end
    local body = "#showtooltip"
    if #choices > 0 then body = body .. "\n/use " .. table.concat(choices, "; ") end
    if index == 0 then
        local count, characterCount = GetNumMacros()
        local limits = Constants and Constants.MacroConsts or {}
        local accountMax = limits.MAX_ACCOUNT_MACROS or MAX_ACCOUNT_MACROS or 120
        local characterMax = limits.MAX_CHARACTER_MACROS or MAX_CHARACTER_MACROS or 18
        local perCharacter = count >= accountMax
        if perCharacter and (characterCount or 0) >= characterMax then
            report.macros[name] = {error="No free account or character macro slots"}
            Message("No free macro slots for " .. name .. ".")
            return
        end
        CreateMacro(name, "INV_MISC_QUESTIONMARK", body, perCharacter)
    else
        local _, _, existing = GetMacroInfo(index)
        if existing ~= body then EditMacro(index, name, "INV_MISC_QUESTIONMARK", body) end
    end
    local actualIndex = GetMacroIndexByName(name)
    local _, _, actualBody = GetMacroInfo(actualIndex)
    report.macros[name] = {body=actualBody, expected=body, verified=actualIndex ~= 0 and actualBody == body}
    if not report.macros[name].verified then
        report.macros[name].error = "Macro write did not take effect"
        Message("Could not update " .. name .. ". Run /pb diagnose.")
    end
end

local function RunPotionBot()
    if InCombatLockdown() then pending = true; return end
    pending = false
    InitializePotionBotDB()
    ScanBags()
    if PotionBotDB.healthPotionChecked then UpdateMacro("HealthPotionBot", healthPotionCurrent, foodCurrent) end
    if PotionBotDB.manaPotionChecked then UpdateMacro("ManaPotionBot", manaPotionCurrent, waterCurrent) end
end

local QueueUpdate
local function SafeRun()
    local ok, err = pcall(RunPotionBot)
    if not ok then
        report.lastError = tostring(err)
        PotionBotDiagnostics = report
        Message("Update failed: " .. report.lastError)
    elseif not pending and (report.missingTooltips or 0) > 0 and tooltipRetries < 3 then
        tooltipRetries = tooltipRetries + 1
        QueueUpdate()
    end
end

QueueUpdate = function()
    pending = true
    if queued or InCombatLockdown() then return end
    queued = true
    C_Timer.After(0.2, function()
        queued = false
        SafeRun() -- Recheck combat here: it may have started during the delay.
    end)
end

local panel = CreateFrame("Frame")
panel.name = addonName
panel:Hide()
local optionCheckboxes, modeRows, priorityRows = {}, {}, {}
local panelBuilt = false

local function ModeLabel(resource)
    return combatModes[CombatModeIndex(PotionBotDB[resource .. "Mode"])][resource]
end

local function RefreshOptions()
    for key, checkbox in pairs(optionCheckboxes) do checkbox:SetChecked(PotionBotDB[key]) end
    for resource, row in pairs(modeRows) do
        local enabled = PotionBotDB[resource .. "PotionChecked"]
        row.label:SetText(ModeLabel(resource))
        row.previous:SetEnabled(enabled)
        row.next:SetEnabled(enabled)
        row.meal:SetEnabled(enabled)
    end
    for index, row in ipairs(priorityRows) do
        local option = statByKey[PotionBotDB.foodStatPriority[index]]
        row.label:SetText(index .. ". " .. option.label)
        row.up:SetEnabled(PotionBotDB.preferWellFedChecked and index > 1)
        row.down:SetEnabled(PotionBotDB.preferWellFedChecked and index < #priorityRows)
    end
end

local function SetOption(key, value)
    PotionBotDB[key] = value
    SafeRun()
    RefreshOptions()
end

local function Label(parent, text, x, y, font)
    local label = parent:CreateFontString(nil, "ARTWORK", font or "GameFontHighlight")
    label:SetPoint("TOPLEFT", x, -y)
    label:SetText(text)
    return label
end

local function Button(parent, text, x, y, width, onClick)
    local button = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
    button:SetSize(width, 22)
    button:SetPoint("TOPLEFT", x, -y)
    button:SetText(text)
    button:SetScript("OnClick", onClick)
    return button
end

local function Checkbox(parent, text, key, x, y)
    local checkbox = CreateFrame("CheckButton", nil, parent, "UICheckButtonTemplate")
    checkbox:SetSize(28, 28)
    checkbox:SetPoint("TOPLEFT", x, -y)
    checkbox:HookScript("OnClick", function(self) SetOption(key, self:GetChecked() and true or false) end)
    local label = checkbox:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    label:SetPoint("LEFT", checkbox, "RIGHT", 2, 0)
    label:SetText(text)
    optionCheckboxes[key] = checkbox
    return checkbox
end

local function CombatRow(parent, resource, text, y, meal)
    local key = resource .. "Mode"
    local function Step(offset)
        local index = (CombatModeIndex(PotionBotDB[key]) - 1 + offset) % #combatModes + 1
        SetOption(key, combatModes[index].key)
    end
    Label(parent, text, 24, y + 4)
    local label = parent:CreateFontString(nil, "ARTWORK", "GameFontHighlight")
    label:SetPoint("CENTER", parent, "TOPLEFT", 249, -y - 11)
    modeRows[resource] = {
        label=label, meal=meal,
        previous=Button(parent, "<", 110, y, 30, function() Step(-1) end),
        next=Button(parent, ">", 358, y, 30, function() Step(1) end),
    }
end

local function MovePriority(index, offset)
    local other = index + offset
    local order = PotionBotDB.foodStatPriority
    if other < 1 or other > #order then return end
    order[index], order[other] = order[other], order[index]
    SafeRun()
    RefreshOptions()
end

local function BuildMacroOptions(page)
    Label(page, "Update macros", 16, 54, "GameFontNormal")
    Checkbox(page, "HealthPotionBot", "healthPotionChecked", 16, 72)
    Checkbox(page, "ManaPotionBot", "manaPotionChecked", 226, 72)
    Label(page, "Unchecked macros keep their current contents.", 20, 107, "GameFontHighlightSmall")

    Label(page, "Out of combat", 16, 244, "GameFontNormal")
    local food = Checkbox(page, "Food for health", "useFood", 16, 262)
    local water = Checkbox(page, "Water for mana", "useWater", 226, 262)
    Checkbox(page, "Prefer conjured food and water over faster recovery", "preferConjuredMeals", 16, 291)
    Checkbox(page, "Use smaller food stacks first on a tie", "preferSmallFoodStacks", 16, 320)
    Label(page, "Food buff priorities take precedence over recovery speed.", 20, 356, "GameFontHighlightSmall")

    Label(page, "In combat", 16, 136, "GameFontNormal")
    CombatRow(page, "health", "Health", 158, food)
    CombatRow(page, "mana", "Mana", 186, water)
    Label(page, 'Choose "first" to allow a fallback or "only" to limit the item type.', 20, 215, "GameFontHighlightSmall")
    Label(page, "Changes made in combat apply when combat ends.", 20, 390, "GameFontHighlightSmall")
end

local function BuildBuffOptions(page)
    Label(page, "Well Fed", 16, 54, "GameFontNormal")
    Checkbox(page, "Prefer buff food when Well Fed is missing", "preferWellFedChecked", 16, 72)
    Checkbox(page, "Save buff food while Well Fed or if its status is unknown", "saveBuffFood", 16, 101)
    Label(page, "Saving buff food excludes it from both macros, even as a drink.", 20, 136, "GameFontHighlightSmall")
    Label(page, "Food buff priority (highest first)", 16, 168, "GameFontNormal")
    Label(page, "When you prefer buff food, higher stats win before recovery speed.", 20, 188, "GameFontHighlightSmall")
    for index = 1, #statOptions do
        local y = 210 + (index - 1) * 26
        priorityRows[index] = {
            label=Label(page, "", 24, y + 4),
            up=Button(page, "Up", 205, y, 48, function() MovePriority(index, -1) end),
            down=Button(page, "Down", 259, y, 58, function() MovePriority(index, 1) end),
        }
    end
end

panel:SetScript("OnShow", function()
    if panelBuilt then RefreshOptions(); return end
    local title = Label(panel, addonName, 16, 16, "GameFontHighlightLarge")
    title:SetTextColor(0.41, 0.8, 0.94)
    local macros, buffs = CreateFrame("Frame", nil, panel), CreateFrame("Frame", nil, panel)
    macros:SetAllPoints(panel)
    buffs:SetAllPoints(panel)
    local macroTab, buffTab
    local function ShowPage(showBuffs)
        if showBuffs then macros:Hide(); buffs:Show() else buffs:Hide(); macros:Show() end
        macroTab:SetEnabled(showBuffs)
        buffTab:SetEnabled(not showBuffs)
    end
    macroTab = Button(panel, "Macros", 158, 13, 110, function() ShowPage(false) end)
    buffTab = Button(panel, "Food buffs", 274, 13, 114, function() ShowPage(true) end)
    BuildMacroOptions(macros)
    BuildBuffOptions(buffs)
    ShowPage(false)
    panelBuilt = true
    RefreshOptions()
end)

local categoryId = nil
if InterfaceOptions_AddCategory then
    InterfaceOptions_AddCategory(panel)
elseif Settings and Settings.RegisterAddOnCategory and Settings.RegisterCanvasLayoutCategory then
    local category = Settings.RegisterCanvasLayoutCategory(panel, panel.name)
    categoryId = category:GetID()
    Settings.RegisterAddOnCategory(category)
end

SLASH_PotionBot1 = "/pb"
SLASH_PotionBot2 = "/pp"
SLASH_PotionBot3 = "/potionbot"

local function OnOff(value)
    return value and "on" or "off"
end

local function ShowStatus()
    Message(VERSION .. "  Health macro " .. OnOff(PotionBotDB.healthPotionChecked) ..
        ", mana macro " .. OnOff(PotionBotDB.manaPotionChecked))
    Message("Health item " .. healthPotionCurrent .. " (" .. ModeLabel("health") ..
        "), mana item " .. manaPotionCurrent .. " (" .. ModeLabel("mana") .. ")")
    Message("Food " .. OnOff(PotionBotDB.useFood) .. " (item " .. foodCurrent ..
        "), water " .. OnOff(PotionBotDB.useWater) .. " (item " .. waterCurrent .. ")")
    Message("Prefer conjured meals " .. OnOff(PotionBotDB.preferConjuredMeals) ..
        ", smaller food stacks on ties " .. OnOff(PotionBotDB.preferSmallFoodStacks))
    Message("Well Fed " .. (report.wellFed or "unknown") ..
        ", prefer buff food " .. OnOff(PotionBotDB.preferWellFedChecked) ..
        ", save buff food " .. OnOff(PotionBotDB.saveBuffFood))
    local labels = {}
    for _, key in ipairs(PotionBotDB.foodStatPriority) do labels[#labels+1] = statByKey[key].label end
    Message("Food buff priority: " .. table.concat(labels, " > "))
    if pending then Message(InCombatLockdown() and "Update pending until combat ends." or "Update pending.") end
    if report.lastError then Message("Last error: " .. report.lastError) end
end

function SlashCmdList.PotionBot(input)
    local command = (input or ""):lower():match("^%s*(%S+)")
    if command == "status" then ShowStatus(); return end
    if command == "enable" then
        PotionBotDB.healthPotionChecked, PotionBotDB.manaPotionChecked = true, true
        RefreshOptions()
        QueueUpdate(); Message("Both macros enabled."); return
    end
    if command == "scan" or command == "diagnose" then
        tooltipRetries = 0
        SafeRun()
        ShowStatus()
        if command == "diagnose" then
            for _, entry in ipairs(report.items or {}) do
                Message("Item " .. entry.id .. " " .. (entry.name or "uncached") .. ": " .. entry.reason)
            end
            Message("Diagnostic saved. /reload writes it to PotionBot.lua in SavedVariables.")
        end
        return
    end
    if InterfaceOptionsFrame_OpenToCategory then
        InterfaceOptionsFrame_OpenToCategory(panel)
        InterfaceOptionsFrame_OpenToCategory(panel)
    elseif categoryId then
        Settings.OpenToCategory(categoryId)
    end
end


PotionBot:SetScript("OnEvent", function(self, event, ...)
    if event == "ADDON_LOADED" then
        if ... == addonName then
            InitializePotionBotDB()
            QueueUpdate()
            Message(VERSION .. " loaded. /pb status shows the selected items.")
        end
    elseif event == "PLAYER_REGEN_ENABLED" then
        if pending then QueueUpdate() end
    elseif event == "GET_ITEM_INFO_RECEIVED" then
        local id, success = ...
        if waitingItems[id] then
            waitingItems[id] = nil
            if success then QueueUpdate() end
        end
    elseif event == "UNIT_AURA" or event == "UNIT_MAXHEALTH" or event == "UNIT_MAXPOWER" then
        local unit = ...
        if unit == "player" then QueueUpdate() end
    else
        tooltipRetries = 0
        QueueUpdate()
    end
end)
for _, event in ipairs({
    "ADDON_LOADED", "PLAYER_ENTERING_WORLD", "BAG_UPDATE_DELAYED",
    "PLAYER_LEVEL_UP", "PLAYER_REGEN_ENABLED", "GET_ITEM_INFO_RECEIVED", "UNIT_AURA", "UNIT_MAXHEALTH", "UNIT_MAXPOWER",
}) do PotionBot:RegisterEvent(event) end
InitializePotionBotDB()
