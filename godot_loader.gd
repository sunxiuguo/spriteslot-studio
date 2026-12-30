# Godot 4 loader for a trusted SpriteSlot export extracted into a project folder.
# Raw assets are supported; exported PCK resource inclusion must be configured separately.
extends RefCounted

static func load_layer(export_dir: String, layer: String) -> SpriteFrames:
	var pattern := RegEx.create_from_string("^[a-z][a-z0-9_-]{0,31}$")
	if pattern.search(layer) == null or "__" in layer:
		push_error("Invalid SpriteSlot layer name")
		return null
	var base := export_dir.trim_suffix("/")
	var raw := FileAccess.get_file_as_string(base + "/manifest.json")
	var manifest = JSON.parse_string(raw)
	if not manifest is Dictionary or manifest.get("version") != 1 or not manifest.get("animations") is Dictionary or not manifest.get("layers") is Array or not manifest.get("size") is Dictionary:
		push_error("Invalid SpriteSlot manifest")
		return null
	if layer != "composite" and not layer in manifest.layers:
		push_error("Unknown SpriteSlot layer")
		return null
	var image := Image.new()
	if image.load(base + "/" + layer + ".png") != OK:
		push_error("SpriteSlot layer image unavailable")
		return null
	if image.get_width() != int(manifest.size.get("w", 0)) or image.get_height() != int(manifest.size.get("h", 0)):
		push_error("SpriteSlot layer size does not match manifest")
		return null
	var texture := ImageTexture.create_from_image(image)
	var result := SpriteFrames.new()
	result.remove_animation("default")
	for name in manifest.animations:
		if not name is String or pattern.search(name) == null:
			push_error("Invalid SpriteSlot animation name")
			return null
		var animation = manifest.animations[name]
		if not animation is Dictionary or not animation.get("frames") is Array or not animation.get("fps") is float or animation.fps < 1 or animation.fps > 60:
			push_error("Invalid SpriteSlot animation")
			return null
		result.add_animation(name)
		result.set_animation_speed(name, float(animation.fps))
		result.set_animation_loop(name, true)
		for frame in animation.frames:
			if not frame is Dictionary or not frame.has_all(["x","y","w","h"]):
				push_error("Invalid SpriteSlot frame")
				return null
			var rect := Rect2(float(frame.x), float(frame.y), float(frame.w), float(frame.h))
			if rect.size.x <= 0 or rect.size.y <= 0 or not Rect2(Vector2.ZERO, image.get_size()).encloses(rect):
				push_error("Invalid SpriteSlot frame rectangle")
				return null
			var atlas := AtlasTexture.new()
			atlas.atlas = texture
			atlas.region = rect
			atlas.filter_clip = true
			result.add_frame(name, atlas)
	return result
