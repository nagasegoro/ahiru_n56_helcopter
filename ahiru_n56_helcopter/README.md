# ahiru_n56_helcopter (Ahiru N56 Helcopter)

A **helmet that flies**, for FiveM. It is a yellow, slightly duck-like jet helmet (orange bill, black eyes, clear shield, N56 logo) with a propeller on top that is smaller than the helmet itself. Put it on and fly it like a helicopter, legs dangling.

> **Status: first version (v0.1.0).** The author tested it in the game on one client: putting it on, flying, landing and taking it off, with several characters. Not tested yet: several players at once, frameworks other than Qbox.

No dependencies: it does not use any framework.

## Setup
1. Put the folder in `resources/`, **named `ahiru_n56_helcopter`**, and add `ensure ahiru_n56_helcopter` to `server.cfg`.
2. Spawn it by its model name `ahiru_n56_helcopter` (for example `/car ahiru_n56_helcopter` on Qbox as an admin, or `CreateVehicle` from a script).
3. **Qbox (optional):** to let shops / garages know it, paste the entry from `install/qbx_core_vehicles.lua` into `qbx_core/shared/vehicles.lua`.

## How to use
| | Default key |
|---|---|
| Put the helmet on (stand next to it) | F (the game's "enter vehicle") |
| Fly | the same controls as any helicopter |
| Take it off | F (the game's "exit vehicle") |

- After landing, the character takes the helmet off and puts it on the ground.
- **In the air, F takes the helmet off too, and you fall.**
- One seat. There is no on-screen hint, as with the game's own helicopters.

## Settings (`config.lua`)
| Setting | Meaning |
|---|---|
| `WearDistance` | How close (m) you must be to put it on. Default 1.8 |
| `CameraDistance` | Camera distance (m) for the near / medium / far views. Default 5, 7, 10 |
| `HideHair` | `true` hides the hair of the online characters while the helmet is worn. Default `false`; turn it on if a hairstyle sticks out of the helmet |
| `Pose` | Names of the pose animations. Leave as they are |

The hat is always put away while the helmet is worn, and comes back afterwards.

## Known issues
- **Do not restart this resource while someone is wearing a helmet: the player's game can crash.** Take the helmets off and delete them first.
- The model has about 37,000 triangles, a lot for something this small. Many helmets in one place may cost performance.
- Long hairstyles may stick out of the helmet (see `HideHair`).

## Rebuilding the model and the poses (optional)
The built files are already in `stream/`, so this is only for changing them. You need Blender 4.2 + Sollumz 2.9.x, Python with Pillow and numpy, and a command-line `xml2bin` converter built on CodeWalker.Core (not included).
- Model: set `HELCOPTER_BLENDER` and `HELCOPTER_XML2BIN`, then `python -I -X utf8 tools/build_all.py`.
- Poses: also set `HELCOPTER_SKELETON` to an XML export of the game's `mp_m_freemode_01.yft` (not included), then `python -X utf8 tools/build_anim.py`. If you change the poses, also rename the `.ycd` file and `Config.Pose.dict`; otherwise connected players keep the old ones.
- `tools/render_look.py` draws a preview picture; `tools/make_release.py` builds the release zip.
- `dev/` holds a debug logger. It is not loaded.

## License
MIT (see `LICENSE`). Copyright (c) 2026 N.GORO & Claude.

The model, textures, poses, settings and scripts were made for this resource. The put-on / take-off / pick-up motions and the engine sound are the game's own; they are only referenced by name and are not included.
