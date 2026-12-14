local Policy = {}

function Policy.Predict(features)
    local distance = tonumber(features[3]) or 1
    local health = tonumber(features[4]) or 1
    local stamina = tonumber(features[5]) or 1
    if health < 0.22 or stamina < 0.12 then return 6 end
    if (tonumber(features[19]) or 0) > 0.5 then return 2 end
    if distance < 0.13 and (tonumber(features[14]) or 0) > 0.5 then return 5 end
    if (tonumber(features[9]) or 0) > 0.38 then
        if (tonumber(features[11]) or 0) <= (tonumber(features[12]) or 0) then return 3 end
        return 4
    end
    return 1
end

Policy.Actions = { "approach", "retreat", "strafe_left", "strafe_right", "interact", "recover" }
Policy.Architecture = { Inputs = 24, Hidden = 32, Outputs = 6, Mode = "bootstrap" }

return Policy
