local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Debris = game:GetService("Debris")
local Config = require(ReplicatedStorage.Shared.Config)
local MonetizationService = require(script.Parent.MonetizationService)
local WeaponService = {}
local cooldowns = {}

local CATEGORY_PROFILES = {
    Melee = { Damage = 20, Range = 10, Cooldown = 0.48, Color = Color3.fromRGB(165, 95, 235) },
    Firearms = { Damage = 14, Range = 180, Cooldown = 0.32, Color = Color3.fromRGB(235, 115, 95) },
    Medicine = { Damage = 0, Range = 22, Cooldown = 2.2, Color = Color3.fromRGB(75, 205, 175) },
}

local SPECIAL_DAMAGE = {
    EnergySword = 34,
    KineticHammer = 30,
    PlasmaBlade = 29,
    ShockGlove = 13,
    PrecisionPulse = 36,
    EnergyScattergun = 24,
    WaveLauncher = 25,
    OrbLauncher = 31,
}

local MEDICAL_EFFECTS = {
    Defibrillator = { Heal = 65 },
    SleepSerum = { Slow = true },
    Adrenaline = { Heal = 10, Speed = 8, Duration = 7 },
    MedicalKit = { Heal = 55 },
    Bandage = { Heal = 25 },
    Antidote = { Heal = 35 },
    Stimulant = { Heal = 16, Speed = 4, Duration = 6 },
    CalmingFoam = { Heal = 30 },
    MedicalBarrier = { Barrier = true, Duration = 7 },
    RecoveryInjection = { Heal = 75 },
}

local function getNpcFolder()
    local world = workspace:FindFirstChild("VioletDistrictWorld")
    return world and world:FindFirstChild("NPCs")
end

local function createImpact(position, player)
    if player:GetAttribute("ImpactEffectsEnabled") == false then return end
    local effect = Instance.new("Part")
    effect.Name = "VioletImpact"
    effect.Shape = Enum.PartType.Ball
    effect.Size = Vector3.new(1.4, 1.4, 1.4)
    effect.Anchored = true
    effect.CanCollide = false
    effect.CanQuery = false
    effect.Material = Enum.Material.Neon
    effect.Color = player:GetAttribute("ImpactColor") or Config.Visuals.DefaultImpactColor
    effect.Position = position
    effect.Parent = workspace
    Debris:AddItem(effect, Config.Visuals.ImpactLifetime)
end

local function createTool(name, category)
    local profile = CATEGORY_PROFILES[category]
    local tool = Instance.new("Tool")
    tool.Name = name
    tool.RequiresHandle = true
    tool.CanBeDropped = false
    tool.ToolTip = category .. " • " .. name
    tool:SetAttribute("WeaponCategory", category)
    tool:SetAttribute("Damage", SPECIAL_DAMAGE[name] or profile.Damage)
    tool:SetAttribute("Range", profile.Range)
    tool:SetAttribute("Cooldown", profile.Cooldown)
    local handle = Instance.new("Part")
    handle.Name = "Handle"
    handle.Size = category == "Melee" and Vector3.new(0.55, 0.55, 3.2) or Vector3.new(0.65, 0.65, 1.6)
    handle.Color = profile.Color
    handle.Material = Enum.Material.Neon
    handle.CanCollide = false
    handle.Massless = true
    handle.Parent = tool
    return tool
end

local function grantLoadout(player)
    local backpack = player:WaitForChild("Backpack", 10)
    if not backpack then return end
    local present = {}
    for _, container in ipairs({ backpack, player.Character }) do
        if container then
            for _, item in ipairs(container:GetChildren()) do
                if item:IsA("Tool") then present[item.Name] = true end
            end
        end
    end
    for category, names in pairs(Config.Weapons) do
        for _, name in ipairs(names) do
            if not present[name] then
                createTool(name, category).Parent = backpack
            end
        end
    end
end

local function raycastTarget(player, origin, direction, range)
    local params = RaycastParams.new()
    params.FilterType = Enum.RaycastFilterType.Exclude
    params.FilterDescendantsInstances = { player.Character }
    params.IgnoreWater = true
    local result = workspace:Raycast(origin, direction * range, params)
    local npcFolder = getNpcFolder()
    if not result or not npcFolder then return nil, result end
    local model = result.Instance:FindFirstAncestorOfClass("Model")
    if not model or not model:IsDescendantOf(npcFolder) then return nil, result end
    local humanoid = model:FindFirstChildOfClass("Humanoid")
    local root = model:FindFirstChild("HumanoidRootPart")
    if not humanoid or humanoid.Health <= 0 or not root then return nil, result end
    return { Model = model, Humanoid = humanoid, Root = root }, result
end

local function damageNpc(player, target, damage, position)
    if not target or target.Humanoid.Health <= 0 then return false end
    target.Humanoid:TakeDamage(damage)
    createImpact(position or target.Root.Position, player)
    if not player:GetAttribute("FirstCombatAwarded") then
        player:SetAttribute("FirstCombatAwarded", true)
        MonetizationService.AwardBadge(player, "FirstCombat")
    end
    if target.Humanoid.Health <= 0 and target.Model:GetAttribute("Archetype") == "Bandit" then
        MonetizationService.AwardBadge(player, "GangHunter")
        if not player:GetAttribute("CivilianProtectorAwarded") then
            local npcFolder = getNpcFolder()
            if npcFolder then
                for _, model in ipairs(npcFolder:GetChildren()) do
                    local citizenRoot = model:FindFirstChild("HumanoidRootPart")
                    if model:GetAttribute("Archetype") == "Citizen" and citizenRoot and (citizenRoot.Position - target.Root.Position).Magnitude <= 45 then
                        player:SetAttribute("CivilianProtectorAwarded", true)
                        MonetizationService.AwardBadge(player, "CivilianProtector")
                        break
                    end
                end
            end
        end
    end
    return true
end

local function targetDirection(root, aimPosition)
    if typeof(aimPosition) == "Vector3" then
        local offset = aimPosition - root.Position
        if offset.Magnitude > 0.1 then return offset.Unit end
    end
    return root.CFrame.LookVector
end

local function useMedicine(player, tool, aimPosition, root, humanoid)
    local effect = MEDICAL_EFFECTS[tool.Name]
    if not effect then return end
    if effect.Slow then
        local direction = targetDirection(root, aimPosition)
        local target = raycastTarget(player, root.Position, direction, tool:GetAttribute("Range"))
        if target then
            local targetHumanoid = target.Humanoid
            local originalSpeed = targetHumanoid.WalkSpeed
            targetHumanoid.WalkSpeed = math.max(5, originalSpeed * 0.45)
            task.delay(5, function()
                if targetHumanoid.Parent then targetHumanoid.WalkSpeed = originalSpeed end
            end)
            createImpact(target.Root.Position, player)
        end
        return
    end
    local previousHealth = humanoid.Health
    if effect.Heal then
        humanoid.Health = math.min(humanoid.MaxHealth, humanoid.Health + effect.Heal)
    end
    if previousHealth <= 20 and humanoid.Health >= 40 and not player:GetAttribute("SurvivorAwarded") then
        player:SetAttribute("SurvivorAwarded", true)
        MonetizationService.AwardBadge(player, "Survivor")
    end
    if effect.Speed then
        local originalSpeed = humanoid.WalkSpeed
        humanoid.WalkSpeed = originalSpeed + effect.Speed
        task.delay(effect.Duration or 6, function()
            if humanoid.Parent then humanoid.WalkSpeed = originalSpeed end
        end)
    end
    if effect.Barrier then
        local barrier = Instance.new("ForceField")
        barrier.Visible = false
        barrier.Parent = player.Character
        Debris:AddItem(barrier, effect.Duration or 7)
    end
    createImpact(root.Position, player)
end

local function handleAction(player, toolName, aimPosition)
    if type(toolName) ~= "string" or #toolName > 48 then return end
    local character = player.Character
    if not character then return end
    local humanoid = character:FindFirstChildOfClass("Humanoid")
    local root = character:FindFirstChild("HumanoidRootPart")
    local tool = character:FindFirstChild(toolName)
    if not humanoid or humanoid.Health <= 0 or not root or not tool or not tool:IsA("Tool") then return end
    local category = tool:GetAttribute("WeaponCategory")
    local profile = CATEGORY_PROFILES[category]
    if not profile then return end
    cooldowns[player] = cooldowns[player] or {}
    local now = os.clock()
    if now - (cooldowns[player][toolName] or 0) < tool:GetAttribute("Cooldown") then return end
    cooldowns[player][toolName] = now
    player:SetAttribute("UsedWeaponCategory_" .. category, true)
    if player:GetAttribute("UsedWeaponCategory_Melee") and player:GetAttribute("UsedWeaponCategory_Firearms") and player:GetAttribute("UsedWeaponCategory_Medicine") and not player:GetAttribute("SimulationMasterAwarded") then
        player:SetAttribute("SimulationMasterAwarded", true)
        MonetizationService.AwardBadge(player, "SimulationMaster")
    end
    if category == "Medicine" then
        useMedicine(player, tool, aimPosition, root, humanoid)
        return
    end
    local direction = targetDirection(root, aimPosition)
    local range = tool:GetAttribute("Range")
    local target, result = raycastTarget(player, root.Position, direction, range)
    if target then
        damageNpc(player, target, tool:GetAttribute("Damage"), result.Position)
    end
    if category == "Firearms" and (toolName == "WaveLauncher" or toolName == "OrbLauncher") then
        local impactPosition = result and result.Position or root.Position + direction * range
        local radius = toolName == "WaveLauncher" and 18 or 13
        local npcFolder = getNpcFolder()
        if npcFolder then
            for _, model in ipairs(npcFolder:GetChildren()) do
                local npcRoot = model:FindFirstChild("HumanoidRootPart")
                local npcHumanoid = model:FindFirstChildOfClass("Humanoid")
                if npcRoot and npcHumanoid and npcHumanoid.Health > 0 and (npcRoot.Position - impactPosition).Magnitude <= radius then
                    damageNpc(player, { Model = model, Root = npcRoot, Humanoid = npcHumanoid }, tool:GetAttribute("Damage") * 0.65, impactPosition)
                end
            end
        end
    end
end

function WeaponService.Init()
    local remotes = ReplicatedStorage:FindFirstChild("Remotes") or Instance.new("Folder")
    remotes.Name = "Remotes"
    remotes.Parent = ReplicatedStorage
    local action = remotes:FindFirstChild("WeaponAction") or Instance.new("RemoteEvent")
    action.Name = "WeaponAction"
    action.Parent = remotes
    action.OnServerEvent:Connect(handleAction)
    local effects = remotes:FindFirstChild("SetImpactEffects") or Instance.new("RemoteEvent")
    effects.Name = "SetImpactEffects"
    effects.Parent = remotes
    effects.OnServerEvent:Connect(function(player, enabled)
        if type(enabled) == "boolean" then
            player:SetAttribute("ImpactEffectsEnabled", enabled)
        end
    end)
    Players.PlayerAdded:Connect(function(player)
        player.CharacterAdded:Connect(function()
            task.delay(0.35, grantLoadout, player)
        end)
        task.spawn(grantLoadout, player)
    end)
    Players.PlayerRemoving:Connect(function(player)
        cooldowns[player] = nil
    end)
    for _, player in ipairs(Players:GetPlayers()) do
        task.spawn(grantLoadout, player)
        player.CharacterAdded:Connect(function()
            task.delay(0.35, grantLoadout, player)
        end)
    end
end

return WeaponService
