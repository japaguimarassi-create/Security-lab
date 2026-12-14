local Shared = game:GetService("ReplicatedStorage").Shared
local Config = require(Shared.Config)
local GeneratedAssets = require(Shared.GeneratedAssets)
local AssetService = game:GetService("AssetService")
local WorldBuilder = {}

local PALETTE = {
    Asphalt = Color3.fromRGB(43, 46, 58),
    Stone = Color3.fromRGB(104, 105, 121),
    LightStone = Color3.fromRGB(174, 178, 190),
    Concrete = Color3.fromRGB(132, 137, 151),
    DarkTrim = Color3.fromRGB(42, 44, 58),
    Glass = Color3.fromRGB(62, 167, 209),
    GlassDark = Color3.fromRGB(34, 82, 119),
    Violet = Color3.fromRGB(151, 65, 220),
    VioletDark = Color3.fromRGB(87, 39, 133),
    Gold = Color3.fromRGB(235, 185, 75),
    Grass = Color3.fromRGB(92, 139, 86),
    RoadLine = Color3.fromRGB(236, 220, 168),
}

local function makeModel(parent, name)
    local object = Instance.new("Model")
    object.Name = name
    object.Parent = parent
    return object
end

local function makePart(parent, name, size, position, color, material, canCollide)
    local object = Instance.new("Part")
    object.Name = name
    object.Anchored = true
    object.Size = size
    object.Position = position
    object.Color = color
    object.Material = material or Enum.Material.Concrete
    object.TopSurface = Enum.SurfaceType.Smooth
    object.BottomSurface = Enum.SurfaceType.Smooth
    object.CanCollide = canCollide ~= false
    object.CanTouch = canCollide ~= false
    object.CanQuery = canCollide ~= false
    object.CastShadow = true
    object.Parent = parent
    return object
end

local function addSign(parent, name, size, position, color, text)
    local board = makePart(parent, name, size, position, color, Enum.Material.SmoothPlastic, false)
    local surface = Instance.new("SurfaceGui")
    surface.Name = "SignSurface"
    surface.Face = Enum.NormalId.Front
    surface.AlwaysOnTop = true
    surface.LightInfluence = 0
    surface.PixelsPerStud = 32
    surface.Parent = board
    local label = Instance.new("TextLabel")
    label.Name = "Title"
    label.BackgroundTransparency = 1
    label.Size = UDim2.fromScale(1, 1)
    label.Font = Enum.Font.GothamBold
    label.Text = text
    label.TextColor3 = Color3.fromRGB(255, 255, 255)
    label.TextScaled = true
    label.TextWrapped = true
    label.TextStrokeColor3 = Color3.fromRGB(30, 25, 42)
    label.TextStrokeTransparency = 0.2
    label.Parent = surface
    return board
end

local function addFrontWindow(parent, name, x, y, frontZ, trimColor)
    makePart(parent, name .. "Frame", Vector3.new(9, 10, 1.4), Vector3.new(x, y, frontZ - 0.45), trimColor, Enum.Material.SmoothPlastic, false)
    makePart(parent, name .. "Glass", Vector3.new(7.1, 8.1, 1.5), Vector3.new(x, y, frontZ - 1.15), PALETTE.Glass, Enum.Material.Glass, false)
    makePart(parent, name .. "MullionV", Vector3.new(0.8, 8.2, 0.35), Vector3.new(x, y, frontZ - 1.95), PALETTE.LightStone, Enum.Material.SmoothPlastic, false)
    makePart(parent, name .. "MullionH", Vector3.new(7.2, 0.8, 0.35), Vector3.new(x, y, frontZ - 1.96), PALETTE.LightStone, Enum.Material.SmoothPlastic, false)
end

local function addSideWindow(parent, name, sideX, y, z, trimColor, facing)
    local sign = facing == "Right" and 1 or -1
    makePart(parent, name .. "Frame", Vector3.new(1.4, 10, 9), Vector3.new(sideX + sign * 0.45, y, z), trimColor, Enum.Material.SmoothPlastic, false)
    makePart(parent, name .. "Glass", Vector3.new(1.5, 8.1, 7.1), Vector3.new(sideX + sign * 1.15, y, z), PALETTE.Glass, Enum.Material.Glass, false)
    makePart(parent, name .. "MullionV", Vector3.new(0.35, 8.2, 0.8), Vector3.new(sideX + sign * 1.95, y, z), PALETTE.LightStone, Enum.Material.SmoothPlastic, false)
    makePart(parent, name .. "MullionH", Vector3.new(0.35, 0.8, 7.2), Vector3.new(sideX + sign * 1.96, y, z), PALETTE.LightStone, Enum.Material.SmoothPlastic, false)
end


local function addGeneratedBuilding(parent, spec, building)
    local assetId = GeneratedAssets.GetAssetId(spec.Name)
    if not assetId then
        return false
    end

    local ok, imported = pcall(function()
        return AssetService:LoadAssetAsync(assetId)
    end)
    if not ok or not imported or not imported:IsA("Model") then
        warn("Generated building could not be loaded:", spec.Name, imported)
        if imported then imported:Destroy() end
        return false
    end

    for _, descendant in ipairs(imported:GetDescendants()) do
        if descendant:IsA("BasePart") then
            descendant.Anchored = true
            descendant.CanCollide = true
            descendant.CanTouch = false
            descendant.CanQuery = true
            descendant.CastShadow = true
        elseif descendant:IsA("Script") or descendant:IsA("LocalScript") or descendant:IsA("ModuleScript") then
            descendant:Destroy()
        end
    end

    local boundsCFrame, boundsSize = imported:GetBoundingBox()
    if boundsSize.X <= 0 or boundsSize.Y <= 0 or boundsSize.Z <= 0 then
        imported:Destroy()
        warn("Generated building has invalid dimensions:", spec.Name)
        return false
    end

    local foundationSide = math.max(spec.Width, spec.Depth) + 18
    makePart(building, "SquareFoundation", Vector3.new(foundationSide, 3, foundationSide), spec.Position + Vector3.new(0, 1.5, 0), spec.BaseColor or PALETTE.DarkTrim, Enum.Material.Slate)
    makePart(building, "RaisedPlinth", Vector3.new(spec.Width + 8, 3, spec.Depth + 8), spec.Position + Vector3.new(0, 4.5, 0), spec.TrimColor, Enum.Material.Concrete)

    local scale = math.min(spec.Width / boundsSize.X, spec.Depth / boundsSize.Z)
    local scaled, scaleError = pcall(function()
        imported:ScaleTo(scale)
    end)
    if not scaled then
        imported:Destroy()
        warn("Generated building scaling failed:", spec.Name, scaleError)
        return false
    end

    boundsCFrame, boundsSize = imported:GetBoundingBox()
    local bottomY = spec.Position.Y + 6
    local offset = Vector3.new(
        spec.Position.X - boundsCFrame.Position.X,
        bottomY - (boundsCFrame.Position.Y - boundsSize.Y / 2),
        spec.Position.Z - boundsCFrame.Position.Z
    )
    imported:PivotTo(imported:GetPivot() + offset)
    imported.Name = spec.Name .. "_GeneratedMesh"
    imported.Parent = building
    return true
end

local function addBuilding(parent, spec)
    local building = makeModel(parent, spec.Name)
    local origin = spec.Position
    local width, depth = spec.Width, spec.Depth
    local floors = spec.Floors or 2
    local floorHeight = 18
    local bodyHeight = floors * floorHeight
    local frontZ = origin.Z - depth / 2

    if addGeneratedBuilding(parent, spec, building) then
        return building
    end

    local foundationSide = math.max(width, depth) + 18
    makePart(building, "SquareFoundation", Vector3.new(foundationSide, 3, foundationSide), origin + Vector3.new(0, 1.5, 0), spec.BaseColor or PALETTE.DarkTrim, Enum.Material.Slate)
    makePart(building, "RaisedPlinth", Vector3.new(width + 8, 3, depth + 8), origin + Vector3.new(0, 4.5, 0), spec.TrimColor, Enum.Material.Concrete)
    makePart(building, "MainBlock", Vector3.new(width, bodyHeight, depth), origin + Vector3.new(0, 6 + bodyHeight / 2, 0), spec.WallColor, Enum.Material.SmoothPlastic)

    for _, xSide in ipairs({ -1, 1 }) do
        for _, zSide in ipairs({ -1, 1 }) do
            makePart(building, "CornerColumn", Vector3.new(3.5, bodyHeight + 1, 3.5), origin + Vector3.new(xSide * (width / 2 - 1.75), 6 + bodyHeight / 2, zSide * (depth / 2 - 1.75)), spec.TrimColor, Enum.Material.SmoothPlastic)
        end
    end

    for floor = 1, floors do
        local floorY = 6 + floor * floorHeight
        makePart(building, "FloorBand", Vector3.new(width + 3, 1.4, depth + 3), origin + Vector3.new(0, floorY, 0), spec.TrimColor, Enum.Material.SmoothPlastic, false)
        local windowY = 6 + (floor - 0.5) * floorHeight
        local columns = spec.FrontWindows or 3
        for column = 1, columns do
            local x = -width / 2 + width * column / (columns + 1)
            if not (floor == 1 and math.abs(x) < 11) then
                addFrontWindow(building, "FrontWindow" .. floor .. "_" .. column, origin.X + x, origin.Y + windowY, origin.Z + frontZ - origin.Z, spec.TrimColor)
            end
        end
        for sideIndex = 1, 2 do
            local z = origin.Z - depth / 2 + depth * sideIndex / 3
            addSideWindow(building, "RightWindow" .. floor .. "_" .. sideIndex, origin.X + width / 2, origin.Y + windowY, z, spec.TrimColor, "Right")
            addSideWindow(building, "LeftWindow" .. floor .. "_" .. sideIndex, origin.X - width / 2, origin.Y + windowY, z, spec.TrimColor, "Left")
        end
    end

    makePart(building, "DoorFrame", Vector3.new(19, 17, 1.8), origin + Vector3.new(0, 11.5, frontZ - 1.05), spec.TrimColor, Enum.Material.SmoothPlastic, false)
    makePart(building, "FrontDoor", Vector3.new(12, 14, 1.1), origin + Vector3.new(0, 10.5, frontZ - 2.05), spec.DoorColor or PALETTE.VioletDark, Enum.Material.SmoothPlastic, false)
    makePart(building, "DoorGlass", Vector3.new(5, 8, 0.35), origin + Vector3.new(0, 11, frontZ - 2.7), PALETTE.Glass, Enum.Material.Glass, false)
    makePart(building, "EntranceCanopy", Vector3.new(30, 2.2, 10), origin + Vector3.new(0, 19, frontZ - 4), spec.AccentColor, Enum.Material.SmoothPlastic)
    makePart(building, "EntranceStep", Vector3.new(28, 2, 8), origin + Vector3.new(0, 2.5, frontZ - 5), PALETTE.LightStone, Enum.Material.Concrete)

    for _, x in ipairs({ -14, 14 }) do
        makePart(building, "EntrancePost", Vector3.new(2.5, 15, 2.5), origin + Vector3.new(x, 10.5, frontZ - 4.5), spec.TrimColor, Enum.Material.SmoothPlastic)
    end

    makePart(building, "RoofDeck", Vector3.new(width + 6, 2.5, depth + 6), origin + Vector3.new(0, 7 + bodyHeight, 0), spec.TrimColor, Enum.Material.Concrete)
    local roofY = origin.Y + 8 + bodyHeight
    makePart(building, "FrontParapet", Vector3.new(width + 6, 5, 2.5), Vector3.new(origin.X, roofY + 2.5, origin.Z - depth / 2 - 1.75), spec.WallColor, Enum.Material.SmoothPlastic)
    makePart(building, "BackParapet", Vector3.new(width + 6, 5, 2.5), Vector3.new(origin.X, roofY + 2.5, origin.Z + depth / 2 + 1.75), spec.WallColor, Enum.Material.SmoothPlastic)
    makePart(building, "LeftParapet", Vector3.new(2.5, 5, depth + 6), Vector3.new(origin.X - width / 2 - 1.75, roofY + 2.5, origin.Z), spec.WallColor, Enum.Material.SmoothPlastic)
    makePart(building, "RightParapet", Vector3.new(2.5, 5, depth + 6), Vector3.new(origin.X + width / 2 + 1.75, roofY + 2.5, origin.Z), spec.WallColor, Enum.Material.SmoothPlastic)

    local signY = origin.Y + 7 + bodyHeight - 5
    addSign(building, "BuildingSign", Vector3.new(width * 0.58, 6, 1.5), Vector3.new(origin.X, signY, frontZ - 2.2), spec.SignColor or PALETTE.VioletDark, spec.Sign)

    if spec.Feature == "clock" then
        makePart(building, "ClockTowerBase", Vector3.new(22, 18, 22), origin + Vector3.new(0, bodyHeight + 17, 0), spec.TrimColor, Enum.Material.SmoothPlastic)
        makePart(building, "ClockTowerRoof", Vector3.new(28, 3, 28), origin + Vector3.new(0, bodyHeight + 27.5, 0), spec.AccentColor, Enum.Material.SmoothPlastic)
        local clock = makePart(building, "ClockFace", Vector3.new(10, 10, 0.8), origin + Vector3.new(0, bodyHeight + 17, -11.7), Color3.fromRGB(247, 239, 210), Enum.Material.SmoothPlastic, false)
        addSign(building, "ClockDial", Vector3.new(8, 8, 0.5), clock.Position + Vector3.new(0, 0, -0.7), Color3.fromRGB(247, 239, 210), "12:00")
    elseif spec.Feature == "police" then
        makePart(building, "SirenBase", Vector3.new(18, 2, 9), origin + Vector3.new(0, bodyHeight + 10, 0), PALETTE.DarkTrim, Enum.Material.Metal)
        makePart(building, "SirenRed", Vector3.new(7, 5, 7), origin + Vector3.new(-5, bodyHeight + 13.5, 0), Color3.fromRGB(222, 60, 72), Enum.Material.Neon, false)
        makePart(building, "SirenBlue", Vector3.new(7, 5, 7), origin + Vector3.new(5, bodyHeight + 13.5, 0), Color3.fromRGB(55, 130, 235), Enum.Material.Neon, false)
    elseif spec.Feature == "market" then
        for index = -1, 1 do
            makePart(building, "MarketAwning" .. index, Vector3.new(22, 2, 8), origin + Vector3.new(index * 24, 12, frontZ - 6), spec.AccentColor, Enum.Material.SmoothPlastic)
        end
    elseif spec.Feature == "warehouse" then
        makePart(building, "RoofVent", Vector3.new(18, 8, 18), origin + Vector3.new(0, bodyHeight + 7, 0), spec.TrimColor, Enum.Material.Metal)
        for index = -1, 1 do
            makePart(building, "RollupDoor" .. index, Vector3.new(15, 13, 1), origin + Vector3.new(index * 22, 10, frontZ - 2.4), PALETTE.DarkTrim, Enum.Material.Metal, false)
        end
    end

    return building
end

local function addLamp(parent, position)
    local lamp = makeModel(parent, "SquareStreetLamp")
    makePart(lamp, "SquareBase", Vector3.new(4, 2, 4), position + Vector3.new(0, 1, 0), PALETTE.DarkTrim, Enum.Material.Metal)
    makePart(lamp, "Post", Vector3.new(2, 18, 2), position + Vector3.new(0, 11, 0), PALETTE.LightStone, Enum.Material.Metal)
    makePart(lamp, "CrossArm", Vector3.new(7, 1.5, 1.5), position + Vector3.new(2.5, 19.5, 0), PALETTE.DarkTrim, Enum.Material.Metal)
    local head = makePart(lamp, "LampHead", Vector3.new(5, 2, 5), position + Vector3.new(4.5, 18.5, 0), Color3.fromRGB(255, 232, 166), Enum.Material.Neon, false)
    local light = Instance.new("PointLight")
    light.Color = Color3.fromRGB(255, 224, 164)
    light.Brightness = 1.4
    light.Range = 24
    light.Parent = head
    return lamp
end

local function addWatchtower(parent, name, position, color)
    local tower = makeModel(parent, name)
    if addGeneratedBuilding(parent, {
        Name = "ArenaTower",
        Position = position,
        Width = 34,
        Depth = 34,
        BaseColor = PALETTE.DarkTrim,
        TrimColor = PALETTE.LightStone,
    }, tower) then
        return tower
    end
    makePart(tower, "SquareTowerBase", Vector3.new(34, 3, 34), position + Vector3.new(0, 1.5, 0), PALETTE.DarkTrim, Enum.Material.Slate)
    makePart(tower, "TowerBody", Vector3.new(22, 36, 22), position + Vector3.new(0, 21, 0), color, Enum.Material.SmoothPlastic)
    makePart(tower, "UpperDeck", Vector3.new(32, 3, 32), position + Vector3.new(0, 40.5, 0), PALETTE.LightStone, Enum.Material.Concrete)
    makePart(tower, "Roof", Vector3.new(28, 4, 28), position + Vector3.new(0, 44, 0), PALETTE.DarkTrim, Enum.Material.SmoothPlastic)
    for _, x in ipairs({ -9, 9 }) do
        makePart(tower, "Battlement", Vector3.new(4, 7, 4), position + Vector3.new(x, 45, -9), color, Enum.Material.SmoothPlastic)
        makePart(tower, "Battlement", Vector3.new(4, 7, 4), position + Vector3.new(x, 45, 9), color, Enum.Material.SmoothPlastic)
    end
    makePart(tower, "WindowFront", Vector3.new(9, 9, 1), position + Vector3.new(0, 23, -11.7), PALETTE.Glass, Enum.Material.Glass, false)
    return tower
end

local function addBridge(parent, arena, town)
    local bridge = makeModel(parent, "GrandBridge")
    local center = (arena + town) / 2
    makePart(bridge, "BridgeDeck", Vector3.new(Config.World.BridgeWidth + 12, 4, Config.World.BridgeLength), center + Vector3.new(0, 1, 0), PALETTE.Stone, Enum.Material.Concrete)
    makePart(bridge, "RoadSurface", Vector3.new(Config.World.BridgeWidth, 0.6, Config.World.BridgeLength - 8), center + Vector3.new(0, 3.3, 0), PALETTE.Asphalt, Enum.Material.Asphalt)
    for _, side in ipairs({ -1, 1 }) do
        makePart(bridge, "RaisedSidewalk", Vector3.new(5, 1.2, Config.World.BridgeLength - 8), center + Vector3.new(side * 16, 4, 0), PALETTE.LightStone, Enum.Material.Concrete)
        makePart(bridge, "GuardRailLower", Vector3.new(2, 3, Config.World.BridgeLength), center + Vector3.new(side * (Config.World.BridgeWidth / 2 + 5), 6, 0), PALETTE.DarkTrim, Enum.Material.Metal)
        makePart(bridge, "GuardRailUpper", Vector3.new(2, 2, Config.World.BridgeLength), center + Vector3.new(side * (Config.World.BridgeWidth / 2 + 5), 10, 0), PALETTE.Violet, Enum.Material.Metal)
        for offset = -Config.World.BridgeLength / 2 + 18, Config.World.BridgeLength / 2 - 18, 52 do
            makePart(bridge, "RailPost", Vector3.new(2, 9, 2), center + Vector3.new(side * (Config.World.BridgeWidth / 2 + 5), 7.5, offset), PALETTE.LightStone, Enum.Material.Metal)
            addLamp(bridge, center + Vector3.new(side * 19, 0, offset))
        end
    end
    for offset = -Config.World.BridgeLength / 2 + 55, Config.World.BridgeLength / 2 - 55, 110 do
        for _, side in ipairs({ -1, 1 }) do
            makePart(bridge, "BridgeSupportPier", Vector3.new(7, 24, 9), center + Vector3.new(side * 10, -11, offset), PALETTE.DarkTrim, Enum.Material.Concrete)
        end
    end
    makePart(bridge, "BridgeStartArch", Vector3.new(Config.World.BridgeWidth + 22, 5, 8), arena + Vector3.new(0, 14, 190), PALETTE.VioletDark, Enum.Material.SmoothPlastic)
    return bridge
end

function WorldBuilder.Build()
    local old = workspace:FindFirstChild("VioletDistrictWorld")
    if old then old:Destroy() end

    local root = Instance.new("Folder")
    root.Name = "VioletDistrictWorld"
    root.Parent = workspace

    local arena, town = Config.World.ArenaOrigin, Config.World.TownOrigin
    makePart(root, "ArenaFloor", Config.World.ArenaSize, arena, PALETTE.Asphalt, Enum.Material.Asphalt)
    makePart(root, "TownFloor", Config.World.TownSize, town, PALETTE.Grass, Enum.Material.Grass)

    local arenaStructure = makeModel(root, "ArenaArchitecture")
    makePart(arenaStructure, "ArenaCombatPlatform", Vector3.new(112, 3, 112), arena + Vector3.new(0, 2.5, 0), PALETTE.DarkTrim, Enum.Material.Slate)
    makePart(arenaStructure, "CombatSurface", Vector3.new(100, 1, 100), arena + Vector3.new(0, 4.5, 0), Color3.fromRGB(76, 72, 89), Enum.Material.Concrete)
    for index = -1, 1 do
        local x = index * 46
        makePart(arenaStructure, "CombatLane", Vector3.new(2, 0.25, 90), arena + Vector3.new(x, 5.15, 0), PALETTE.Violet, Enum.Material.Neon, false)
    end

    makePart(arenaStructure, "NorthArenaWall", Vector3.new(360, 30, 8), arena + Vector3.new(0, 15, -176), PALETTE.Stone, Enum.Material.Concrete)
    makePart(arenaStructure, "WestArenaWall", Vector3.new(8, 30, 352), arena + Vector3.new(-176, 15, 0), PALETTE.Stone, Enum.Material.Concrete)
    makePart(arenaStructure, "EastArenaWall", Vector3.new(8, 30, 352), arena + Vector3.new(176, 15, 0), PALETTE.Stone, Enum.Material.Concrete)
    makePart(arenaStructure, "SouthArenaWallLeft", Vector3.new(148, 30, 8), arena + Vector3.new(-106, 15, 176), PALETTE.Stone, Enum.Material.Concrete)
    makePart(arenaStructure, "SouthArenaWallRight", Vector3.new(148, 30, 8), arena + Vector3.new(106, 15, 176), PALETTE.Stone, Enum.Material.Concrete)
    makePart(arenaStructure, "ArenaGateLeft", Vector3.new(14, 28, 14), arena + Vector3.new(-30, 14, 176), PALETTE.VioletDark, Enum.Material.Slate)
    makePart(arenaStructure, "ArenaGateRight", Vector3.new(14, 28, 14), arena + Vector3.new(30, 14, 176), PALETTE.VioletDark, Enum.Material.Slate)
    makePart(arenaStructure, "ArenaGateHeader", Vector3.new(72, 8, 15), arena + Vector3.new(0, 29, 176), PALETTE.Violet, Enum.Material.SmoothPlastic)
    addSign(arenaStructure, "ArenaGateSign", Vector3.new(42, 7, 1.5), arena + Vector3.new(0, 30, 167.8), PALETTE.VioletDark, "VIOLET ARENA")

    for _, position in ipairs({
        arena + Vector3.new(-166, 0, -166),
        arena + Vector3.new(166, 0, -166),
        arena + Vector3.new(-166, 0, 166),
        arena + Vector3.new(166, 0, 166),
    }) do
        addWatchtower(arenaStructure, "ArenaCornerTower", position, PALETTE.VioletDark)
    end

    addBuilding(root, {
        Name = "BanditHideout",
        Position = arena + Vector3.new(-92, 0, -92),
        Width = 76,
        Depth = 66,
        Floors = 2,
        WallColor = Color3.fromRGB(83, 65, 78),
        TrimColor = Color3.fromRGB(43, 36, 53),
        AccentColor = Color3.fromRGB(192, 70, 88),
        DoorColor = Color3.fromRGB(85, 36, 50),
        BaseColor = PALETTE.DarkTrim,
        SignColor = Color3.fromRGB(112, 36, 54),
        Sign = "BANDIT DEPOT",
        FrontWindows = 2,
        Feature = "warehouse",
    })
    addWatchtower(arenaStructure, "BanditLookout", arena + Vector3.new(112, 0, -92), Color3.fromRGB(113, 74, 96))

    addBridge(root, arena, town)

    local townArchitecture = makeModel(root, "TownArchitecture")
    makePart(townArchitecture, "TownAvenue", Vector3.new(30, 0.6, 390), town + Vector3.new(0, 1.1, 0), PALETTE.Asphalt, Enum.Material.Asphalt)
    for index = -1, 1 do
        makePart(townArchitecture, "AvenueLaneMark" .. index, Vector3.new(0.8, 0.15, 350), town + Vector3.new(index * 8, 1.48, 0), PALETTE.RoadLine, Enum.Material.Neon, false)
    end
    makePart(townArchitecture, "TownSquareBase", Vector3.new(124, 2, 112), town + Vector3.new(0, 2, 0), PALETTE.LightStone, Enum.Material.Concrete)
    makePart(townArchitecture, "TownSquareInset", Vector3.new(108, 0.6, 96), town + Vector3.new(0, 3.3, 0), Color3.fromRGB(194, 190, 180), Enum.Material.Cobblestone)
    makePart(townArchitecture, "FountainBase", Vector3.new(34, 4, 34), town + Vector3.new(0, 6, 0), PALETTE.VioletDark, Enum.Material.Slate)
    makePart(townArchitecture, "FountainWater", Vector3.new(26, 1, 26), town + Vector3.new(0, 8.5, 0), Color3.fromRGB(61, 166, 210), Enum.Material.Glass, false)
    makePart(townArchitecture, "FountainColumn", Vector3.new(8, 10, 8), town + Vector3.new(0, 13, 0), PALETTE.LightStone, Enum.Material.SmoothPlastic)
    makePart(townArchitecture, "FountainCap", Vector3.new(16, 2, 16), town + Vector3.new(0, 19, 0), PALETTE.Gold, Enum.Material.Metal)

    addBuilding(root, {
        Name = "TownHall",
        Position = town + Vector3.new(-137, 0, -119),
        Width = 84,
        Depth = 68,
        Floors = 3,
        WallColor = Color3.fromRGB(214, 205, 181),
        TrimColor = Color3.fromRGB(111, 94, 83),
        AccentColor = PALETTE.Gold,
        DoorColor = Color3.fromRGB(86, 55, 42),
        BaseColor = PALETTE.DarkTrim,
        SignColor = PALETTE.VioletDark,
        Sign = "TOWN HALL",
        Feature = "clock",
    })
    addBuilding(root, {
        Name = "PoliceHeadquarters",
        Position = town + Vector3.new(137, 0, -119),
        Width = 84,
        Depth = 68,
        Floors = 3,
        WallColor = Color3.fromRGB(115, 143, 174),
        TrimColor = Color3.fromRGB(54, 76, 109),
        AccentColor = Color3.fromRGB(66, 122, 207),
        DoorColor = Color3.fromRGB(35, 57, 88),
        BaseColor = PALETTE.DarkTrim,
        SignColor = Color3.fromRGB(38, 65, 105),
        Sign = "POLICE HQ",
        Feature = "police",
    })
    addBuilding(root, {
        Name = "MedicalClinic",
        Position = town + Vector3.new(-137, 0, 119),
        Width = 84,
        Depth = 68,
        Floors = 2,
        WallColor = Color3.fromRGB(215, 220, 215),
        TrimColor = Color3.fromRGB(106, 133, 126),
        AccentColor = Color3.fromRGB(72, 186, 142),
        DoorColor = Color3.fromRGB(47, 111, 91),
        BaseColor = PALETTE.DarkTrim,
        SignColor = Color3.fromRGB(40, 116, 87),
        Sign = "MEDICAL CENTER",
    })
    addBuilding(root, {
        Name = "MarketHall",
        Position = town + Vector3.new(137, 0, 119),
        Width = 84,
        Depth = 68,
        Floors = 1,
        WallColor = Color3.fromRGB(210, 181, 145),
        TrimColor = Color3.fromRGB(121, 83, 61),
        AccentColor = Color3.fromRGB(219, 128, 61),
        DoorColor = Color3.fromRGB(104, 56, 38),
        BaseColor = PALETTE.DarkTrim,
        SignColor = Color3.fromRGB(145, 70, 37),
        Sign = "DISTRICT MARKET",
        Feature = "market",
    })
    addBuilding(root, {
        Name = "WestApartments",
        Position = town + Vector3.new(-174, 0, 0),
        Width = 58,
        Depth = 72,
        Floors = 3,
        WallColor = Color3.fromRGB(177, 164, 194),
        TrimColor = Color3.fromRGB(92, 78, 119),
        AccentColor = Color3.fromRGB(151, 93, 205),
        DoorColor = Color3.fromRGB(74, 48, 103),
        BaseColor = PALETTE.DarkTrim,
        SignColor = PALETTE.VioletDark,
        Sign = "VIOLET RESIDENCE",
        FrontWindows = 2,
    })
    addBuilding(root, {
        Name = "EastWarehouse",
        Position = town + Vector3.new(174, 0, 0),
        Width = 68,
        Depth = 76,
        Floors = 2,
        WallColor = Color3.fromRGB(145, 151, 154),
        TrimColor = Color3.fromRGB(69, 78, 86),
        AccentColor = Color3.fromRGB(195, 151, 75),
        DoorColor = Color3.fromRGB(65, 71, 79),
        BaseColor = PALETTE.DarkTrim,
        SignColor = Color3.fromRGB(76, 86, 91),
        Sign = "DISTRICT STORAGE",
        FrontWindows = 2,
        Feature = "warehouse",
    })

    for _, position in ipairs({
        town + Vector3.new(-70, 0, -68),
        town + Vector3.new(70, 0, -68),
        town + Vector3.new(-70, 0, 68),
        town + Vector3.new(70, 0, 68),
        town + Vector3.new(-190, 0, -35),
        town + Vector3.new(190, 0, -35),
        town + Vector3.new(-190, 0, 35),
        town + Vector3.new(190, 0, 35),
    }) do
        addLamp(townArchitecture, position)
    end

    local arenaSpawn = makePart(root, "ArenaSpawn", Vector3.new(10, 1, 10), arena + Vector3.new(0, 2, -125), PALETTE.Violet, Enum.Material.Neon, false)
    local townSpawn = makePart(root, "TownSpawn", Vector3.new(10, 1, 10), town + Vector3.new(0, 2, 150), Color3.fromRGB(65, 165, 125), Enum.Material.Neon, false)
    arenaSpawn.Transparency = 0.2
    townSpawn.Transparency = 0.2
    local gate = makePart(root, "TownGate", Vector3.new(42, 22, 5), arena + Vector3.new(0, 12, 170), PALETTE.Violet, Enum.Material.Neon, false)
    gate.Transparency = 0.18

    return {
        Root = root,
        ArenaSpawn = arenaSpawn,
        TownSpawn = townSpawn,
        BridgeGate = gate,
    }
end

return WorldBuilder
