local Citizen = require(script.Parent.AgentPolicyCitizen)
local Bandit = require(script.Parent.AgentPolicyBandit)
local Police = require(script.Parent.AgentPolicyPolice)

local Policies = {
    Citizen = Citizen,
    Bandit = Bandit,
    Police = Police,
}

function Policies.Predict(kind, features)
    local policy = Policies[kind] or Policies.Citizen
    return policy.Predict(features)
end

return Policies
