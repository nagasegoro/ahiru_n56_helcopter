RegisterNetEvent('helcopter:diag', function(msg)
    print(('[helcopter diag] [%s] %s'):format(source, tostring(msg):sub(1, 300)))
end)
