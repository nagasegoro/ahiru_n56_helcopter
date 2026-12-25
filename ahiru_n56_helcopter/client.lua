AddTextEntry('HELCOPTER', 'Ahiru N56 Helcopter')
AddTextEntry('HELCOMAKE', 'N.GORO')

local MODEL = `ahiru_n56_helcopter`
local BOTTOM = 0.137           -- 原点からヘルメットの底まで
local FEET = 1.74              -- 原点から足の裏まで
local HEAD_Z = -0.082          -- かぶっている時の、原点から頭の骨までの高さ
local HEAD, HAND_L, HAND_R = 31086, 18905, 57005
local ENTER, EXIT = 23, 75
local PROBE = `prop_golf_ball`
local ANIM = {
    pick = { 'pickup_object', 'pickup_low' },
    on = { 'veh@common@fp_helmet@', 'put_on_helmet' },
    off = { 'veh@common@fp_helmet@', 'take_off_helmet_stand' },
}

local busy, look, near = false, nil, nil
local probes
local emptySince = {}

local function isParked(veh)
    return Entity(veh).state.helcopterParked == true
end

local function loadDict(dict)
    if not DoesAnimDictExist(dict) then return false end
    RequestAnimDict(dict)
    local limit = GetGameTimer() + 3000
    while not HasAnimDictLoaded(dict) and GetGameTimer() < limit do Wait(0) end
    return HasAnimDictLoaded(dict)
end

local function play(ped, anim, flag)
    if not loadDict(anim[1]) then return 800 end
    TaskPlayAnim(ped, anim[1], anim[2], 8.0, -8.0, -1, flag or 48, 0.0, false, false, false)
    return math.max(500, math.floor(GetAnimDuration(anim[1], anim[2]) * 1000))
end

local function control(veh)
    local limit = GetGameTimer() + 1500
    while DoesEntityExist(veh) and not NetworkHasControlOfEntity(veh) and GetGameTimer() < limit do
        NetworkRequestControlOfEntity(veh)
        Wait(0)
    end
    return DoesEntityExist(veh) and NetworkHasControlOfEntity(veh)
end

-- 地面(水の上なら水面)の高さ
local function groundZ(x, y, z, ignore)
    local ray = StartExpensiveSynchronousShapeTestLosProbe(x, y, z + 0.3, x, y, z - 400.0, 1 | 16, ignore, 7)
    local _, hit, pos = GetShapeTestResult(ray)
    local ground = (hit == 1 or hit == true) and pos.z or nil
    local wet, water = GetWaterHeight(x, y, z + 0.3)
    if wet and (not ground or water > ground) then ground = water end
    return ground
end

local function place(veh, pos, heading)
    SetEntityCoordsNoOffset(veh, pos.x, pos.y, pos.z, false, false, false)
    SetEntityRotation(veh, 0.0, 0.0, heading, 2, false)
end

local function hold(veh)
    SetVehicleEngineOn(veh, false, true, true)
    FreezeEntityPosition(veh, true)
    SetEntityCollision(veh, false, false)
end

local function park(veh, x, y, z, heading)
    local ground = groundZ(x, y, z, veh)
    if not ground then return end
    hold(veh)
    local from, goal = GetEntityCoords(veh), vector3(x, y, ground + BOTTOM)
    local start = GetGameTimer()
    local time = math.min(350, #(from - goal) * 220)
    while time > 30 and GetGameTimer() - start < time do
        local t = (GetGameTimer() - start) / time
        place(veh, from + (goal - from) * (t * t), heading)
        Wait(0)
    end
    place(veh, goal, heading)
    SetEntityInvincible(veh, false)
    Entity(veh).state:set('helcopterParked', true, true)
end

-- 骨の座標にはハイヒールの高さが入らないので、骨に付けた見えない物の位置を読む
local function addProbes(ped)
    RequestModel(PROBE)
    local limit = GetGameTimer() + 2000
    while not HasModelLoaded(PROBE) and GetGameTimer() < limit do Wait(0) end
    local function probe(bone, x, y, ry)
        local obj = CreateObject(PROBE, GetEntityCoords(ped), false, false, false)
        SetEntityVisible(obj, false, false)
        SetEntityCollision(obj, false, false)
        AttachEntityToEntity(obj, ped, GetPedBoneIndex(ped, bone), x, y, 0.0, 0.0, ry, 0.0, false, false, false, false, 2, true)
        return obj
    end
    probes = { head = probe(HEAD, -HEAD_Z, -0.005, 90.0), left = probe(HAND_L, 0.0, 0.0, 0.0), right = probe(HAND_R, 0.0, 0.0, 0.0) }
    SetModelAsNoLongerNeeded(PROBE)
end

local function removeProbes()
    for _, obj in pairs(probes or {}) do DeleteEntity(obj) end
    probes = nil
end

-- on = 0 は手の中、1 は頭の上。頭へは真上から近づく
local function carry(veh, ped, time, on)
    local start = GetGameTimer()
    while GetGameTimer() - start < time do
        local s = math.max(0.0, math.min(1.0, on((GetGameTimer() - start) / time)))
        s = s * s * (3.0 - 2.0 * s)
        local hands = (GetEntityCoords(probes.left) + GetEntityCoords(probes.right)) / 2
        local head, above = GetEntityCoords(probes.head), GetOffsetFromEntityInWorldCoords(probes.head, 0.0, 0.0, 0.28)
        local pos = hands * ((1 - s) * (1 - s)) + above * (2 * s * (1 - s)) + head * (s * s)
        local tilt, heading = GetEntityRotation(probes.head, 2), GetEntityHeading(ped)
        SetEntityCoordsNoOffset(veh, pos.x, pos.y, pos.z, false, false, false)
        SetEntityRotation(veh, tilt.x * s, tilt.y * s, heading + ((tilt.z - heading + 180.0) % 360.0 - 180.0) * s, 2, false)
        Wait(0)
    end
end

local function pickUp(veh, time)
    local from, start = GetEntityCoords(veh), GetGameTimer()
    while GetGameTimer() - start < time do
        local t = (GetGameTimer() - start) / time
        local hands = (GetEntityCoords(probes.left) + GetEntityCoords(probes.right)) / 2
        place(veh, from + (hands - from) * (t * t * (3.0 - 2.0 * t)), GetEntityHeading(veh))
        Wait(0)
    end
end

-- かぶっている間は、帽子と(Config.HideHair でオンライン用の体なら)髪をしまう。脱ぐと元に戻す
local function hideHair(ped)
    if look then return end
    local model = GetEntityModel(ped)
    look = { model = model, hat = GetPedPropIndex(ped, 0), hatTexture = GetPedPropTextureIndex(ped, 0) }
    ClearPedProp(ped, 0)
    if Config.HideHair and (model == `mp_m_freemode_01` or model == `mp_f_freemode_01`) then
        look.hair, look.hairTexture = GetPedDrawableVariation(ped, 2), GetPedTextureVariation(ped, 2)
        SetPedComponentVariation(ped, 2, 0, 0, 0)
    end
end

local function restoreHair(ped)
    if look and look.model == GetEntityModel(ped) then
        if look.hat ~= -1 then SetPedPropIndex(ped, 0, look.hat, look.hatTexture, true) end
        if look.hair then SetPedComponentVariation(ped, 2, look.hair, look.hairTexture, 0) end
    end
    look = nil
end

-- 地面では立つ・空中では足をぶらぶらさせる
-- 消えるのを遅くして次の動きを重ねる(下にある、ヘリの座り姿を見せない)
local posing, posedAt = nil, 0
local fits = {}          -- fits[体のモデル] = 体を上げる量(cm)

-- 女性の通行人などのモデルは、頭の骨が 6 cm ほど低い(オンライン用の体は、男女とも同じ高さ)
local function fitOf(ped)
    local model = GetEntityModel(ped)
    if not fits[model] then fits[model] = (IsPedMale(ped) or model == `mp_f_freemode_01`) and 0 or 6 end
    return fits[model]
end

local function clipOf(ped, base)
    return base .. (10 + fitOf(ped))
end

local function setPose(ped, base, blendIn)
    posing, posedAt = base, GetGameTimer()
    TaskPlayAnim(ped, Config.Pose.dict, clipOf(ped, base), blendIn, -0.1, -1, 33, 0.0, false, 4, false) -- 4 = 頭の IK を切る
end

-- 頭の高さは人によって違う。止まっている間に測って、ヘルメットに合う高さの姿勢に替える
local function fitHead(ped, veh)
    if GetGameTimer() - posedAt < 700 or #GetEntityVelocity(veh) > 0.3 then return end
    local head = GetOffsetFromEntityGivenWorldCoords(veh, GetPedBoneCoords(ped, HEAD, 0.0, 0.0, 0.0))
    local off = HEAD_Z - head.z
    if math.abs(off) < 0.012 or math.abs(off) > 0.2 then return end
    local fit = math.max(-10, math.min(10, math.floor(fitOf(ped) + off * 100 + 0.5)))
    if fit == fitOf(ped) then return end
    fits[GetEntityModel(ped)] = fit
    setPose(ped, posing, 2.0)
end

local function updatePose(ped, veh)
    local gap = GetEntityHeightAboveGround(veh) - FEET
    local want = gap > 0.6 and Config.Pose.air or (gap < 0.35 or not posing) and Config.Pose.ground or posing
    if not loadDict(Config.Pose.dict) then return end
    local worn = IsEntityPlayingAnim(ped, Config.Pose.dict, clipOf(ped, Config.Pose.ground), 3) or IsEntityPlayingAnim(ped, Config.Pose.dict, clipOf(ped, Config.Pose.air), 3)
    if not worn then
        setPose(ped, want, 1000.0)
        ForcePedAiAndAnimationUpdate(ped, false, false)
    elseif want ~= posing and GetGameTimer() - posedAt > 700 then
        setPose(ped, want, 2.0)
    else
        fitHead(ped, veh)
    end
end

-- 機体が小さいとカメラが近すぎるので、普通のヘリのように引く(一人称はそのまま)
local camNow
local function pullCamera(veh)
    local goal = Config.CameraDistance[GetFollowVehicleCamViewMode() + 1]
    if not goal then camNow = nil return end
    camNow = camNow or math.min(goal, #(GetGameplayCamCoord() - GetEntityCoords(veh)))
    camNow = camNow + (goal - camNow) * math.min(1.0, GetFrameTime() * 3.0)
    AnimateGameplayCamZoom(camNow, camNow)
end

-- 足が地面に近い間は、傾きを起こして転ばないようにする
local function keepUpright(veh)
    if GetEntityHeightAboveGround(veh) > FEET + 0.35 then return end
    local r = GetEntityRotation(veh, 2)
    if math.abs(r.x) > 6.0 or math.abs(r.y) > 6.0 then SetEntityRotation(veh, r.x * 0.9, r.y * 0.9, r.z, 2, true) end
end

local function startFlight(veh, ped, lift)
    loadDict(Config.Pose.dict)
    local pos = GetEntityCoords(ped)
    if lift then
        local ground = groundZ(pos.x, pos.y, pos.z, veh) or (pos.z - 1.0)
        place(veh, vector3(pos.x, pos.y, ground + FEET + 0.02), GetEntityHeading(ped))
    end
    Entity(veh).state:set('helcopterParked', false, true)
    SetEntityCollision(veh, true, true)
    FreezeEntityPosition(veh, false)
    ActivatePhysics(veh)
    SetEntityInvincible(veh, false)
    if GetVehiclePedIsIn(ped, false) ~= veh then SetPedIntoVehicle(ped, veh, -1) end
    updatePose(ped, veh)
    SetVehicleEngineOn(veh, true, false, false)
end

local function wear(veh)
    busy = true
    local ped = PlayerPedId()
    loadDict(Config.Pose.dict)
    if control(veh) and IsVehicleSeatFree(veh, -1) then
        addProbes(ped)
        TaskTurnPedToFaceEntity(ped, veh, 500)
        Wait(500)
        play(ped, ANIM.pick)
        Wait(450)
        pickUp(veh, 450)
        local time = play(ped, ANIM.on) * 0.75
        carry(veh, ped, time, function(t)
            if t > 0.6 then hideHair(ped) end
            return (t - 0.35) / 0.5
        end)
        removeProbes()
        startFlight(veh, ped, true)
    end
    busy = false
end

local function takeOff(veh)
    busy = true
    local ped = PlayerPedId()
    local pos, speed = GetEntityCoords(veh), GetEntityVelocity(veh)
    local ground = groundZ(pos.x, pos.y, pos.z - 0.4, veh)
    local landed = ground and pos.z - ground < FEET + 0.7 and #speed < 4.0
    local heading = GetEntityHeading(veh)

    if landed then hold(veh) else SetEntityInvincible(veh, true) end
    ClearPedTasksImmediately(ped)

    if landed then
        SetEntityCoordsNoOffset(ped, pos.x, pos.y, ground + 1.0, false, false, false)
        SetEntityHeading(ped, heading)
        local time = play(ped, ANIM.off) * 0.9
        addProbes(ped)
        Wait(0)
        carry(veh, ped, time, function(t) return 1.0 - (t - 0.2) / 0.4 end)
        restoreHair(ped)
        play(ped, ANIM.pick)
        carry(veh, ped, 450, function() return 0.0 end)
        removeProbes()
        local spot = GetOffsetFromEntityInWorldCoords(ped, 0.0, 0.55, 0.0)
        park(veh, spot.x, spot.y, spot.z, heading)
    else
        SetVehicleEngineOn(veh, false, true, true)
        SetEntityCoordsNoOffset(ped, pos.x, pos.y, pos.z - 0.9, false, false, false)
        SetEntityVelocity(ped, speed.x, speed.y, speed.z)
        SetEntityVelocity(veh, speed.x, speed.y, speed.z + 1.5)
        restoreHair(ped)
    end
    busy = false
end

-- まわりのヘルメットの世話: 置いてあるものは当たり判定なし。人がいないものは地面に置く
CreateThread(function()
    while true do
        local ped = PlayerPedId()
        local me, best, bestDist = GetEntityCoords(ped), nil, Config.WearDistance
        for _, veh in ipairs(GetGamePool('CVehicle')) do
            if GetEntityModel(veh) == MODEL and not busy then
                local parked, driver = isParked(veh), GetPedInVehicleSeat(veh, -1)
                if driver == 0 and parked then
                    if not GetEntityCollisionDisabled(veh) then SetEntityCollision(veh, false, false) end
                    local dist = #(GetEntityCoords(veh) - vector3(me.x, me.y, me.z - 0.85))
                    if dist < bestDist then best, bestDist = veh, dist end
                elseif driver == 0 then
                    emptySince[veh] = emptySince[veh] or GetGameTimer()
                    local pos = GetEntityCoords(veh)
                    if NetworkHasControlOfEntity(veh) and GetGameTimer() - emptySince[veh] > 1200 then
                        local ground = groundZ(pos.x, pos.y, pos.z, veh)
                        if ground and pos.z - ground < FEET + 0.8 then park(veh, pos.x, pos.y, pos.z, GetEntityHeading(veh)) end
                    end
                else
                    emptySince[veh] = nil
                    if GetEntityCollisionDisabled(veh) and not parked then SetEntityCollision(veh, true, true) end
                    if parked and driver == ped then startFlight(veh, ped, false) end
                end
            end
        end
        near = best
        for veh in pairs(emptySince) do
            if not DoesEntityExist(veh) then emptySince[veh] = nil end
        end
        Wait(250)
    end
end)

-- 操作: 近くで「乗る」= かぶる・飛んでいる間の「降りる」= 脱ぐ
CreateThread(function()
    while true do
        local wait, ped = 50, PlayerPedId()
        local veh = GetVehiclePedIsIn(ped, false)
        if veh ~= 0 and GetEntityModel(veh) == MODEL and not busy then
            wait = 0
            hideHair(ped)
            SetPedCanHeadIk(ped, false) -- 視点を向けても頭を動かさない(毎コマ必要)
            keepUpright(veh)
            pullCamera(veh)
            DisableControlAction(0, EXIT, true)
            updatePose(ped, veh)
            if IsDisabledControlJustPressed(0, EXIT) then takeOff(veh) end
        elseif veh == 0 and near and DoesEntityExist(near) and not busy and not IsEntityDead(ped) then
            wait = 0
            DisableControlAction(0, ENTER, true)
            if IsDisabledControlJustPressed(0, ENTER) then wear(near) end
        elseif busy then
            wait = 0
            DisableControlAction(0, ENTER, true)
            DisableControlAction(0, EXIT, true)
            SetPedCanHeadIk(ped, false)
        end
        if veh == 0 then camNow = nil end
        if look and veh == 0 and not busy then restoreHair(ped) end
        Wait(wait)
    end
end)

AddEventHandler('onResourceStop', function(name)
    if name ~= GetCurrentResourceName() then return end
    restoreHair(PlayerPedId())
    removeProbes()
end)
