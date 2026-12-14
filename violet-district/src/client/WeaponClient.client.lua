local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local player = Players.LocalPlayer
local mouse = player:GetMouse()
local remotes = ReplicatedStorage:WaitForChild("Remotes")
local weaponAction = remotes:WaitForChild("WeaponAction")
local bound = {}

local function bindTool(tool)
    if not tool:IsA("Tool") or bound[tool] then return end
    if not tool:GetAttribute("WeaponCategory") then return end
    bound[tool] = true
    tool.Activated:Connect(function()
        local aimPosition = mouse and mouse.Hit and mouse.Hit.Position or nil
        weaponAction:FireServer(tool.Name, aimPosition)
    end)
end

local function watch(container)
    for _, child in ipairs(container:GetChildren()) do bindTool(child) end
    container.ChildAdded:Connect(bindTool)
end

watch(player:WaitForChild("Backpack"))
if player.Character then watch(player.Character) end
player.CharacterAdded:Connect(watch)
