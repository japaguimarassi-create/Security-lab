local Sim = {}
local function clamp(v, lo, hi) return math.max(lo, math.min(hi, v)) end
local function distance(a, b)
    local dx, dy = a.x - b.x, a.y - b.y
    return math.sqrt(dx * dx + dy * dy)
end
local function stateFor(d)
    if d < 12 then return 1 end
    if d < 30 then return 2 end
    return 3
end
local function newQ() return { {0,0,0,0}, {0,0,0,0}, {0,0,0,0} } end
local function choose(q, state, epsilon)
    if math.random() < epsilon then return math.random(1, 4) end
    local best, value = 1, q[state][1]
    for action = 2, 4 do
        if q[state][action] > value then best, value = action, q[state][action] end
    end
    return best
end
local function move(agent, target, action)
    local dx, dy = target.x - agent.x, target.y - agent.y
    local d = math.sqrt(dx * dx + dy * dy)
    if d > 0 then dx, dy = dx / d, dy / d end
    if action == 1 then
        agent.x, agent.y = agent.x + dx * 4, agent.y + dy * 4
    elseif action == 2 then
        agent.x, agent.y = agent.x - dx * 3, agent.y - dy * 3
    elseif action == 3 and d < 14 then
        target.energy = target.energy - 1
    elseif action == 4 then
        agent.energy = math.min(100, agent.energy + 0.5)
    end
    agent.x, agent.y = clamp(agent.x, 0, 100), clamp(agent.y, 0, 100)
    return distance(agent, target)
end
local function response(kind, npc, player, stats)
    local d = distance(npc, player)
    if kind == "Citizen" then
        if math.random() < 0.60 then
            stats.citizenFlees = stats.citizenFlees + 1
            local dx, dy = npc.x - player.x, npc.y - player.y
            local length = math.max(0.001, math.sqrt(dx * dx + dy * dy))
            npc.x, npc.y = clamp(npc.x + dx / length * 5, 0, 100), clamp(npc.y + dy / length * 5, 0, 100)
        else
            stats.citizenDoesNotFlee = stats.citizenDoesNotFlee + 1
        end
    elseif kind == "Bandit" then
        if d < 22 and math.random() < 0.45 then
            npc.energy = npc.energy - 2
            stats.banditAttacks = stats.banditAttacks + 1
        end
    elseif kind == "Police" and d < 28 then
        npc.energy = npc.energy - 1
        stats.policeResponses = stats.policeResponses + 1
    end
end
function Sim.run(episodes, seed)
    math.randomseed(seed or 41721)
    episodes = episodes or 2000
    local q = newQ()
    local stats = { episodes=episodes, citizenFlees=0, citizenDoesNotFlee=0, banditAttacks=0, policeResponses=0, successfulHits=0, totalReward=0 }
    local alpha, gamma = 0.12, 0.92
    for episode = 1, episodes do
        local player = { x=8, y=8, energy=100 }
        local npc = { x=math.random(20,90), y=math.random(20,90), energy=100 }
        local roll = math.random()
        local kind = roll < 0.68 and "Citizen" or (roll < 0.88 and "Bandit" or "Police")
        local epsilon = math.max(0.04, 0.8 * (1 - episode / episodes))
        for _ = 1, 60 do
            local d = distance(player, npc)
            local state = stateFor(d)
            local action = choose(q, state, epsilon)
            local nextDistance = move(player, npc, action)
            response(kind, npc, player, stats)
            local reward = -0.02
            if action == 1 and nextDistance < d then reward = reward + 0.08 end
            if action == 3 and npc.energy < 100 then reward = reward + 1; stats.successfulHits = stats.successfulHits + 1 end
            local nextState = stateFor(nextDistance)
            local nextBest = math.max(table.unpack(q[nextState]))
            q[state][action] = q[state][action] + alpha * (reward + gamma * nextBest - q[state][action])
            stats.totalReward = stats.totalReward + reward
            if npc.energy <= 0 or player.energy <= 0 then break end
        end
    end
    stats.policy = q
    return stats
end
if arg and arg[0] and arg[0]:match("sim%.lua$") then
    local result = Sim.run(tonumber(arg and arg[1]) or 2000, 41721)
    print("Violet District 2D training baseline")
    print("Episodes:", result.episodes)
    print("Citizen flee:", result.citizenFlees, "non-flee:", result.citizenDoesNotFlee)
    print("Bandit attacks:", result.banditAttacks, "police responses:", result.policeResponses)
    print("Successful hits:", result.successfulHits, "reward:", string.format("%.3f", result.totalReward))
end
return Sim
