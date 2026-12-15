local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local WorldBuilder = require(script.Parent.WorldBuilder)
local NPCService = require(script.Parent.NPCService)
local EmergencyService = require(script.Parent.EmergencyService)
local MonetizationService = require(script.Parent.MonetizationService)
local WeaponService = require(script.Parent.WeaponService)
local PaletteService = require(script.Parent.PaletteService)

local world = WorldBuilder.Build()
local npcFolder = NPCService.Spawn(world)
EmergencyService.Init(npcFolder)
MonetizationService.Init()
PaletteService.Init()
WeaponService.Init()

local function moveTo(character, destination)
    local root = character:WaitForChild("HumanoidRootPart", 10)
    if root then root.CFrame = destination.CFrame + Vector3.new(0, 5, 0) end
end

world.BridgeGate.Touched:Connect(function(hit)
    local character = hit:FindFirstAncestorOfClass("Model")
    local player = character and Players:GetPlayerFromCharacter(character)
    if not player then return end
    local now = os.clock()
    if player:GetAttribute("BridgeCooldown") and now - player:GetAttribute("BridgeCooldown") < 2 then return end
    player:SetAttribute("BridgeCooldown", now)

    if not player:GetAttribute("FirstCrossingAwarded") then
        player:SetAttribute("FirstCrossingAwarded", true)
        MonetizationService.AwardBadge(player, "FirstCrossing")
        if not player:GetAttribute("FirstCombatAwarded") then
            MonetizationService.AwardBadge(player, "Peacekeeper")
        end
    end
    if Config.World.CityPlaceId > 0 then
        local TeleportService = game:GetService("TeleportService")
        local ok = pcall(function() TeleportService:TeleportAsync(Config.World.CityPlaceId, { player }) end)
        if not ok and character then moveTo(character, world.TownSpawn) end
    elseif character then
        moveTo(character, world.TownSpawn)
        if not player:GetAttribute("CityArrivalAwarded") then
            player:SetAttribute("CityArrivalAwarded", true)
            MonetizationService.AwardBadge(player, "CityArrival")
        end
    end
end)

local function bindPlayer(player)
    player.CharacterAdded:Connect(function(character)
        task.wait(0.25)
        moveTo(character, world.ArenaSpawn)
    end)
end
Players.PlayerAdded:Connect(bindPlayer)
for _, player in Players:GetPlayers() do bindPlayer(player) end
print("Violet District initialized.")
