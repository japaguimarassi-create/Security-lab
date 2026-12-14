local Policy = {}
Policy.Actions = { "PATROL", "EVACUATE", "INTERCEPT", "PROTECT", "BANDIT_PRESSURE", "REGROUP" }
Policy.Architecture = { Inputs = 24, Hidden = 32, Outputs = 6 }
function Policy.Predict(features)
    return 1
end
return Policy
