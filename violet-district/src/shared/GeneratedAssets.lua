local Assets = {
    PreferredProvider = "Tripo",
    Buildings = {
        TownHall = { Meshy = 0, Tripo = 0 },
        PoliceHeadquarters = { Meshy = 0, Tripo = 0 },
        MedicalClinic = { Meshy = 0, Tripo = 0 },
        MarketHall = { Meshy = 0, Tripo = 0 },
        WestApartments = { Meshy = 0, Tripo = 0 },
        EastWarehouse = { Meshy = 0, Tripo = 0 },
        BanditHideout = { Meshy = 0, Tripo = 0 },
        ArenaTower = { Meshy = 0, Tripo = 0 },
    },
}

function Assets.GetAssetId(name)
    local entry = Assets.Buildings[name]
    if not entry then
        return nil
    end

    local preferred = entry[Assets.PreferredProvider]
    if type(preferred) == "number" and preferred > 0 then
        return preferred
    end

    local alternate = Assets.PreferredProvider == "Tripo" and entry.Meshy or entry.Tripo
    if type(alternate) == "number" and alternate > 0 then
        return alternate
    end

    return nil
end

return Assets
