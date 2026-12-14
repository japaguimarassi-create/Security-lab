local Players = game:GetService("Players")
local player = Players.LocalPlayer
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
panel.Size = UDim2.fromOffset(260, 220)
panel.Position = UDim2.new(1, -276, 0, 72)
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

open.Activated:Connect(function() panel.Visible = not panel.Visible end)
effects.Activated:Connect(function()
    effectsEnabled = not effectsEnabled
    effects.Text = effectsEnabled and "Impact effects: ON" or "Impact effects: OFF"
end)
palette.Activated:Connect(function()
    colorIndex = colorIndex % #paletteNames + 1
    palette.Text = "Impact color: " .. paletteNames[colorIndex]
end)
-- Cosmetic preferences are local only. Paid entitlements must be verified server-side.
