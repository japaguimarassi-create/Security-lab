local MarketplaceService = game:GetService("MarketplaceService")
local BadgeService = game:GetService("BadgeService")
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")

local Config = require(game:GetService("ReplicatedStorage").Shared.Config)
local MonetizationService = {}
local receipts = DataStoreService:GetDataStore("VioletDistrictReceipts_v1")

local productRewards = {}
for key, id in pairs(Config.Monetization.DeveloperProducts) do
    if id > 0 then productRewards[id] = key end
end

local function applyProduct(player, reward)
    if reward == "ExtraColorSlot" then
        player:SetAttribute("ExtraColorSlots", (player:GetAttribute("ExtraColorSlots") or 0) + 1)
    elseif reward == "PaletteExpansion" then
        player:SetAttribute("PaletteExpansions", (player:GetAttribute("PaletteExpansions") or 0) + 1)
    end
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
end

function MonetizationService.AwardBadge(player, badgeName)
    local badgeId = Config.Monetization.Badges[badgeName]
    if not badgeId or badgeId <= 0 then return false end
    local ok, awarded = pcall(BadgeService.AwardBadgeAsync, BadgeService, player.UserId, badgeId)
    return ok and awarded == true
end

function MonetizationService.Init()
    Players.PlayerAdded:Connect(loadPasses)
    for _, player in Players:GetPlayers() do task.spawn(loadPasses, player) end

    MarketplaceService.ProcessReceipt = function(receiptInfo)
        local reward = productRewards[receiptInfo.ProductId]
        if not reward then return Enum.ProductPurchaseDecision.NotProcessedYet end

        local player = Players:GetPlayerByUserId(receiptInfo.PlayerId)
        if not player then return Enum.ProductPurchaseDecision.NotProcessedYet end

        local key = tostring(receiptInfo.PurchaseId)
        local ok, alreadyProcessed = pcall(function()
            return receipts:UpdateAsync(key, function(previous)
                if previous then return previous end
                return { userId = receiptInfo.PlayerId, productId = receiptInfo.ProductId, processed = true }
            end)
        end)
        if not ok then return Enum.ProductPurchaseDecision.NotProcessedYet end

        if alreadyProcessed and alreadyProcessed.userId == receiptInfo.PlayerId then
            if not player:GetAttribute("Receipt_" .. key) then
                applyProduct(player, reward)
                player:SetAttribute("Receipt_" .. key, true)
            end
            return Enum.ProductPurchaseDecision.PurchaseGranted
        end

        return Enum.ProductPurchaseDecision.NotProcessedYet
    end
end

return MonetizationService
