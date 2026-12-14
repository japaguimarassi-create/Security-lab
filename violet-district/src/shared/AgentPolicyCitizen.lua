local Policy = {}
Policy.Actions = { "approach", "retreat", "strafe_left", "strafe_right", "interact", "recover" }
function Policy.Predict(features)
    return 2
end
return Policy
