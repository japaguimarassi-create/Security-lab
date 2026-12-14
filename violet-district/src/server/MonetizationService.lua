local MarketplaceService = game:GetService("MarketplaceService")
local BadgeService = game:GetService("BadgeService")
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")

local Config = require(game:GetService("ReplicatedStorage").Shared.Config)
local MonetizationService = {}
local inventoryStore = DataStoreService:GetDataStore("VioletDistrictInventory_v1")

local productRewards = {}
for key, id in pairs(Config.Monetization.DeveloperProducts) do
    if id > 0 then productRewards[id] = key end
end

local function applyInventory(player, inventory)
    player:SetAttribute("ExtraColorSlots", inventory.ExtraColorSlots or 0)
    player:SetAttribute("PaletteExpansions", inventory.PaletteExpansions or 0)
end

local function loadPasses(player)
    for passName, passId in pairs(Config.Monetization.GamePasses) do
        local owns = false
        if passId > 0 then
            local ok, result = pcall(MarketplaceService.UserOwnsGamePassAsync, MarketplaceService, player.UserId, passId)
            owns = ok and result == true
        end
        player:SetAttribute("Pass_" .. passName, owns)
    end

    local ok, inventory = pcall(function()
        return inventoryStore:GetAsync("user_" .. player.UserId)
    end)
    if ok and inventory then applyInventory(player, inventory) end
end

function MonetizationService.AwardBadge(player, badgeName)
    local badgeId = Config.Monetization.Badges[badgeName]
    if not badgeId or badgeId <= 0 then return false end
    local ok, awarded = pcall(BadgeService.AwardBadgeAsync, BadgeService, player.UserId, badgeId)
    return ok and awarded == true
end

function MonetizationService.CanAccessPalette(player, paletteName)
    if paletteName == "Violet" then return true end
    if player:GetAttribute("Pass_ColorStudio") == true then return true end
    return (player:GetAttribute("PaletteExpansions") or 0) > 0
end

function MonetizationService.Init()
    MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player, passId, purchased)
        if not purchased then return end
        for passName, configuredId in pairs(Config.Monetization.GamePasses) do
            if configuredId > 0 and configuredId == passId then
                player:SetAttribute("Pass_" .. passName, true)
            end
        end
    end)

    Players.PlayerAdded:Connect(loadPasses)
    for _, player in Players:GetPlayers() do task.spawn(loadPasses, player) end

    MarketplaceService.ProcessReceipt = function(receiptInfo)
        local reward = productRewards[receiptInfo.ProductId]
        if not reward then return Enum.ProductPurchaseDecision.NotProcessedYet end

        local player = Players:GetPlayerByUserId(receiptInfo.PlayerId)
        if not player then return Enum.ProductPurchaseDecision.NotProcessedYet end

        local ok, inventory = pcall(function()
            return inventoryStore:UpdateAsync("user_" .. receiptInfo.PlayerId, function(previous)
                previous = previous or { Receipts = {}, ExtraColorSlots = 0, PaletteExpansions = 0 }
                previous.Receipts = previous.Receipts or {}
                local receiptKey = tostring(receiptInfo.PurchaseId)
                if previous.Receipts[receiptKey] then return previous end
                previous.Receipts[receiptKey] = true

                if reward == "ExtraColorSlot" then
                    previous.ExtraColorSlots = (previous.ExtraColorSlots or 0) + 1
                elseif reward == "PaletteExpansion" then
                    previous.PaletteExpansions = (previous.PaletteExpansions or 0) + 1
                end
                return previous
            end)
        end)

        if not ok or not inventory then
            return Enum.ProductPurchaseDecision.NotProcessedYet
        end

        applyInventory(player, inventory)
        return Enum.ProductPurchaseDecision.PurchaseGranted
    end
end

return MonetizationService
