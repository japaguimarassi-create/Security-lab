local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Config)
local NeuralPolicy = require(Shared.NeuralPolicy)
local AgentPolicies = require(Shared.AgentPolicies)
local SupervisorPolicy = require(Shared.SupervisorPolicy)
local NPCService = {}
local random = Random.new()

local COLORS = {
    Citizen = Color3.fromRGB(70, 155, 230),
    Bandit = Color3.fromRGB(215, 75, 75),
    Police = Color3.fromRGB(65, 95, 190),
}

local function clamp(value, minimum, maximum)
    return math.max(minimum, math.min(maximum, value))
end

local function makeNPC(kind, position, parent)
    local model = Instance.new("Model")
    model.Name = kind
    model:SetAttribute("Archetype", kind)

    local root = Instance.new("Part")
    root.Name = "HumanoidRootPart"
    root.Size = Vector3.new(2, 2, 1)
    root.Position = position
    root.Transparency = 1
    root.Anchored = true
    root.CanCollide = false
    root.CanTouch = false
    root.CanQuery = false
    root.Parent = model
    model.PrimaryPart = root

    local palette = {
        Citizen = { Shirt = Color3.fromRGB(70, 155, 230), Pants = Color3.fromRGB(42, 55, 78) },
        Bandit = { Shirt = Color3.fromRGB(175, 58, 70), Pants = Color3.fromRGB(55, 42, 55) },
        Police = { Shirt = Color3.fromRGB(65, 95, 190), Pants = Color3.fromRGB(30, 42, 72) },
    }
    local outfit = palette[kind] or palette.Citizen
    local skin = Color3.fromRGB(220, 183, 151)

    local function bodyPart(name, size, offset, color)
        local part = Instance.new("Part")
        part.Name = name
        part.Size = size
        part.CFrame = root.CFrame * CFrame.new(offset)
        part.Color = color
        part.Material = Enum.Material.SmoothPlastic
        part.Anchored = false
        part.CanCollide = false
        part.CanTouch = false
        part.CanQuery = false
        part.Massless = true
        part.TopSurface = Enum.SurfaceType.Smooth
        part.BottomSurface = Enum.SurfaceType.Smooth
        part.Parent = model

        local weld = Instance.new("WeldConstraint")
        weld.Part0 = root
        weld.Part1 = part
        weld.Parent = part
        return part
    end

    bodyPart("Torso", Vector3.new(2, 2, 1), Vector3.new(0, 0, 0), outfit.Shirt)
    bodyPart("Head", Vector3.new(1.25, 1.25, 1.25), Vector3.new(0, 1.65, 0), skin)
    bodyPart("LeftArm", Vector3.new(0.8, 2, 0.8), Vector3.new(-1.4, 0, 0), outfit.Shirt)
    bodyPart("RightArm", Vector3.new(0.8, 2, 0.8), Vector3.new(1.4, 0, 0), outfit.Shirt)
    bodyPart("LeftLeg", Vector3.new(0.9, 2, 0.9), Vector3.new(-0.5, -2, 0), outfit.Pants)
    bodyPart("RightLeg", Vector3.new(0.9, 2, 0.9), Vector3.new(0.5, -2, 0), outfit.Pants)

    local humanoid = Instance.new("Humanoid")
    humanoid.MaxHealth, humanoid.Health = 100, 100
    humanoid.WalkSpeed = kind == "Citizen" and 15 or 13
    humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
    humanoid.NameDisplayDistance = 0
    humanoid.HealthDisplayDistance = 0
    humanoid.BreakJointsOnDeath = false
    humanoid.RequiresNeck = false
    humanoid.Parent = model

    model.Parent = parent
    return model, humanoid, root
end

local function nearestPlayer(position, radius)
    local bestRoot, bestHumanoid, bestDistance
    for _, player in ipairs(Players:GetPlayers()) do
        local character = player.Character
        local root = character and character:FindFirstChild("HumanoidRootPart")
        local humanoid = character and character:FindFirstChildOfClass("Humanoid")
        if root and humanoid and humanoid.Health > 0 then
            local distance = (root.Position - position).Magnitude
            if distance <= radius and (not bestDistance or distance < bestDistance) then
                bestRoot, bestHumanoid, bestDistance = root, humanoid, distance
            end
        end
    end
    return bestRoot, bestHumanoid, bestDistance
end

local function nearestNPC(position, folder, archetype, excludedModel, radius)
    local bestRoot, bestHumanoid, bestDistance
    for _, model in ipairs(folder:GetChildren()) do
        if model ~= excludedModel and model:GetAttribute("Archetype") == archetype then
            local root = model:FindFirstChild("HumanoidRootPart")
            local humanoid = model:FindFirstChildOfClass("Humanoid")
            if root and humanoid and humanoid.Health > 0 then
                local distance = (root.Position - position).Magnitude
                if distance <= radius and (not bestDistance or distance < bestDistance) then
                    bestRoot, bestHumanoid, bestDistance = root, humanoid, distance
                end
            end
        end
    end
    return bestRoot, bestHumanoid, bestDistance
end

local function findTarget(kind, model, root, folder)
    local radius = Config.NPC.DetectionRadius
    if kind == "Citizen" or kind == "Police" then
        return nearestNPC(root.Position, folder, "Bandit", model, radius)
    end

    local targetRoot, targetHumanoid, targetDistance = nearestPlayer(root.Position, radius)
    local policeRoot, policeHumanoid, policeDistance = nearestNPC(root.Position, folder, "Police", model, radius)
    if policeDistance and (not targetDistance or policeDistance < targetDistance) then
        targetRoot, targetHumanoid, targetDistance = policeRoot, policeHumanoid, policeDistance
    end

    local citizenRoot, citizenHumanoid, citizenDistance = nearestNPC(root.Position, folder, "Citizen", model, radius)
    if citizenDistance and (not targetDistance or citizenDistance < targetDistance) then
        targetRoot, targetHumanoid, targetDistance = citizenRoot, citizenHumanoid, citizenDistance
    end

    return targetRoot, targetHumanoid, targetDistance
end

local function moveToward(root, destination, speed)
    local direction = destination - root.Position
    direction = Vector3.new(direction.X, 0, direction.Z)
    if direction.Magnitude > 0.1 then
        root.Position = root.Position + direction.Unit * math.min(speed, direction.Magnitude)
    end
end

local function buildObservation(kind, root, target, distance, humanoid, folder)
    local offset = target.Position - root.Position
    local planar = Vector3.new(offset.X, 0, offset.Z)
    local forward = planar.Magnitude > 0.1 and planar.Unit or Vector3.zero
    local left = Vector3.new(-forward.Z, 0, forward.X)
    local params = RaycastParams.new()
    params.FilterType = Enum.RaycastFilterType.Exclude
    params.FilterDescendantsInstances = { root.Parent, target.Parent }

    local function risk(direction)
        if direction.Magnitude <= 0.1 then
            return 0
        end
        local hit = workspace:Raycast(root.Position + Vector3.new(0, 1, 0), direction.Unit * 20, params)
        return hit and clamp(1 - hit.Distance / 20, 0, 1) or 0
    end

    local forwardRisk = risk(forward)
    local backRisk = risk(-forward)
    local leftRisk = risk(left)
    local rightRisk = risk(-left)
    local velocity = target.AssemblyLinearVelocity
    local targetHealth = target.Parent:FindFirstChildOfClass("Humanoid")
    local features = table.create(24, 0)
    features[1] = clamp(offset.X / 50, -1, 1)
    features[2] = clamp(offset.Z / 50, -1, 1)
    features[3] = clamp(distance / 100, 0, 1)
    features[4] = humanoid.Health / math.max(humanoid.MaxHealth, 1)
    features[5] = 1
    features[6] = targetHealth and targetHealth.Health / math.max(targetHealth.MaxHealth, 1) or 1
    features[7] = clamp(velocity.X / 4, -1, 1)
    features[8] = clamp(velocity.Z / 4, -1, 1)
    features[9] = forwardRisk
    features[10] = backRisk
    features[11] = leftRisk
    features[12] = rightRisk
    features[13] = forwardRisk < 0.8 and 1 or 0
    features[14] = kind == "Citizen" and 0 or 1
    local civilianRoot = nearestNPC(root.Position, folder, "Citizen", root.Parent, 120)
    if civilianRoot then
        local civilianOffset = civilianRoot.Position - root.Position
        features[15] = 1
        features[16] = clamp(civilianOffset.X / 50, -1, 1)
        features[17] = clamp(civilianOffset.Z / 50, -1, 1)
    end
    local taskIndex = kind == "Citizen" and 1 or (kind == "Bandit" and 2 or 0)
    features[18 + taskIndex] = 1
    return features
end

local function fallbackAction(kind, distance)
    if kind == "Citizen" then
        return 2
    end
    if distance < 13 then
        return 5
    end
    return 1
end

local function averageHealth(models)
    if #models == 0 then
        return 0
    end
    local total = 0
    for _, entry in ipairs(models) do
        total += entry.Health
    end
    return total / #models
end

local function groupingScore(models)
    if #models < 2 then
        return 0
    end
    local grouped = 0
    for index, entry in ipairs(models) do
        for otherIndex, other in ipairs(models) do
            if index ~= otherIndex and (entry.Position - other.Position).Magnitude <= 55 then
                grouped += 1
                break
            end
        end
    end
    return grouped / #models
end

local function buildSupervisorObservation(folder)
    local town = Config.World.TownOrigin
    local arena = Config.World.ArenaOrigin
    local bridge = (town + arena) / 2
    local citizens, bandits, police = {}, {}, {}
    local players = {}
    local playerInTown, playerInArena = 0, 0

    for _, player in ipairs(Players:GetPlayers()) do
        local character = player.Character
        local root = character and character:FindFirstChild("HumanoidRootPart")
        local humanoid = character and character:FindFirstChildOfClass("Humanoid")
        if root and humanoid and humanoid.Health > 0 then
            table.insert(players, root.Position)
            if (root.Position - town).Magnitude <= 260 then
                playerInTown = 1
            end
            if (root.Position - arena).Magnitude <= 220 then
                playerInArena = 1
            end
        end
    end

    for _, model in ipairs(folder:GetChildren()) do
        local kind = model:GetAttribute("Archetype")
        local root = model:FindFirstChild("HumanoidRootPart")
        local humanoid = model:FindFirstChildOfClass("Humanoid")
        if root and humanoid and humanoid.Health > 0 then
            local entry = {
                Position = root.Position,
                Health = humanoid.Health / math.max(humanoid.MaxHealth, 1),
            }
            if kind == "Citizen" then
                table.insert(citizens, entry)
            elseif kind == "Bandit" then
                table.insert(bandits, entry)
            elseif kind == "Police" then
                table.insert(police, entry)
            end
        end
    end

    local banditsInTown, banditsNearPlayers = 0, 0
    local policeNearTown, policeNearThreat = 0, 0
    local citizensNearThreat, recentAttack = 0, 0
    local banditsNearBridge = 0
    local nearestBanditToTown = math.huge
    local civilianDistanceTotal = 0

    for _, bandit in ipairs(bandits) do
        local townDistance = (bandit.Position - town).Magnitude
        nearestBanditToTown = math.min(nearestBanditToTown, townDistance)
        if townDistance <= 200 then
            banditsInTown += 1
        end
        if (bandit.Position - bridge).Magnitude <= 75 then
            banditsNearBridge += 1
        end
        for _, playerPosition in ipairs(players) do
            if (bandit.Position - playerPosition).Magnitude <= 70 then
                banditsNearPlayers += 1
                break
            end
        end
    end

    for _, officer in ipairs(police) do
        if (officer.Position - town).Magnitude <= 180 then
            policeNearTown += 1
        end
        for _, bandit in ipairs(bandits) do
            if (officer.Position - bandit.Position).Magnitude <= 75 then
                policeNearThreat += 1
                break
            end
        end
    end

    for _, citizen in ipairs(citizens) do
        civilianDistanceTotal += (citizen.Position - town).Magnitude
        local nearestThreat = math.huge
        for _, bandit in ipairs(bandits) do
            nearestThreat = math.min(nearestThreat, (citizen.Position - bandit.Position).Magnitude)
        end
        if nearestThreat <= 55 then
            citizensNearThreat += 1
        end
        if nearestThreat <= 28 then
            recentAttack = 1
        end
    end

    local citizenCount = #citizens
    local banditCount = #bandits
    local policeCount = #police
    local banditPopulation = banditCount / math.max(Config.NPC.Bandits, 1)
    local policePopulation = policeCount / math.max(Config.NPC.Police, 1)
    local civilianPopulation = citizenCount / math.max(Config.NPC.Citizens, 1)
    local banditsTownRatio = banditsInTown / math.max(banditCount, 1)
    local banditsPlayerRatio = banditsNearPlayers / math.max(banditCount, 1)
    local policeTownRatio = policeNearTown / math.max(policeCount, 1)
    local policeThreatRatio = policeNearThreat / math.max(policeCount, 1)
    local exposure = citizensNearThreat / math.max(citizenCount, 1)
    local threat = clamp(banditsTownRatio * 0.45 + banditsPlayerRatio * 0.35 + recentAttack * 0.2, 0, 1)
    local bridgeSecurity = clamp(1 - banditsNearBridge / math.max(banditCount, 1), 0, 1)
    local townSecurity = clamp(0.5 + policeTownRatio * 0.5 - banditsTownRatio * 0.55, 0, 1)
    local threatDistance = banditCount > 0 and clamp(nearestBanditToTown / 250, 0, 1) or 1
    local activeIncidents = clamp(banditsTownRatio * 0.6 + banditsPlayerRatio * 0.4, 0, 1)
    local eventPressure = math.max(threat, exposure, recentAttack)
    local civilianSpread = citizenCount > 0 and clamp(civilianDistanceTotal / citizenCount / 220, 0, 1) or 0

    return {
        threat,
        clamp(exposure, 0, 1),
        clamp(banditsTownRatio, 0, 1),
        clamp(banditsPlayerRatio, 0, 1),
        clamp(policeTownRatio, 0, 1),
        clamp(policeThreatRatio, 0, 1),
        clamp(civilianPopulation, 0, 1),
        clamp(banditPopulation, 0, 1),
        clamp(policePopulation, 0, 1),
        averageHealth(citizens),
        averageHealth(bandits),
        averageHealth(police),
        playerInTown,
        playerInArena,
        clamp(1 - banditsTownRatio, 0, 1),
        bridgeSecurity,
        activeIncidents,
        recentAttack,
        groupingScore(bandits),
        groupingScore(police),
        civilianSpread,
        townSecurity,
        threatDistance,
        eventPressure,
    }
end

local function runSupervisor(folder)
    task.spawn(function()
        local interval = Config.NPC.SupervisorInterval or 3
        while folder.Parent do
            local features = buildSupervisorObservation(folder)
            local ok, action = pcall(SupervisorPolicy.Predict, features)
            if not ok or type(action) ~= "number" then
                action = 1
            end
            local strategy = SupervisorPolicy.Actions[action] or "PATROL"
            folder:SetAttribute("GlobalStrategy", strategy)
            folder:SetAttribute("GlobalStrategyId", action)
            task.wait(interval)
        end
    end)
end

local function runBrain(model, humanoid, root, folder)
    task.spawn(function()
        while model.Parent and humanoid.Health > 0 do
            if model:GetAttribute("EmergencyBusy") or model:GetAttribute("EmergencyState") == "WAITING_FOR_HELP" then
                task.wait(0.2)
                continue
            end
            local kind = model:GetAttribute("Archetype")
            local target, targetHumanoid, distance = findTarget(kind, model, root, folder)
            local strategy = folder:GetAttribute("GlobalStrategy") or "PATROL"

            if target and distance then
                local features = buildObservation(kind, root, target, distance, humanoid, folder)
                local ok, action = pcall(AgentPolicies.Predict, kind, features)
                if not ok or type(action) ~= "number" then
                    local fallbackOk, fallback = pcall(NeuralPolicy.Predict, features)
                    action = fallbackOk and fallback or fallbackAction(kind, distance)
                end

                if kind == "Citizen" and (strategy == "EVACUATE" or strategy == "PROTECT") then
                    action = 2
                elseif kind == "Police" and (strategy == "INTERCEPT" or strategy == "PROTECT") then
                    action = distance < 13 and 5 or 1
                elseif kind == "Bandit" and strategy == "BANDIT_PRESSURE" then
                    action = distance < 13 and 5 or 1
                elseif kind == "Police" and strategy == "REGROUP" then
                    action = 6
                end

                if kind == "Citizen" and action == 5 then
                    action = 2
                end

                local offset = target.Position - root.Position
                local direction = Vector3.new(offset.X, 0, offset.Z)
                local forward = direction.Magnitude > 0.1 and direction.Unit or Vector3.zero
                local left = Vector3.new(-forward.Z, 0, forward.X)
                local right = -left

                if action == 1 then
                    moveToward(root, target.Position, kind == "Police" and 8 or 10)
                elseif action == 2 then
                    moveToward(root, root.Position - forward * 45, 12)
                elseif action == 3 then
                    moveToward(root, root.Position + left * 30, 8)
                elseif action == 4 then
                    moveToward(root, root.Position + right * 30, 8)
                elseif action == 5 then
                    if kind ~= "Citizen" and targetHumanoid and distance < 13 then
                        targetHumanoid:TakeDamage(kind == "Bandit" and 5 or 3)
                    elseif distance > 13 then
                        moveToward(root, target.Position, 7)
                    end
                elseif action == 6 then
                    humanoid.Health = math.min(humanoid.MaxHealth, humanoid.Health + 2)
                end
            elseif kind == "Citizen" then
                if strategy == "EVACUATE" then
                    moveToward(root, Config.World.TownOrigin + Vector3.new(random:NextNumber(-90, 90), 0, 140), 6)
                end
            elseif kind == "Police" and strategy == "REGROUP" then
                moveToward(root, Config.World.TownOrigin, 7)
            else
                moveToward(root, root.Position + Vector3.new(random:NextNumber(-18, 18), 0, random:NextNumber(-18, 18)), 5)
            end
            task.wait(Config.NPC.DecisionInterval)
        end
    end)
end

function NPCService.Spawn(world)
    local folder = Instance.new("Folder")
    folder.Name = "NPCs"
    folder.Parent = world.Root

    local function group(kind, count, origin, spread)
        for _ = 1, count do
            local offset = Vector3.new(random:NextNumber(-spread, spread), 5, random:NextNumber(-spread, spread))
            local model, humanoid, root = makeNPC(kind, origin + offset, folder)
            runBrain(model, humanoid, root, folder)
        end
    end

    group("Citizen", Config.NPC.Citizens, Config.World.TownOrigin, 130)
    group("Bandit", Config.NPC.Bandits, Config.World.ArenaOrigin, 100)
    group("Police", Config.NPC.Police, Config.World.TownOrigin, 90)
    runSupervisor(folder)
    return folder
end

return NPCService
