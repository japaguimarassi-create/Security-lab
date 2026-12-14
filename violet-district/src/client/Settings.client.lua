local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local MarketplaceService = game:GetService("MarketplaceService")
local player = Players.LocalPlayer
local Config = require(ReplicatedStorage.Shared.Config)
local remotes = ReplicatedStorage:WaitForChild("Remotes")
local selectPalette = remotes:WaitForChild("SelectPalette")
local setImpactEffects = remotes:WaitForChild("SetImpactEffects")
local gui = Instance.new("ScreenGui")
gui.Name = "VioletDistrictSettings"
gui.ResetOnSpawn = false
gui.Parent = player:WaitForChild("PlayerGui")

local open = Instance.new("TextButton")
open.Name = "OpenSettings"
open.Size = UDim2.fromOffset(48, 48)
open.Position = UDim2.new(1, -60, 0, 16)
open.Text = "⚙"
open.TextScaled = true
open.BackgroundColor3 = Color3.fromRGB(45, 35, 60)
open.TextColor3 = Color3.new(1, 1, 1)
open.Parent = gui

local panel = Instance.new("Frame")
panel.Name = "SettingsPanel"
panel.Size = UDim2.fromOffset(280, 300)
panel.Position = UDim2.new(1, -296, 0, 72)
panel.BackgroundColor3 = Color3.fromRGB(28, 25, 35)
panel.Visible = false
panel.Parent = gui

local title = Instance.new("TextLabel")
title.Size = UDim2.new(1, -16, 0, 34)
title.Position = UDim2.fromOffset(8, 5)
title.BackgroundTransparency = 1
title.Text = "Violet District"
title.TextColor3 = Color3.new(1, 1, 1)
title.TextScaled = true
title.Parent = panel

local effects = Instance.new("TextButton")
effects.Size = UDim2.new(1, -16, 0, 38)
effects.Position = UDim2.fromOffset(8, 48)
effects.Text = "Impact effects: ON"
effects.Parent = panel

local paletteNames = { "Violet", "Crimson", "Azure", "Emerald", "Gold", "Cyan", "Rose" }
local colorIndex, effectsEnabled = 1, true
local palette = Instance.new("TextButton")
palette.Size = UDim2.new(1, -16, 0, 38)
palette.Position = UDim2.fromOffset(8, 94)
palette.Text = "Impact color: Violet"
palette.Parent = panel

local unlock = Instance.new("TextButton")
unlock.Size = UDim2.new(1, -16, 0, 38)
unlock.Position = UDim2.fromOffset(8, 140)
unlock.Text = "Unlock Color Studio"
unlock.Parent = panel

local expansion = Instance.new("TextButton")
expansion.Size = UDim2.new(1, -16, 0, 38)
expansion.Position = UDim2.fromOffset(8, 186)
expansion.Text = "Palette expansion"
expansion.Parent = panel

local status = Instance.new("TextLabel")
status.Size = UDim2.new(1, -16, 0, 34)
status.Position = UDim2.fromOffset(8, 232)
status.BackgroundTransparency = 1
status.Text = "Select an impact palette"
status.TextColor3 = Color3.fromRGB(205, 195, 220)
status.TextScaled = true
status.Parent = panel

open.Activated:Connect(function()
    panel.Visible = not panel.Visible
end)

effects.Activated:Connect(function()
    effectsEnabled = not effectsEnabled
    effects.Text = effectsEnabled and "Impact effects: ON" or "Impact effects: OFF"
    setImpactEffects:FireServer(effectsEnabled)
end)

palette.Activated:Connect(function()
    colorIndex = colorIndex % #paletteNames + 1
    local name = paletteNames[colorIndex]
    local ok, allowed = pcall(function()
        return selectPalette:InvokeServer(name)
    end)
    if ok and allowed == true then
        palette.Text = "Impact color: " .. name
        status.Text = "Palette selected"
    else
        palette.Text = "Locked: " .. name
        status.Text = "Color Studio or palette expansion required"
    end
end)

unlock.Activated:Connect(function()
    local passId = Config.Monetization.GamePasses.ColorStudio
    if passId > 0 then
        MarketplaceService:PromptGamePassPurchase(player, passId)
    else
        status.Text = "Color Studio ID not configured"
    end
end)

expansion.Activated:Connect(function()
    local productId = Config.Monetization.DeveloperProducts.PaletteExpansion
    if productId > 0 then
        MarketplaceService:PromptProductPurchase(player, productId)
    else
        status.Text = "Palette product ID not configured"
    end
end)

MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(purchasingPlayer, passId, purchased)
    if purchasingPlayer == player and purchased and passId == Config.Monetization.GamePasses.ColorStudio then
        status.Text = "Color Studio unlocked"
    end
end)
