fx_version 'cerulean'
game 'gta5'

name 'ahiru_n56_helcopter'
author 'N.GORO & Claude'
description 'Ahiru N56 Helcopter - a helmet with a tiny propeller that flies like a helicopter. / 小さな羽根のついた、空を飛べるヘルメット。'
version '0.1.0'
license 'MIT'

files {
    'data/vehicles.meta',
    'data/handling.meta',
    'data/carvariations.meta',
}

data_file 'HANDLING_FILE'          'data/handling.meta'
data_file 'VEHICLE_METADATA_FILE'  'data/vehicles.meta'
data_file 'VEHICLE_VARIATION_FILE' 'data/carvariations.meta'

shared_script 'config.lua'
client_script 'client.lua'
