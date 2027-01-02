# SpriteSlot Studio
**Stable animation slots for artists who export individual PNGs.**

Ordinary texture packers optimize or sort your frames. SpriteSlot keeps a fixed row for each action and deliberately reserves empty columns. Your body, clothing, and equipment layers share identical cell coordinates; adding a frame to one action within the reserved capacity does not move the other actions. Use it as a local pre-engine handoff tool, not an optimized texture packer or full image editor.

## See the revision workflow

| Initial synthetic sample | Fifth walk frame added |
| --- | --- |
| ![Initial synthetic SpriteSlot layout: three action rows, six slots per row, nine active slots, and two aligned layers.](docs/screenshots/synthetic-initial.png) | ![Revised synthetic layout: a fifth walk frame occupies an existing reserved slot; the other action rows retain their coordinates.](docs/screenshots/synthetic-revision.png) |
| 9 active slots across idle, walk and jump, in a 384 × 192 atlas. | 10 active slots at the same atlas size; idle and jump coordinates do not move. |

These are real browser screenshots using the included generated sample, not production game art. The preview is advisory; the native Pillow and Godot tests verify existing frame coordinates and pixels across revisions.

## Quick start
Python 3.11+ and Pillow. For a new private virtual environment:
```sh
python -m venv .venv
# Activate the environment for your OS, then:
python -m pip install -r requirements.txt
python server.py
```
Open **http://127.0.0.1:8765** in your browser. The server binds to loopback only. It processes selected images in memory, uses no cloud API or telemetry, and never writes input images to a project folder.

1. Load the original synthetic sample to try the workflow. For your own artwork, clear the sample and set cell size, reserved columns, ordered layer names, actions, active frame counts and FPS.
2. Export same-size transparent PNG frames from your art application. Name them `body__walk__001.png`, `jacket__walk__001.png`, etc. IDs are lowercase ASCII; numbering starts at 1.
3. Select all source PNG files. Each active slot must have every layer (use an intentional transparent PNG where a part is absent). The preview distinguishes incomplete slots from reserved ones. Explicitly enable replacement when re-importing existing slots; expand the selected-file list to remove one file.
4. Export ZIP. The native Pillow builder writes a PNG for each layer and a composite, standard JSON Hash atlas metadata for each, a semantic animation manifest and `layout.json`. After exporting, the current session uses the new layout as the revision baseline.
5. On the next session import that exact `layout.json`, re-select the original source files plus new frames, and increase that action's active count. Empty slots remain transparent. Geometry, layer order, action row order and shrinkage of active frame counts are refused. If the layout really must change, explicitly start a new contract. This does not delete prior exports.

For CLI automation, save the **spec** object from layout.json as `spec.json` (not its outer contract). Run:
```sh
python spriteslot.py spec.json path/to/frames result.zip
python spriteslot.py updated-spec.json path/to/frames result-v2.zip --previous layout.json
```
Output paths must not already exist. CLI scans top-level PNGs, requires a complete frame set, and does not mutate input.

## Engine integration
Each layer's JSON uses the standard untrimmed TexturePacker JSON Hash shape. Frame keys are `action/001`, `action/002` etc. The image dimensions, source rectangles, and semantic FPS/order are recorded in manifest.json. For Godot 4, extract the ZIP into e.g. `res://sprites/player/` and instantiate SpriteFrames from the included loader:
```gdscript
const SlotLoader = preload("res://sprites/player/godot_loader.gd")
func _ready():
    $Body.sprite_frames = SlotLoader.load_layer("res://sprites/player", "body")
    $Jacket.sprite_frames = SlotLoader.load_layer("res://sprites/player", "jacket")
    $Body.play("walk")
    $Jacket.play("walk")
```
Synchronize playback in the owning game component if you switch layers at runtime. The loader is verified with raw PNG/JSON files in Godot 4.8 headless; exported PCK/import-remapping and Unity/Phaser/Pixi runtime consumption are not yet tested. The standard JSON metadata is a format claim, not a promise that every engine configuration works out of the box.

## Contract and limitations
- Every action has one row; every row has the same reserved column count. Layout fingerprint covers version, cell dimensions, reserved columns, ordered layers and ordered action names only, **not complete content or revision authenticity**. Per-frame PNG and converted RGBA hashes are separately included. It is not a signed manifest.
- Native per-layer paste preserves the decoded **8-bit RGBA** channels, including partially transparent pixels. Source PNG metadata, ICC profile, and higher bit depth are not preserved; conversion to RGBA is intentional. The composite uses ordinary alpha compositing. Browser preview is advisory, not the authoritative output.
- Bounds: 8–1024 px cells, 1–64 rows/columns, 1–8 layers, axis limit 8192 px, total pixel/input limits. Some GPU targets require smaller textures. Not medical, regulated or safety-critical software.
- This prototype supports fixed same-size PNG frames only. It does not render Clip Studio files, trim/resize images, sort them automatically by artistic intent, or optimize memory. All active layers require explicit PNGs, even for intentionally empty frames.
- Filename mapping and layout revision supplied by the user are the source of truth; there is no cloud storage, account, sync, or automatic file deletion. The included server is a loopback-only local development application, not a public multi-user service.
- No claim of external user adoption, commercial validation, or App Store/engine marketplace approval.

## Verification
```sh
python -m unittest -v test_spriteslot test_server
node --check app.js
python test_godot.py   # requires installed Godot 4
python test_browser.py # requires Playwright and a local Chromium
```
Browser acceptance supports `SPRITESLOT_CHROMIUM=/path/to/chromium` and optional `SPRITESLOT_SCREENSHOTS=/path/to/output`. Only generated fixtures are used.

## Why a separate tool?
A December 2026 Clip Studio Paint → PNG → Godot workflow report describes manually arranging fixed action strips and leaving room for more frames: https://www.reddit.com/r/godot/comments/1yb6q71/is_there_a_better_way_of_making_sprite_sheets/ . A related paperdoll workflow illustrates runtime aligned layers: https://www.reddit.com/r/Unity2D/comments/1ykpvd2/one_texture_per_animation_or_one_big_atlas_for_a/ . The author had established alternatives; neither thread is a confirmed first user.

TexturePacker, ImageMagick with placeholder naming, spright, Aseprite, Isberg and manual grid editors already cover much of sprite packing. The bounded question is whether the explicit reusable non-shifting contract + native per-layer PNGs saves hand-layout time for a team that already exports individual images, without making them replace their image editor or game engine. A first external trial should compare two real revisions using redistributable assets and count re-import/coordinate repair effort; if current tools already achieve the same result, stop rather than build a generic packer.
