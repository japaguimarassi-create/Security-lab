local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)

local EmergencyService = {}
local activePatients = {}
local random = Random.new()

local INJURY_THRESHOLD = 38
local RESCUE_DISTANCE = 95
local PICKUP_TIMEOUT = 90
local ROAD_START_OFFSET = -220
local ROAD_END_OFFSET = 220

local function alive(model)
    local humanoid = model and model:FindFirstChildOfClass("Humanoid")
    local root = model and model:FindFirstChild("HumanoidRootPart")
    return humanoid and root and humanoid.Health > 0
end

local function showStatus(model, message, color, duration)
    local root = model and model:FindFirstChild("HumanoidRootPart")
    if not root then return end
    local gui = Instance.new("BillboardGui")
    gui.Name = "EmergencyStatus"
    gui.Size = UDim2.fromOffset(190, 38)
    gui.StudsOffset = Vector3.new(0, 4.2, 0)
    gui.AlwaysOnTop = true
    gui.Adornee = root
    gui.Parent = root
    local label = Instance.new("TextLabel")
    label.Size = UDim2.fromScale(1, 1)
    label.BackgroundColor3 = Color3.fromRGB(25, 29, 39)
    label.BackgroundTransparency = 0.12
    label.TextColor3 = color
    label.Text = message
    label.TextScaled = true
    label.Font = Enum.Font.GothamBold
    label.Parent = gui
    task.delay(duration or 3, function()
        if gui.Parent then gui:Destroy() end
    end)
end

local function nearestRescuer(patient, folder)
    local patientRoot = patient:FindFirstChild("HumanoidRootPart")
    local best, bestDistance
    for _, candidate in ipairs(folder:GetChildren()) do
        if candidate ~= patient and candidate:GetAttribute("Archetype") == "Citizen"
            and not candidate:GetAttribute("EmergencyBusy") and alive(candidate) then
            local root = candidate:FindFirstChild("HumanoidRootPart")
            local distance = (root.Position - patientRoot.Position).Magnitude
            if distance <= RESCUE_DISTANCE and (not bestDistance or distance < bestDistance) then
                best, bestDistance = candidate, distance
            end
        end
    end
    if best then return best end

    for _, candidate in ipairs(folder:GetChildren()) do
        if candidate ~= patient and candidate:GetAttribute("Archetype") == "Police"
            and not candidate:GetAttribute("EmergencyBusy") and alive(candidate) then
            local root = candidate:FindFirstChild("HumanoidRootPart")
            local distance = (root.Position - patientRoot.Position).Magnitude
            if distance <= RESCUE_DISTANCE and (not bestDistance or distance < bestDistance) then
                best, bestDistance = candidate, distance
            end
        end
    end
    return best
end

local function moveNPC(model, destination, speed, patient)
    local root = model:FindFirstChild("HumanoidRootPart")
    local patientRoot = patient and patient:FindFirstChild("HumanoidRootPart")
    local start = os.clock()
    while model.Parent and root and (root.Position - destination).Magnitude > 3 do
        if not alive(model) or (patient and not alive(patient)) then return false end
        local offset = destination - root.Position
        local flat = Vector3.new(offset.X, 0, offset.Z)
        if flat.Magnitude > 0.5 then
            local step = flat.Unit * math.min(speed * 0.12, flat.Magnitude)
            root.Position += step
            root.CFrame = CFrame.lookAt(root.Position, root.Position + flat.Unit)
            if patientRoot then
                patientRoot.CFrame = root.CFrame * CFrame.new(0, 0, -3)
            end
        end
        if os.clock() - start > PICKUP_TIMEOUT then return false end
        task.wait(0.12)
    end
    return true
end

local function makeAmbulance(parent, startZ)
    local model = Instance.new("Model")
    model.Name = "EmergencyAmbulance"
    model:SetAttribute("EmergencyVehicle", true)

    local function part(name, size, offset, color, material)
        local object = Instance.new("Part")
        object.Name = name
        object.Anchored = true
        object.CanCollide = false
        object.CanTouch = false
        object.CanQuery = false
        object.Size = size
        object.CFrame = CFrame.new(offset)
        object.Color = color
        object.Material = material or Enum.Material.SmoothPlastic
        object.Parent = model
        return object
    end

    local chassis = part("Chassis", Vector3.new(9, 2.2, 18), Vector3.new(0, 3.3, 0), Color3.fromRGB(238, 240, 242))
    model.PrimaryPart = chassis
    part("Cabin", Vector3.new(8.2, 3.5, 7), Vector3.new(0, 5.7, 4.2), Color3.fromRGB(245, 247, 248))
    part("Windshield", Vector3.new(7.2, 2.1, 0.18), Vector3.new(0, 5.9, 7.78), Color3.fromRGB(80, 155, 190), Enum.Material.Glass)
    part("RearWindow", Vector3.new(7.2, 2.1, 0.18), Vector3.new(0, 5.9, -3.78), Color3.fromRGB(80, 155, 190), Enum.Material.Glass)
    part("RedStripeLeft", Vector3.new(0.12, 0.9, 17), Vector3.new(-4.56, 3.8, 0), Color3.fromRGB(210, 45, 55), Enum.Material.Neon)
    part("RedStripeRight", Vector3.new(0.12, 0.9, 17), Vector3.new(4.56, 3.8, 0), Color3.fromRGB(210, 45, 55), Enum.Material.Neon)
    part("MedicalCross", Vector3.new(0.2, 2.8, 2.8), Vector3.new(-4.7, 5.2, -1), Color3.fromRGB(210, 45, 55), Enum.Material.Neon)
    part("RoofLightBar", Vector3.new(6, 0.6, 1.5), Vector3.new(0, 7.65, 4), Color3.fromRGB(35, 90, 210), Enum.Material.Neon)
    for _, x in ipairs({-3.1, 3.1}) do
        for _, z in ipairs({-6, 6}) do
            local wheel = part("Wheel", Vector3.new(1.2, 2.3, 2.3), Vector3.new(x, 2.1, z), Color3.fromRGB(28, 30, 34), Enum.Material.Rubber)
            wheel.Shape = Enum.PartType.Cylinder
            wheel.CFrame *= CFrame.Angles(0, 0, math.rad(90))
        end
    end
    local light = part("Beacon", Vector3.new(1.4, 0.7, 1.2), Vector3.new(-2, 8, 4), Color3.fromRGB(45, 105, 245), Enum.Material.Neon)
    local light2 = part("Beacon2", Vector3.new(1.4, 0.7, 1.2), Vector3.new(2, 8, 4), Color3.fromRGB(230, 45, 55), Enum.Material.Neon)
    part("FrontBumper", Vector3.new(9.2, 0.7, 0.8), Vector3.new(0, 2.5, 9.1), Color3.fromRGB(65, 68, 74), Enum.Material.Metal)
    model.Parent = parent
    model:PivotTo(CFrame.new(0, 0, startZ))
    task.spawn(function()
        while model.Parent do
            light.Transparency = 0
            light2.Transparency = 0.65
            task.wait(0.25)
            if not model.Parent then break end
            light.Transparency = 0.65
            light2.Transparency = 0
            task.wait(0.25)
        end
    end)
    return model
end

local function carryPatientIntoAmbulance(patient, ambulance)
    local patientRoot = patient:FindFirstChild("HumanoidRootPart")
    local humanoid = patient:FindFirstChildOfClass("Humanoid")
    if not patientRoot or not humanoid or humanoid.Health <= 0 then return false end

    patientRoot.Anchored = false
    patientRoot.CFrame = ambulance.PrimaryPart.CFrame * CFrame.new(0, 3.2, -2)
    patient.Parent = ambulance
    local weld = Instance.new("WeldConstraint")
    weld.Part0 = ambulance.PrimaryPart
    weld.Part1 = patientRoot
    weld.Parent = patientRoot
    for _, item in ipairs(patient:GetDescendants()) do
        if item:IsA("BasePart") then
            item.CanCollide = false
            item.Massless = true
        end
    end
    return true
end

local function runRescue(patient, folder)
    local rescuer = nearestRescuer(patient, folder)
    if not rescuer then
        activePatients[patient] = nil
        patient:SetAttribute("EmergencyRequested", false)
        return
    end

    local patientRoot = patient:FindFirstChild("HumanoidRootPart")
    local rescuerRoot = rescuer:FindFirstChild("HumanoidRootPart")
    if not patientRoot or not rescuerRoot then return end

    patient:SetAttribute("EmergencyState", "CALLING")
    patient:SetAttribute("EmergencyRequested", true)
    patient:SetAttribute("Injured", true)
    rescuer:SetAttribute("EmergencyBusy", true)
    rescuer:SetAttribute("EmergencyTask", "CALL_AMBULANCE")
    showStatus(rescuer, "CALLING AMBULANCE", Color3.fromRGB(255, 220, 110), 3.5)

    local townOrigin = Config.World.TownOrigin
    local pickupZ = math.clamp(patientRoot.Position.Z, townOrigin.Z - 160, townOrigin.Z + 160)
    local safeSide = patientRoot.Position.X >= townOrigin.X and 18 or -18
    local safePoint = Vector3.new(townOrigin.X + safeSide, patientRoot.Position.Y, pickupZ)

    moveNPC(rescuer, patientRoot.Position, 8)
    if not alive(patient) or not alive(rescuer) then
        rescuer:SetAttribute("EmergencyBusy", false)
        activePatients[patient] = nil
        return
    end

    patient:SetAttribute("EmergencyState", "BEING_ESCORTED")
    rescuer:SetAttribute("EmergencyTask", "ESCORT_INJURED")
    moveNPC(rescuer, safePoint, 7, patient)

    if not alive(patient) or not alive(rescuer) then
        rescuer:SetAttribute("EmergencyBusy", false)
        activePatients[patient] = nil
        return
    end

    patient:SetAttribute("EmergencyState", "WAITING_FOR_AMBULANCE")
    rescuer:SetAttribute("EmergencyTask", "WAIT_FOR_AMBULANCE")
    showStatus(rescuer, "AMBULANCE ON THE WAY", Color3.fromRGB(120, 220, 255), 4)

    local ambulance = makeAmbulance(folder.Parent, townOrigin.Z + ROAD_START_OFFSET)
    local stopZ = pickupZ
    local currentZ = townOrigin.Z + ROAD_START_OFFSET
    while ambulance.Parent and currentZ < stopZ do
        currentZ = math.min(currentZ + 2.2, stopZ)
        ambulance:PivotTo(CFrame.new(townOrigin.X, 0, currentZ))
        task.wait(0.035)
    end
    task.wait(1.4)

    if alive(patient) then
        patient:SetAttribute("EmergencyState", "LOADING")
        carryPatientIntoAmbulance(patient, ambulance)
    end
    task.wait(1.2)

    rescuer:SetAttribute("EmergencyTask", "RETURN_TO_ROUTE")
    local exitZ = townOrigin.Z + ROAD_END_OFFSET
    currentZ = stopZ
    while ambulance.Parent and currentZ < exitZ do
        currentZ = math.min(currentZ + 2.8, exitZ)
        ambulance:PivotTo(CFrame.new(0, 0, currentZ))
        task.wait(0.035)
    end

    if ambulance.Parent then ambulance:Destroy() end
    if patient.Parent then patient:Destroy() end
    if rescuer.Parent then
        rescuer:SetAttribute("EmergencyBusy", false)
        rescuer:SetAttribute("EmergencyTask", nil)
    end
    activePatients[patient] = nil
end

local function monitorNPC(model, folder)
    local humanoid = model:FindFirstChildOfClass("Humanoid")
    if not humanoid then return end
    humanoid.HealthChanged:Connect(function(health)
        if health <= 0 or health > INJURY_THRESHOLD or activePatients[model] then return end
        if model:GetAttribute("EmergencyState") then return end
        activePatients[model] = true
        task.spawn(runRescue, model, folder)
    end)
end

function EmergencyService.Init(folder)
    for _, model in ipairs(folder:GetChildren()) do
        monitorNPC(model, folder)
    end
    folder.ChildAdded:Connect(function(model)
        task.defer(monitorNPC, model, folder)
    end)
end

return EmergencyService
