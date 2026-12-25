Config = {
    WearDistance = 1.8,                              -- この距離(m)まで近づくと、かぶれる
    CameraDistance = { 5.0, 7.0, 10.0 },             -- カメラまでの距離(m)。V キーの 近い・中くらい・遠い
    HideHair = false,                                -- true: かぶっている間、髪を隠す(オンライン用の体だけ)
    Pose = { dict = 'ahiru_n56_helcopter@fit', ground = 'stand', air = 'dangle' }, -- 姿勢(tools/build_anim.py で作る)
}
