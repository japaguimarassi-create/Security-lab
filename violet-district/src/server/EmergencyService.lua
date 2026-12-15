local ReplicatedStorage = game:GetService("ReplicatedStorage")
local PathfindingService = game:GetService("PathfindingService")
local Config = require(ReplicatedStorage.Shared.Config)

local EmergencyService = {}
local activePatients = setmetatable({}, { __mode = "k" })
local beginRescue

local INJURY_THRESHOLD = 38
local RESCUE_DISTANCE = 110
local RESCUE_TIMEOUT = 75
local RETRY_DELAY = 18
local MAX_RESCUE_ATTEMPTS = 4
local ROAD_START_OFFSET = -220
local ROAD_END_OFFSET = 220
local ROAD_BYPASS_OFFSET = 76

local function getHumanoid(model)
    return model and model:FindFirstChildOfClass("Humanoid")
end

local function getRoot(model)
    return model and model:FindFirstChild("HumanoidRootPart")
end

local function alive(model)
    local humanoid = getHumanoid(model)
    return model and model.Parent and humanoid and humanoid.Health > 0 and getRoot(model)
end

local function showStatus(model, message, color, duration)
    local root = getRoot(model)
    if not root then return end

    local previous = root:FindFirstChild("EmergencyStatus")
    if previous then previous:Destroy() end

    local gui = Instance.new("BillboardGui")
    gui.Name = "EmergencyStatus"
    gui.Size = UDim2.fromOffset(205, 40)
    gui.StudsOffset = Vector3.new(0, 4.5, 0)
    gui.AlwaysOnTop = true
    gui.MaxDistance = 100
    gui.Adornee = root
    gui.Parent = root

    local label = Instance.new("TextLabel")
    label.Size = UDim2.fromScale(1, 1)
    label.BackgroundColor3 = Color3.fromRGB(22, 26, 36)
    label.BackgroundTransparency = 0.08
    label.BorderSizePixel = 0
    label.TextColor3 = color
    label.Text = message
    label.TextScaled = true
    label.Font = Enum.Font.GothamBold
    label.Parent = gui

    local corner = Instance.new("UICorner")
    corner.CornerRadius = UDim.new(0, 8)
    corner.Parent = label

    task.delay(duration or 3, function()
        if gui.Parent then gui:Destroy() end
    end)
end

local function nearestRescuer(patient, folder)
    local patientRoot = getRoot(patient)
    if not patientRoot then return nil end

    local best, bestDistance
    local priority = { "Citizen", "Police" }
    for _, archetype in ipairs(priority) do
        for _, candidate in ipairs(folder:GetChildren()) do
            if candidate ~= patient
                and candidate:GetAttribute("Archetype") == archetype
                and not candidate:GetAttribute("EmergencyBusy")
                and not candidate:GetAttribute("Injured")
                and alive(candidate)
                and getHumanoid(candidate).Health > INJURY_THRESHOLD then
                local root = getRoot(candidate)
                local distance = (root.Position - patientRoot.Position).Magnitude
                if distance <= RESCUE_DISTANCE and (not bestDistance or distance < bestDistance) then
                    best, bestDistance = candidate, distance
                end
            end
        end
        if best then return best end
    end
    return nil
end

local function moveModel(model, destination, speed, patient, timeout)
    local root = getRoot(model)
    local patientRoot = patient and getRoot(patient)
    if not root then return false end

    local waypoints = {}
    local path = PathfindingService:CreatePath({
        AgentRadius = 2.5,
        AgentHeight = 5,
        AgentCanJump = false,
        WaypointSpacing = 7,
    })
    local computed = pcall(function()
        path:ComputeAsync(root.Position, destination)
    end)

    if computed and path.Status == Enum.PathStatus.Success then
        for _, waypoint in ipairs(path:GetWaypoints()) do
            table.insert(waypoints, waypoint.Position)
        end
    else
        table.insert(waypoints, destination)
    end

    local started = os.clock()
    for _, waypoint in ipairs(waypoints) do
        while model.Parent and (root.Position - waypoint).Magnitude > 2.5 do
            if not alive(model) or (patient and not alive(patient)) then return false end
            local offset = waypoint - root.Position
            local planar = Vector3.new(offset.X, 0, offset.Z)
            if planar.Magnitude > 0.15 then
                local distance = math.min(speed * 0.12, planar.Magnitude)
                local nextPosition = root.Position + planar.Unit * distance
                root.CFrame = CFrame.lookAt(nextPosition, nextPosition + planar.Unit)
                if patientRoot then
                    patientRoot.CFrame = root.CFrame * CFrame.new(0, 0, -3.5)
                end
            end
            if os.clock() - started > (timeout or RESCUE_TIMEOUT) then return false end
            task.wait(0.12)
        end
    end

    return alive(model) and (not patient or alive(patient))
end

local function makeAmbulance(parent, routeX, startZ)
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
        object.TopSurface = Enum.SurfaceType.Smooth
        object.BottomSurface = Enum.SurfaceType.Smooth
        object.Parent = model
        return object
    end

    local chassis = part("Chassis", Vector3.new(9, 2.2, 18), Vector3.new(0, 3.3, 0), Color3.fromRGB(238, 241, 245))
    model.PrimaryPart = chassis
    part("Cabin", Vector3.new(8.2, 3.5, 7), Vector3.new(0, 5.7, 4.2), Color3.fromRGB(248, 249, 250))
    part("Windshield", Vector3.new(7.2, 2.1, 0.18), Vector3.new(0, 5.9, 7.78), Color3.fromRGB(80, 155, 190), Enum.Material.Glass)
    part("RearWindow", Vector3.new(7.2, 2.1, 0.18), Vector3.new(0, 5.9, -3.78), Color3.fromRGB(80, 155, 190), Enum.Material.Glass)
    part("RedStripeLeft", Vector3.new(0.12, 0.9, 17), Vector3.new(-4.56, 3.8, 0), Color3.fromRGB(210, 45, 55), Enum.Material.Neon)
    part("RedStripeRight", Vector3.new(0.12, 0.9, 17), Vector3.new(4.56, 3.8, 0), Color3.fromRGB(210, 45, 55), Enum.Material.Neon)
    part("MedicalCross", Vector3.new(0.2, 2.8, 2.8), Vector3.new(-4.7, 5.2, -1), Color3.fromRGB(210, 45, 55), Enum.Material.Neon)
    part("RoofLightBar", Vector3.new(6, 0.6, 1.5), Vector3.new(0, 7.65, 4), Color3.fromRGB(35, 90, 210), Enum.Material.Neon)

    for _, x in ipairs({ -3.1, 3.1 }) do
        for _, z in ipairs({ -6, 6 }) do
            local wheel = part("Wheel", Vector3.new(1.2, 2.3, 2.3), Vector3.new(x, 2.1, z), Color3.fromRGB(28, 30, 34), Enum.Material.Rubber)
            wheel.Shape = Enum.PartType.Cylinder
            wheel.CFrame *= CFrame.Angles(0, 0, math.rad(90))
        end
    end

    local redBeacon = part("RedBeacon", Vector3.new(1.4, 0.7, 1.2), Vector3.new(-2, 8, 4), Color3.fromRGB(230, 45, 55), Enum.Material.Neon)
    local blueBeacon = part("BlueBeacon", Vector3.new(1.4, 0.7, 1.2), Vector3.new(2, 8, 4), Color3.fromRGB(45, 105, 245), Enum.Material.Neon)
    part("FrontBumper", Vector3.new(9.2, 0.7, 0.8), Vector3.new(0, 2.5, 9.1), Color3.fromRGB(65, 68, 74), Enum.Material.Metal)

    model.Parent = parent
    model:PivotTo(CFrame.new(routeX, 3.3, startZ))

    task.spawn(function()
        while model.Parent do
            redBeacon.Transparency = 0
            blueBeacon.Transparency = 0.7
            task.wait(0.22)
            if not model.Parent then break end
            redBeacon.Transparency = 0.7
            blueBeacon.Transparency = 0
            task.wait(0.22)
        end
    end)

    return model
end

local function moveAmbulance(ambulance, fromX, toX, fromZ, toZ, speed)
    local distance = math.abs(toZ - fromZ) + math.abs(toX - fromX)
    local steps = math.max(1, math.ceil(distance / speed))
    for index = 1, steps do
        if not ambulance.Parent then return false end
        local alpha = index / steps
        local x = fromX + (toX - fromX) * alpha
        local z = fromZ + (toZ - fromZ) * alpha
        local direction = Vector3.new(toX - fromX, 0, toZ - fromZ)
        local facing = direction.Magnitude > 0.1 and direction.Unit or Vector3.new(0, 0, 1)
        ambulance:PivotTo(CFrame.lookAt(Vector3.new(x, 3.3, z), Vector3.new(x, 3.3, z) + facing))
        task.wait(0.035)
    end
    return true
end

local function loadPatient(patient, ambulance)
    local patientRoot = getRoot(patient)
    local humanoid = getHumanoid(patient)
    if not patientRoot or not humanoid or humanoid.Health <= 0 then return false end

    patientRoot.Anchored = false
    patientRoot.CFrame = ambulance.PrimaryPart.CFrame * CFrame.new(0, 1.3, -2)
    patient.Parent = ambulance

    for _, item in ipairs(patient:GetDescendants()) do
        if item:IsA("BasePart") then
            item.CanCollide = false
            item.CanTouch = false
            item.CanQuery = false
            item.Massless = true
        end
    end

    local weld = Instance.new("WeldConstraint")
    weld.Name = "PatientTransportWeld"
    weld.Part0 = ambulance.PrimaryPart
    weld.Part1 = patientRoot
    weld.Parent = patientRoot
    return true
end

local function resetRescue(patient, rescuer, retry)
    if rescuer and rescuer.Parent then
        rescuer:SetAttribute("EmergencyBusy", false)
        rescuer:SetAttribute("EmergencyTask", nil)
    end
    if patient and patient.Parent then
        patient:SetAttribute("EmergencyBusy", false)
        patient:SetAttribute("EmergencyRequested", false)
        patient:SetAttribute("EmergencyState", retry and "WAITING_FOR_HELP" or nil)
    end
    activePatients[patient] = nil

    if retry and patient and patient.Parent then
        local attempts = (patient:GetAttribute("EmergencyAttempts") or 0) + 1
        patient:SetAttribute("EmergencyAttempts", attempts)
        if attempts < MAX_RESCUE_ATTEMPTS then
            task.delay(RETRY_DELAY, function()
                local humanoid = getHumanoid(patient)
                if patient.Parent and humanoid and humanoid.Health > 0 and humanoid.Health <= INJURY_THRESHOLD then
                    beginRescue(patient, patient.Parent)
                end
            end)
        end
    end
end

beginRescue = function(patient, folder)
    if activePatients[patient] or not alive(patient) then return end
    local humanoid = getHumanoid(patient)
    if humanoid.Health > INJURY_THRESHOLD then return end

    activePatients[patient] = true
    patient:SetAttribute("Injured", true)
    local rescuer = nearestRescuer(patient, folder)
    if not rescuer then
        resetRescue(patient, nil, true)
        return
    end

    local patientRoot = getRoot(patient)
    local town = Config.World.TownOrigin
    local side = patientRoot.Position.X >= town.X and 1 or -1
    local curbX = town.X + side * 72
    local routeX = town.X + side * ROAD_BYPASS_OFFSET
    local pickupZ = math.clamp(patientRoot.Position.Z, town.Z + ROAD_START_OFFSET + 12, town.Z + ROAD_END_OFFSET - 12)

    patient:SetAttribute("EmergencyBusy", true)
    patient:SetAttribute("EmergencyRequested", true)
    patient:SetAttribute("EmergencyState", "CALLING")
    patient:SetAttribute("Injured", true)
    showStatus(patient, "INJURED", Color3.fromRGB(245, 105, 115), 6)
    rescuer:SetAttribute("EmergencyBusy", true)
    rescuer:SetAttribute("EmergencyTask", "CALL_AMBULANCE")
    showStatus(rescuer, "CALLING AMBULANCE", Color3.fromRGB(255, 218, 110), 4)

    task.spawn(function()
        local ambulance
        local success, failure = pcall(function()
            if not moveModel(rescuer, patientRoot.Position, 8, nil, 25) then
                error("rescuer could not reach patient")
            end

            patient:SetAttribute("EmergencyState", "BEING_ESCORTED")
            rescuer:SetAttribute("EmergencyTask", "ESCORT_INJURED")
            if not moveModel(rescuer, Vector3.new(curbX, patientRoot.Position.Y, pickupZ), 7, patient, 35) then
                error("escort interrupted")
            end

            patient:SetAttribute("EmergencyState", "WAITING_FOR_AMBULANCE")
            rescuer:SetAttribute("EmergencyTask", "WAIT_FOR_AMBULANCE")
            showStatus(patient, "WAITING FOR AMBULANCE", Color3.fromRGB(120, 220, 255), 5)
            showStatus(rescuer, "AMBULANCE ON THE WAY", Color3.fromRGB(120, 220, 255), 5)

            local startZ = town.Z + ROAD_START_OFFSET
            local endZ = town.Z + ROAD_END_OFFSET
            ambulance = makeAmbulance(folder.Parent, routeX, startZ)

            if not moveAmbulance(ambulance, routeX, routeX, startZ, pickupZ, 2.2) then
                error("ambulance route interrupted")
            end
            if not moveAmbulance(ambulance, routeX, curbX, pickupZ, pickupZ, 1.8) then
                error("ambulance could not reach curb")
            end

            task.wait(1.5)
            if not alive(patient) or not loadPatient(patient, ambulance) then
                error("patient unavailable for loading")
            end
            patient:SetAttribute("EmergencyState", "TRANSPORTING")
            rescuer:SetAttribute("EmergencyTask", "AMBULANCE_DEPARTED")
            showStatus(rescuer, "PATIENT IN AMBULANCE", Color3.fromRGB(120, 230, 170), 3)

            task.wait(1)
            if not moveAmbulance(ambulance, curbX, routeX, pickupZ, pickupZ, 1.8) then
                error("ambulance could not rejoin avenue")
            end
            if not moveAmbulance(ambulance, routeX, routeX, pickupZ, endZ, 2.8) then
                error("ambulance departure interrupted")
            end
        end)

        if ambulance and ambulance.Parent then ambulance:Destroy() end
        if success and patient.Parent then patient:Destroy() end
        resetRescue(patient, rescuer, not success)
        if not success then
            warn("Violet District emergency rescue failed:", failure)
        end
    end)
end

local function monitorNPC(model, folder)
    local humanoid = getHumanoid(model)
    if not humanoid or model:GetAttribute("EmergencyMonitorConnected") then return end
    model:SetAttribute("EmergencyMonitorConnected", true)

    humanoid.HealthChanged:Connect(function(health)
        if health > INJURY_THRESHOLD and model:GetAttribute("EmergencyState") == "WAITING_FOR_HELP" then
            model:SetAttribute("Injured", false)
            model:SetAttribute("EmergencyState", nil)
            model:SetAttribute("EmergencyAttempts", 0)
            model:SetAttribute("EmergencyRequested", false)
            return
        end
        if health <= 0 or health > INJURY_THRESHOLD or activePatients[model] then return end
        if model:GetAttribute("EmergencyState") == "TRANSPORTING" then return end
        beginRescue(model, folder)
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
