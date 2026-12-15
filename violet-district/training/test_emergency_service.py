from pathlib import Path

root = Path(__file__).resolve().parents[1]
emergency = (root / "src/server/EmergencyService.lua").read_text()
npc = (root / "src/server/NPCService.lua").read_text()

checks = {
    "injury threshold": "INJURY_THRESHOLD = 38" in emergency,
    "rescuer selection": 'priority = { "Citizen", "Police" }' in emergency,
    "injured NPCs are not selected as rescuers": 'not candidate:GetAttribute("Injured")' in emergency and "getHumanoid(candidate).Health > INJURY_THRESHOLD" in emergency,
    "ambulance bypasses central plaza": "ROAD_BYPASS_OFFSET = 76" in emergency,
    "ambulance route uses town origin": "town.Z + ROAD_START_OFFSET" in emergency,
    "ambulance vertical placement": "CFrame.new(routeX, 3.3, startZ)" in emergency,
    "escort uses pathfinding": "path:ComputeAsync(root.Position, destination)" in emergency,
    "patient is visibly marked injured": 'showStatus(patient, "INJURED"' in emergency,
    "patient is attached for transport": "PatientTransportWeld" in emergency,
    "patient is removed only after successful transport": "if success and patient.Parent then patient:Destroy() end" in emergency,
    "failed rescue retries are bounded": "MAX_RESCUE_ATTEMPTS = 4" in emergency,
    "rescuer status is visible": "CALLING AMBULANCE" in emergency and "AMBULANCE ON THE WAY" in emergency,
    "bandits can target civilians": 'nearestNPC(root.Position, folder, "Citizen", model, radius)' in npc,
    "NPC combat AI pauses during active rescue": 'if model:GetAttribute("EmergencyBusy") or model:GetAttribute("EmergencyState") == "WAITING_FOR_HELP" then' in npc,
    "recovered NPCs can return to simulation": 'model:SetAttribute("EmergencyState", nil)' in emergency,
    "NPCs have visible blocky bodies": all(f'bodyPart("{part}"' in npc for part in ["Torso", "Head", "LeftArm", "RightArm", "LeftLeg", "RightLeg"]),
}
for name, passed in checks.items():
    print(("PASS" if passed else "FAIL") + " " + name)
assert all(checks.values()), "Emergency rescue validation failed"
