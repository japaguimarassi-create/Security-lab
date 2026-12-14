local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Config)
local NeuralPolicy = require(Shared.NeuralPolicy)
local NPCService = {}
local random = Random.new()

local COLORS = {
    Citizen = Color3.fromRGB(70, 155, 230),
    Bandit = Color3.fromRGB(215, 75, 75),
    Police = Color3.fromRGB(65, 95, 190),
}

local function makeNPC(kind, position, parent)
    local model = Instance.new("Model")
    model.Name = kind
    model:SetAttribute("Archetype", kind)
    local root = Instance.new("Part")
    root.Name = "HumanoidRootPart"
    root.Shape = Enum.PartType.Ball
    root.Size = Vector3.new(4, 4, 4)
    root.Position = position
    root.Color = COLORS[kind]
    root.Material = Enum.Material.SmoothPlastic
    root.Anchored = true
    root.Parent = model
    local humanoid = Instance.new("Humanoid")
    humanoid.MaxHealth, humanoid.Health = 100, 100
    humanoid.WalkSpeed = kind == "Citizen" and 15 or 13
    humanoid.Parent = model
    model.PrimaryPart = root
    model.Parent = parent
    return model, humanoid, root
end

local function nearestPlayer(position, radius)
    local best, bestDistance
    for _, player in Players:GetPlayers() do
        local character = player.Character
        local root = character and character:FindFirstChild("HumanoidRootPart")
        local humanoid = character and character:FindFirstChildOfClass("Humanoid")
        if root and humanoid and humanoid.Health > 0 then
            local distance = (root.Position - position).Magnitude
            if distance <= radius and (not bestDistance or distance < bestDistance) then
                best, bestDistance = root, distance
            end
        end
    end
    return best, bestDistance
end

local function moveToward(root, destination, speed)
    local direction = destination - root.Position
    direction = Vector3.new(direction.X, 0, direction.Z)
    if direction.Magnitude > 0.1 then
        root.Position = root.Position + direction.Unit * math.min(speed, direction.Magnitude)
    end
end

local function buildObservation(kind, root, target, distance, humanoid)
    local offset = target.Position - root.Position
    local features = table.create(24, 0)
    features[1] = math.clamp(offset.X / 50, -1, 1)
    features[2] = math.clamp(offset.Z / 50, -1, 1)
    features[3] = math.clamp(distance / 100, 0, 1)
    features[4] = humanoid.Health / math.max(humanoid.MaxHealth, 1)
    features[5] = 1
    features[6] = 1
    features[13] = 1
    features[14] = kind == "Citizen" and 0 or 1
    local taskIndex = kind == "Citizen" and 2 or (kind == "Bandit" and 3 or 1)
    features[17 + taskIndex] = 1
    return features
end

local function fallbackAction(kind, distance)
    if kind == "Citizen" then return 2 end
    if distance < 13 then return 5 end
    return 1
end

local function runBrain(model, humanoid, root)
    task.spawn(function()
        while model.Parent and humanoid.Health > 0 do
            local target, distance = nearestPlayer(root.Position, Config.NPC.DetectionRadius)
            if target and distance then
                local kind = model:GetAttribute("Archetype")
                local features = buildObservation(kind, root, target, distance, humanoid)
                local ok, action = pcall(NeuralPolicy.Predict, features)
                if not ok or type(action) ~= "number" then
                    action = fallbackAction(kind, distance)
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
                    if kind ~= "Citizen" and distance < 13 then
                        local targetHumanoid = target.Parent:FindFirstChildOfClass("Humanoid")
                        if targetHumanoid then
                            targetHumanoid:TakeDamage(kind == "Bandit" and 5 or 3)
                        end
                    elseif distance > 13 then
                        moveToward(root, target.Position, 7)
                    end
                elseif action == 6 then
                    humanoid.Health = math.min(humanoid.MaxHealth, humanoid.Health + 2)
                end
            elseif model:GetAttribute("Archetype") ~= "Citizen" then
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
            runBrain(model, humanoid, root)
        end
    end
    group("Citizen", Config.NPC.Citizens, Config.World.TownOrigin, 130)
    group("Bandit", Config.NPC.Bandits, Config.World.ArenaOrigin, 100)
    group("Police", Config.NPC.Police, Config.World.TownOrigin, 90)
    return folder
end

return NPCService
