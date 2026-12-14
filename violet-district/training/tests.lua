local Sim = dofile("violet-district/training/sim.lua")
local a = Sim.run(250, 12345)
local b = Sim.run(250, 12345)
assert(a.episodes == 250, "episode count mismatch")
assert(a.citizenFlees + a.citizenDoesNotFlee > 0, "citizen behavior was not exercised")
assert(a.banditAttacks >= 0 and a.policeResponses >= 0, "NPC metric invalid")
assert(a.totalReward == b.totalReward, "seeded simulation must be deterministic")
for state = 1, 3 do assert(#a.policy[state] == 4, "policy action count mismatch") end
print("PASS: deterministic simulation, three archetypes, four actions, policy table.")
