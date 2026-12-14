class_name Mats
extends RefCounted
## Кэш материалов: «пластилиновый» стиль цирка. Один материал — один draw call после склейки.

static var _cache := {}


static func tex(name: String) -> Texture2D:
	return load("res://assets/textures/%s.png" % name)


static func get_mat(texture: String, tint := Color.WHITE, rough := 0.45, rim := false) -> StandardMaterial3D:
	var key := "%s|%s|%.2f|%s" % [texture, tint.to_html(), rough, rim]
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_color = tint
		m.roughness = rough
		m.metallic_specular = 0.45
		if texture != "":
			m.albedo_texture = tex(texture)
		if rim:
			m.rim_enabled = true
			m.rim = 0.35
			m.rim_tint = 0.5
		_cache[key] = m
	return _cache[key]


## Цвет «игрушки» с мягким шумом и контровым светом
static func toy(c: Color, rough := 0.45) -> StandardMaterial3D:
	return get_mat("plastic", c, rough, true)


static func cloth(c: Color) -> StandardMaterial3D:
	return get_mat("fabric", c, 0.85, true)


## Персонаж: цвет и тени уже нарисованы на текстуре, свет сцены их не меняет.
## Материал свой у каждого: по настроению меняются оттенок и лицо.
static func puppet(tex: Texture2D) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_texture = tex
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	return m


static func color(c: Color, rough := 0.5) -> StandardMaterial3D:
	return get_mat("", c, rough)


static func glow(c: Color, energy := 1.0) -> StandardMaterial3D:
	var key := "glow|%s|%.2f" % [c.to_html(), energy]
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_color = c
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = energy
		_cache[key] = m
	return _cache[key]


## Плоская картинка с прозрачностью (глаза, экраны)
static func decal(texture: String, emit := 0.0) -> StandardMaterial3D:
	var key := "decal|%s|%.2f" % [texture, emit]
	if not _cache.has(key):
		var m := StandardMaterial3D.new()
		m.albedo_texture = tex(texture)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.alpha_scissor_threshold = 0.5
		m.roughness = 0.35
		if emit > 0:
			m.emission_enabled = true
			m.emission_texture = m.albedo_texture
			m.emission_energy_multiplier = emit
		_cache[key] = m
	return _cache[key]
