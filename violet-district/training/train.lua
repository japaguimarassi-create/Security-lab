local Sim = dofile("violet-district/training/sim.lua")
local episodes = tonumber(arg and arg[1]) or 20000
local result = Sim.run(episodes, 41721)

local output = "violet-district/training/artifacts/policy.txt"
local file = assert(io.open(output, "w"))
file:write("Violet District baseline policy\n")
file:write("episodes=", result.episodes, "\n")
file:write("citizen_flees=", result.citizenFlees, "\n")
file:write("citizen_does_not_flee=", result.citizenDoesNotFlee, "\n")
file:write("bandit_attacks=", result.banditAttacks, "\n")
file:write("police_responses=", result.policeResponses, "\n")
file:write("successful_hits=", result.successfulHits, "\n")
file:write("total_reward=", string.format("%.6f", result.totalReward), "\n")
for state, actions in ipairs(result.policy) do
    file:write("state_", state, "=")
    for index, value in ipairs(actions) do
        if index > 1 then file:write(",") end
        file:write(string.format("%.8f", value))
    end
    file:write("\n")
end
file:close()

print("Training complete:", episodes, "episodes")
print("Policy artifact:", output)
print("Reward:", string.format("%.3f", result.totalReward))
