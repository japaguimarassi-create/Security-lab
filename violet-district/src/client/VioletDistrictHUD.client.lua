-- Violet District responsive mobile/desktop HUD
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local COLORS = {
    Background = Color3.fromRGB(18, 16, 28),
    Panel = Color3.fromRGB(32, 28, 45),
    Accent = Color3.fromRGB(151, 65, 220),
    AccentDark = Color3.fromRGB(87, 39, 133),
    Text = Color3.fromRGB(240, 235, 255),
    Muted = Color3.fromRGB(160, 150, 180),
    Health = Color3.fromRGB(70, 210, 140),
    HealthLow = Color3.fromRGB(220, 70, 90),
    Danger = Color3.fromRGB(230, 80, 90),
    Police = Color3.fromRGB(70, 130, 220),
}

local function corner(instance, radius)
    local value = Instance.new("UICorner")
    value.CornerRadius = UDim.new(0, radius or 8)
    value.Parent = instance
end

local function stroke(instance, color)
    local value = Instance.new("UIStroke")
    value.Color = color or COLORS.Accent
    value.Thickness = 1.4
    value.Transparency = 0.28
    value.Parent = instance
end

local function label(parent, name, text, position, size, fontSize, color, font)
    local value = Instance.new("TextLabel")
    value.Name = name
    value.BackgroundTransparency = 1
    value.Position = position
    value.Size = size
    value.Font = font or Enum.Font.Gotham
    value.Text = text
    value.TextSize = fontSize
    value.TextColor3 = color or COLORS.Text
    value.TextXAlignment = Enum.TextXAlignment.Left
    value.TextYAlignment = Enum.TextYAlignment.Center
    value.TextTruncate = Enum.TextTruncate.AtEnd
    value.Parent = parent
    return value
end

local gui = Instance.new("ScreenGui")
gui.Name = "VioletDistrictHUD"
gui.ResetOnSpawn = false
gui.IgnoreGuiInset = true
gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
gui.Parent = playerGui

local topBar = Instance.new("Frame")
topBar.Name = "TopBar"
topBar.Size = UDim2.new(0.42, 0, 0, 42)
topBar.Position = UDim2.new(0.29, 0, 0, 12)
topBar.BackgroundColor3 = COLORS.Panel
topBar.BackgroundTransparency = 0.12
topBar.Parent = gui
corner(topBar, 10)
stroke(topBar)

local strategyLabel = label(topBar, "Strategy", "STRATEGY: PATROL", UDim2.fromOffset(12, 0), UDim2.new(0.55, 0, 1, 0), 15, COLORS.Text, Enum.Font.GothamBold)
local threatBg = Instance.new("Frame")
threatBg.Name = "ThreatBg"
threatBg.Size = UDim2.new(0.38, 0, 0, 10)
threatBg.Position = UDim2.new(0.58, 0, 0.5, -5)
threatBg.BackgroundColor3 = Color3.fromRGB(40, 35, 55)
threatBg.Parent = topBar
corner(threatBg, 4)
local threatFill = Instance.new("Frame")
threatFill.Name = "ThreatFill"
threatFill.Size = UDim2.new(0.1, 0, 1, 0)
threatFill.BackgroundColor3 = COLORS.Health
threatFill.Parent = threatBg
corner(threatFill, 4)

local bottomLeft = Instance.new("Frame")
bottomLeft.Name = "BottomLeft"
bottomLeft.Size = UDim2.fromOffset(280, 110)
bottomLeft.Position = UDim2.new(0, 18, 1, -130)
bottomLeft.BackgroundColor3 = COLORS.Panel
bottomLeft.BackgroundTransparency = 0.1
bottomLeft.Parent = gui
corner(bottomLeft, 12)
stroke(bottomLeft, COLORS.AccentDark)
local healthTitle = label(bottomLeft, "HealthTitle", "VITAL STATUS", UDim2.fromOffset(12, 8), UDim2.new(1, -20, 0, 22), 13, COLORS.Muted, Enum.Font.GothamMedium)
local healthBg = Instance.new("Frame")
healthBg.Name = "HealthBg"
healthBg.Position = UDim2.fromOffset(12, 34)
healthBg.Size = UDim2.new(1, -24, 0, 18)
healthBg.BackgroundColor3 = Color3.fromRGB(35, 30, 48)
healthBg.Parent = bottomLeft
corner(healthBg, 6)
local healthFill = Instance.new("Frame")
healthFill.Name = "HealthFill"
healthFill.Size = UDim2.new(1, 0, 1, 0)
healthFill.BackgroundColor3 = COLORS.Health
healthFill.Parent = healthBg
corner(healthFill, 6)
local healthText = label(healthBg, "HealthText", "100 / 100", UDim2.fromScale(0, 0), UDim2.fromScale(1, 1), 11, COLORS.Text, Enum.Font.GothamBold)
healthText.TextXAlignment = Enum.TextXAlignment.Center
local weaponLabel = label(bottomLeft, "Weapon", "WEAPON: NONE", UDim2.fromOffset(12, 62), UDim2.new(1, -20, 0, 28), 15, COLORS.Accent, Enum.Font.GothamBold)
local categoryLabel = label(bottomLeft, "Category", "Category: —", UDim2.fromOffset(12, 88), UDim2.new(1, -20, 0, 18), 12, COLORS.Muted)

local bottomRight = Instance.new("Frame")
bottomRight.Name = "BottomRight"
bottomRight.Size = UDim2.fromOffset(220, 130)
bottomRight.Position = UDim2.new(1, -240, 1, -150)
bottomRight.BackgroundColor3 = COLORS.Panel
bottomRight.BackgroundTransparency = 0.1
bottomRight.Parent = gui
corner(bottomRight, 12)
stroke(bottomRight, COLORS.AccentDark)
local districtTitle = label(bottomRight, "DistrictTitle", "DISTRICT STATUS", UDim2.fromOffset(10, 6), UDim2.new(1, -16, 0, 22), 13, COLORS.Muted, Enum.Font.GothamMedium)
local citizenCount = label(bottomRight, "Citizens", "Citizens: 0", UDim2.fromOffset(10, 32), UDim2.new(1, -16, 0, 22), 14, Color3.fromRGB(100, 180, 240))
local banditCount = label(bottomRight, "Bandits", "Bandits: 0", UDim2.fromOffset(10, 54), UDim2.new(1, -16, 0, 22), 14, COLORS.Danger)
local policeCount = label(bottomRight, "Police", "Police: 0", UDim2.fromOffset(10, 76), UDim2.new(1, -16, 0, 22), 14, COLORS.Police)
local hintLabel = label(bottomRight, "Hint", "Protect the civilians", UDim2.fromOffset(10, 100), UDim2.new(1, -16, 0, 24), 12, COLORS.Accent, Enum.Font.GothamMedium)

local crosshair = Instance.new("Frame")
crosshair.Name = "Crosshair"
crosshair.Size = UDim2.fromOffset(18, 18)
crosshair.Position = UDim2.new(0.5, -9, 0.5, -9)
crosshair.BackgroundTransparency = 1
crosshair.Parent = gui
local function crossLine(size, position)
    local value = Instance.new("Frame")
    value.Size = size
    value.Position = position
    value.BackgroundColor3 = COLORS.Accent
    value.BorderSizePixel = 0
    value.Parent = crosshair
end
crossLine(UDim2.fromOffset(2, 8), UDim2.new(0.5, -1, 0, 0))
crossLine(UDim2.fromOffset(2, 8), UDim2.new(0.5, -1, 1, -8))
crossLine(UDim2.fromOffset(8, 2), UDim2.new(0, 0, 0.5, -1))
crossLine(UDim2.fromOffset(8, 2), UDim2.new(1, -8, 0.5, -1))
local dot = Instance.new("Frame")
dot.Size = UDim2.fromOffset(3, 3)
dot.Position = UDim2.new(0.5, -1.5, 0.5, -1.5)
dot.BackgroundColor3 = Color3.new(1, 1, 1)
dot.BorderSizePixel = 0
dot.Parent = crosshair
corner(dot, 2)

local impactFlash = Instance.new("Frame")
impactFlash.Name = "ImpactFlash"
impactFlash.Size = UDim2.fromScale(1, 1)
impactFlash.BackgroundColor3 = COLORS.Accent
impactFlash.BackgroundTransparency = 1
impactFlash.ZIndex = 10
impactFlash.Parent = gui

local compactLayout = false
local viewportConnection
local function applyLayout()
    local camera = workspace.CurrentCamera
    if not camera then return end
    local viewport = camera.ViewportSize
    compactLayout = viewport.X <= 720 or (UserInputService.TouchEnabled and viewport.X <= 1000)
    if compactLayout then
        local available = math.max(260, viewport.X - 24)
        local gap = 6
        local leftWidth = math.floor((available - gap) * 0.55)
        local rightWidth = available - gap - leftWidth

        topBar.Size = UDim2.new(0.84, 0, 0, 38)
        topBar.Position = UDim2.new(0.08, 0, 0, 8)
        strategyLabel.Position = UDim2.fromOffset(10, 0)
        strategyLabel.Size = UDim2.new(0.55, 0, 1, 0)
        strategyLabel.TextSize = 11
        threatBg.Position = UDim2.new(0.62, 0, 0.5, -4)
        threatBg.Size = UDim2.new(0.34, 0, 0, 9)

        bottomLeft.AnchorPoint = Vector2.new(0, 1)
        bottomLeft.Size = UDim2.fromOffset(leftWidth, 98)
        bottomLeft.Position = UDim2.new(0, 8, 1, -138)
        healthTitle.Position = UDim2.fromOffset(10, 4)
        healthTitle.Size = UDim2.new(1, -16, 0, 18)
        healthTitle.TextSize = 10
        healthBg.Position = UDim2.fromOffset(10, 25)
        healthBg.Size = UDim2.new(1, -20, 0, 15)
        healthText.TextSize = 10
        weaponLabel.Position = UDim2.fromOffset(10, 47)
        weaponLabel.Size = UDim2.new(1, -16, 0, 20)
        weaponLabel.TextSize = 12
        categoryLabel.Position = UDim2.fromOffset(10, 72)
        categoryLabel.Size = UDim2.new(1, -16, 0, 17)
        categoryLabel.TextSize = 10

        bottomRight.AnchorPoint = Vector2.new(1, 1)
        bottomRight.Size = UDim2.fromOffset(rightWidth, 114)
        bottomRight.Position = UDim2.new(1, -8, 1, -138)
        districtTitle.Position = UDim2.fromOffset(8, 4)
        districtTitle.Size = UDim2.new(1, -12, 0, 18)
        districtTitle.TextSize = 10
        citizenCount.Position = UDim2.fromOffset(8, 26)
        citizenCount.Size = UDim2.new(1, -12, 0, 18)
        citizenCount.TextSize = 11
        banditCount.Position = UDim2.fromOffset(8, 45)
        banditCount.Size = UDim2.new(1, -12, 0, 18)
        banditCount.TextSize = 11
        policeCount.Position = UDim2.fromOffset(8, 64)
        policeCount.Size = UDim2.new(1, -12, 0, 18)
        policeCount.TextSize = 11
        hintLabel.Position = UDim2.fromOffset(8, 84)
        hintLabel.Size = UDim2.new(1, -12, 0, 26)
        hintLabel.TextSize = 9
        hintLabel.TextWrapped = true
    else
        topBar.Size = UDim2.new(0.42, 0, 0, 42)
        topBar.Position = UDim2.new(0.29, 0, 0, 12)
        strategyLabel.Position = UDim2.fromOffset(12, 0)
        strategyLabel.Size = UDim2.new(0.55, 0, 1, 0)
        strategyLabel.TextSize = 15
        threatBg.Position = UDim2.new(0.58, 0, 0.5, -5)
        threatBg.Size = UDim2.new(0.38, 0, 0, 10)

        bottomLeft.AnchorPoint = Vector2.zero
        bottomLeft.Size = UDim2.fromOffset(280, 110)
        bottomLeft.Position = UDim2.new(0, 18, 1, -130)
        healthTitle.Position = UDim2.fromOffset(12, 8)
        healthTitle.Size = UDim2.new(1, -20, 0, 22)
        healthTitle.TextSize = 13
        healthBg.Position = UDim2.fromOffset(12, 34)
        healthBg.Size = UDim2.new(1, -24, 0, 18)
        healthText.TextSize = 11
        weaponLabel.Position = UDim2.fromOffset(12, 62)
        weaponLabel.Size = UDim2.new(1, -20, 0, 28)
        weaponLabel.TextSize = 15
        categoryLabel.Position = UDim2.fromOffset(12, 88)
        categoryLabel.Size = UDim2.new(1, -20, 0, 18)
        categoryLabel.TextSize = 12

        bottomRight.AnchorPoint = Vector2.zero
        bottomRight.Size = UDim2.fromOffset(220, 130)
        bottomRight.Position = UDim2.new(1, -240, 1, -150)
        districtTitle.Position = UDim2.fromOffset(10, 6)
        districtTitle.Size = UDim2.new(1, -16, 0, 22)
        districtTitle.TextSize = 13
        citizenCount.Position = UDim2.fromOffset(10, 32)
        citizenCount.Size = UDim2.new(1, -16, 0, 22)
        citizenCount.TextSize = 14
        banditCount.Position = UDim2.fromOffset(10, 54)
        banditCount.Size = UDim2.new(1, -16, 0, 22)
        banditCount.TextSize = 14
        policeCount.Position = UDim2.fromOffset(10, 76)
        policeCount.Size = UDim2.new(1, -16, 0, 22)
        policeCount.TextSize = 14
        hintLabel.Position = UDim2.fromOffset(10, 100)
        hintLabel.Size = UDim2.new(1, -16, 0, 24)
        hintLabel.TextSize = 12
        hintLabel.TextWrapped = false
    end
end

local function bindCamera()
    if viewportConnection then
        viewportConnection:Disconnect()
        viewportConnection = nil
    end
    local camera = workspace.CurrentCamera
    if camera then
        viewportConnection = camera:GetPropertyChangedSignal("ViewportSize"):Connect(applyLayout)
    end
    applyLayout()
end
workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(bindCamera)
bindCamera()

local function npcFolder()
    local world = workspace:FindFirstChild("VioletDistrictWorld")
    return world and world:FindFirstChild("NPCs")
end

local function updateHealth()
    local character = player.Character
    local humanoid = character and character:FindFirstChildOfClass("Humanoid")
    if not humanoid then
        healthFill.Size = UDim2.new(0, 0, 1, 0)
        healthText.Text = "0 / 100"
        return
    end
    local ratio = math.clamp(humanoid.Health / math.max(humanoid.MaxHealth, 1), 0, 1)
    healthFill.Size = UDim2.new(ratio, 0, 1, 0)
    healthFill.BackgroundColor3 = ratio < 0.3 and COLORS.HealthLow or COLORS.Health
    healthText.Text = string.format("%d / %d", math.floor(humanoid.Health), math.floor(humanoid.MaxHealth))
end

local function updateWeapon()
    local character = player.Character
    local tool = character and character:FindFirstChildOfClass("Tool")
    if tool and tool:GetAttribute("WeaponCategory") then
        weaponLabel.Text = "WEAPON: " .. tool.Name
        categoryLabel.Text = "CATEGORY: " .. tostring(tool:GetAttribute("WeaponCategory"))
    else
        weaponLabel.Text = "WEAPON: NONE"
        categoryLabel.Text = "CATEGORY: —"
    end
end

local function updateDistrict()
    local folder = npcFolder()
    if not folder then
        strategyLabel.Text = compactLayout and "TACTIC: STANDBY" or "STRATEGY: STANDBY"
        threatFill.Size = UDim2.new(0, 0, 1, 0)
        citizenCount.Text = "Citizens: —"
        banditCount.Text = "Bandits: —"
        policeCount.Text = "Police: —"
        return
    end

    local strategy = tostring(folder:GetAttribute("GlobalStrategy") or "PATROL")
    if compactLayout then
        local names = { EVACUATE = "EVAC", BANDIT_PRESSURE = "PRESSURE" }
        strategyLabel.Text = "TACTIC: " .. (names[strategy] or strategy)
    else
        strategyLabel.Text = "STRATEGY: " .. strategy
    end

    local citizens, bandits, police = 0, 0, 0
    for _, model in ipairs(folder:GetChildren()) do
        local humanoid = model:FindFirstChildOfClass("Humanoid")
        if humanoid and humanoid.Health > 0 then
            local archetype = model:GetAttribute("Archetype")
            if archetype == "Citizen" then
                citizens += 1
            elseif archetype == "Bandit" then
                bandits += 1
            elseif archetype == "Police" then
                police += 1
            end
        end
    end
    citizenCount.Text = "Citizens: " .. citizens
    banditCount.Text = "Bandits: " .. bandits
    policeCount.Text = "Police: " .. police

    local threat = math.clamp(bandits / math.max(Config.NPC.Bandits or 6, 1), 0, 1)
    threatFill.Size = UDim2.new(threat, 0, 1, 0)
    threatFill.BackgroundColor3 = threat > 0.6 and COLORS.Danger or (threat > 0.3 and Color3.fromRGB(230, 160, 60) or COLORS.Health)

    if strategy == "EVACUATE" or strategy == "PROTECT" then
        hintLabel.Text = "Shield civilians • push bandits"
    elseif strategy == "INTERCEPT" or strategy == "BANDIT_PRESSURE" then
        hintLabel.Text = "Engage nearby threats"
    elseif strategy == "REGROUP" then
        hintLabel.Text = "Fall back and recover"
    else
        hintLabel.Text = "Patrol and protect the town"
    end
end

local lastFastUpdate, lastDistrictUpdate = 0, 0
RunService.RenderStepped:Connect(function()
    local now = os.clock()
    if now - lastFastUpdate >= 0.15 then
        lastFastUpdate = now
        updateHealth()
        updateWeapon()
    end
    if now - lastDistrictUpdate >= 0.7 then
        lastDistrictUpdate = now
        updateDistrict()
    end
end)

player.CharacterAdded:Connect(function()
    task.wait(0.4)
    updateHealth()
    updateWeapon()
end)

local remotes = ReplicatedStorage:FindFirstChild("Remotes")
local impactRemote = remotes and remotes:FindFirstChild("ImpactFeedback")
if impactRemote then
    impactRemote.OnClientEvent:Connect(function()
        impactFlash.BackgroundTransparency = 0.75
        TweenService:Create(impactFlash, TweenInfo.new(0.25), { BackgroundTransparency = 1 }):Play()
    end)
end

print("[VioletDistrict] Responsive HUD online")