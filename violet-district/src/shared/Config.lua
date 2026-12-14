local Config = {}

Config.World = {
    ArenaOrigin = Vector3.new(0, 0, 0),
    TownOrigin = Vector3.new(0, 0, 900),
    ArenaSize = Vector3.new(360, 2, 360),
    TownSize = Vector3.new(420, 2, 420),
    BridgeWidth = 24,
    BridgeLength = 520,
    CityPlaceId = 0,
}

Config.NPC = {
    Citizens = 18,
    Bandits = 6,
    Police = 5,
    CitizenFleeChance = 0.60,
    BanditAggressionChance = 0.45,
    DetectionRadius = 70,
    DecisionInterval = 1.1,
}

Config.Visuals = {
    DefaultImpactColor = Color3.fromRGB(151, 65, 220),
    ImpactLifetime = 0.35,
}

Config.Training = {
    Width = 20000,
    Depth = 20,
    Episodes = 640,
    StepsPerEpisode = 12,
    Seed = 41721,
    Architecture = "circular-3-neighbor-shared-kernel",
    RuntimeHiddenUnits = 32,
}

Config.Monetization = {
    GamePasses = { ColorStudio = 0, Supporter = 0, VFXCollection = 0 },
    DeveloperProducts = { ExtraColorSlot = 0, PaletteExpansion = 0 },
    Badges = {
        FirstCombat = 0, FirstCrossing = 0, CityArrival = 0, Survivor = 0,
        CivilianProtector = 0, GangHunter = 0, Peacekeeper = 0, SimulationMaster = 0,
    },
}

Config.Palettes = {
    Violet = Color3.fromRGB(151, 65, 220),
    Crimson = Color3.fromRGB(220, 55, 75),
    Azure = Color3.fromRGB(55, 145, 235),
    Emerald = Color3.fromRGB(55, 190, 125),
    Gold = Color3.fromRGB(235, 185, 55),
    Cyan = Color3.fromRGB(45, 205, 215),
    Rose = Color3.fromRGB(235, 105, 175),
}

Config.Weapons = {
    Melee = {
        "ImpactBaton", "Tonfa", "KineticGauntlet", "KineticHammer", "EnergyShield",
        "PlasmaBlade", "PulseStaff", "MagneticWhip", "ShockGlove", "EnergySword",
    },
    Firearms = {
        "PulsePistol", "BurstPistol", "PulseSMG", "PulseCarbine", "PulseRifle",
        "EnergyScattergun", "PrecisionPulse", "Repeater", "WaveLauncher", "OrbLauncher",
    },
    Medicine = {
        "Defibrillator", "SleepSerum", "Adrenaline", "MedicalKit", "Bandage",
        "Antidote", "Stimulant", "CalmingFoam", "MedicalBarrier", "RecoveryInjection",
    },
}

return Config
