local Players = game:GetService("Players")
local Config = require(game:GetService("ReplicatedStorage").Shared.Config)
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
            local d = (root.Position - position).Magnitude
            if d <= radius and (not bestDistance or d < bestDistance) then best, bestDistance = root, d end
        end
    end
    return best, bestDistance
end

local function moveToward(root, destination, speed)
    local direction = destination - root.Position
    if direction.Magnitude > 0.1 then
        root.Position = root.Position + direction.Unit * math.min(speed, direction.Magnitude)
    end
end

local function runBrain(model, humanoid, root)
    task.spawn(function()
        while model.Parent and humanoid.Health > 0 do
            local target, distance = nearestPlayer(root.Position, Config.NPC.DetectionRadius)
            if target then
                local kind = model:GetAttribute("Archetype")
                if kind == "Citizen" then
                    if random:NextNumber() <= Config.NPC.CitizenFleeChance then
                        local direction = root.Position - target.Position
                        if direction.Magnitude > 0 then moveToward(root, root.Position + direction.Unit * 45, 12) end
                    end
                elseif kind == "Bandit" then
                    if distance and distance < 28 and random:NextNumber() <= Config.NPC.BanditAggressionChance then
                        moveToward(root, target.Position, 10)
                    else
                        moveToward(root, root.Position + Vector3.new(random:NextNumber(-18, 18), 0, random:NextNumber(-18, 18)), 5)
                    end
                elseif kind == "Police" and distance and distance < 45 then
                    moveToward(root, target.Position, 8)
                end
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
