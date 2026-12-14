local Config = require(game:GetService("ReplicatedStorage").Shared.Config)
local WorldBuilder = {}

local function makePart(parent, name, size, position, color, material)
    local object = Instance.new("Part")
    object.Name = name
    object.Anchored = true
    object.Size = size
    object.Position = position
    object.Color = color
    object.Material = material or Enum.Material.Concrete
    object.TopSurface = Enum.SurfaceType.Smooth
    object.BottomSurface = Enum.SurfaceType.Smooth
    object.Parent = parent
    return object
end

function WorldBuilder.Build()
    local old = workspace:FindFirstChild("VioletDistrictWorld")
    if old then old:Destroy() end
    local root = Instance.new("Folder")
    root.Name = "VioletDistrictWorld"
    root.Parent = workspace

    local arena, town = Config.World.ArenaOrigin, Config.World.TownOrigin
    makePart(root, "ArenaFloor", Config.World.ArenaSize, arena, Color3.fromRGB(45, 45, 53))
    makePart(root, "TownFloor", Config.World.TownSize, town, Color3.fromRGB(105, 115, 105), Enum.Material.Grass)

    for index = -1, 1 do
        makePart(root, "ArenaWall" .. index, Vector3.new(360, 34, 5), arena + Vector3.new(0, 17, index * 180), Color3.fromRGB(65, 55, 70))
        makePart(root, "TownBuilding" .. index, Vector3.new(52, 30, 42), town + Vector3.new(index * 95, 15, -95), Color3.fromRGB(125, 125, 135), Enum.Material.Brick)
    end

    makePart(root, "Bridge", Vector3.new(Config.World.BridgeWidth, 3, Config.World.BridgeLength), (arena + town) / 2, Color3.fromRGB(85, 85, 95), Enum.Material.Metal)
    local arenaSpawn = makePart(root, "ArenaSpawn", Vector3.new(8, 1, 8), arena + Vector3.new(0, 2, -100), Color3.fromRGB(150, 65, 220))
    local townSpawn = makePart(root, "TownSpawn", Vector3.new(8, 1, 8), town + Vector3.new(0, 2, 100), Color3.fromRGB(65, 165, 125))
    arenaSpawn.Transparency, townSpawn.Transparency = 0.25, 0.25
    arenaSpawn.CanCollide, townSpawn.CanCollide = false, false
    local gate = makePart(root, "TownGate", Vector3.new(30, 18, 4), arena + Vector3.new(0, 9, 170), Color3.fromRGB(105, 70, 150), Enum.Material.Neon)
    gate.Transparency, gate.CanCollide = 0.35, false
    return { Root = root, ArenaSpawn = arenaSpawn, TownSpawn = townSpawn, BridgeGate = gate }
end

return WorldBuilder
