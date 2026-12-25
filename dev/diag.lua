-- 開発用: 席の数・骨・動きの有無・頭の位置・飛んでいる間の速さと傾きを、サーバーのログに出す
local MODEL = `ahiru_n56_helcopter`
local function pose(ped)
    for _, base in ipairs({ Config.Pose.air, Config.Pose.ground }) do
        for n = 0, 20 do if IsEntityPlayingAnim(ped, Config.Pose.dict, base .. n, 3) then return base .. n end end
    end
    return 'none'
end
local function send(m) TriggerServerEvent('helcopter:diag', m) end

CreateThread(function()
    Wait(4000)
    for _, d in ipairs({ 'pickup_object', 'veh@common@fp_helmet@', Config.Pose.dict }) do send(('anim %s = %s'):format(d, tostring(DoesAnimDictExist(d)))) end
    local last = 0
    while true do
        local ped = PlayerPedId()
        local veh = GetVehiclePedIsIn(ped, false)
        if veh ~= 0 and GetEntityModel(veh) == MODEL then
            if veh ~= last then
                last = veh
                send(('wheels=%s seats=%s class=%s heli=%s engine=%s'):format(GetVehicleNumberOfWheels(veh), GetVehicleModelNumberOfSeats(MODEL), GetVehicleClass(veh), tostring(IsThisModelAHeli(MODEL)), tostring(GetIsVehicleEngineRunning(veh))))
                for _, b in ipairs({ 'seat_dside_f', 'rotor_main', 'rotor_rear', 'taillight_l' }) do send(('bone %s = %s'):format(b, GetEntityBoneIndexByName(veh, b))) end
            end
            local h, r = GetOffsetFromEntityGivenWorldCoords(veh, GetPedBoneCoords(ped, 31086, 0.0, 0.0, 0.0)), GetEntityRotation(veh, 2)
            local f = GetOffsetFromEntityGivenWorldCoords(veh, GetPedBoneCoords(ped, 14201, 0.0, 0.0, 0.0))
            send(('head=(%.2f %.2f %.2f) foot=(%.2f %.2f %.2f) speed=%.0f up=%.1f high=%.1f pitch=%.0f roll=%.0f eng=%s health=%.0f/%.0f anim=%s up_key=%.1f cam=%.1f mode=%s'):format(h.x, h.y, h.z, f.x, f.y, f.z,
                GetEntitySpeed(veh) * 3.6, GetEntityVelocity(veh).z, GetEntityHeightAboveGround(veh), r.x, r.y, tostring(GetIsVehicleEngineRunning(veh)), GetVehicleEngineHealth(veh), GetVehicleBodyHealth(veh),
                pose(ped), GetControlNormal(0, 87), #(GetGameplayCamCoord() - GetEntityCoords(veh)), GetFollowVehicleCamViewMode()))
        else
            last = 0
        end
        Wait(1000)
    end
end)
