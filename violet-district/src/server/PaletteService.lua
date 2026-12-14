local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local MonetizationService = require(script.Parent.MonetizationService)
local PaletteService = {}

function PaletteService.Init()
    local remotes = ReplicatedStorage:FindFirstChild("Remotes") or Instance.new("Folder")
    remotes.Name = "Remotes"
    remotes.Parent = ReplicatedStorage
    local selectPalette = remotes:FindFirstChild("SelectPalette") or Instance.new("RemoteFunction")
    selectPalette.Name = "SelectPalette"
    selectPalette.Parent = remotes
    selectPalette.OnServerInvoke = function(player, paletteName)
        if type(paletteName) ~= "string" or not Config.Palettes[paletteName] then
            return false, "invalid"
        end
        if not MonetizationService.CanAccessPalette(player, paletteName) then
            return false, "locked"
        end
        player:SetAttribute("ImpactPalette", paletteName)
        player:SetAttribute("ImpactColor", Config.Palettes[paletteName])
        return true, paletteName
    end
    local function initialize(player)
        if not player:GetAttribute("ImpactPalette") then
            player:SetAttribute("ImpactPalette", "Violet")
            player:SetAttribute("ImpactColor", Config.Palettes.Violet)
        end
    end
    Players.PlayerAdded:Connect(initialize)
    for _, player in ipairs(Players:GetPlayers()) do initialize(player) end
end

return PaletteService
