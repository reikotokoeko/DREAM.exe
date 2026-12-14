class_name Circus
extends Node3D
## Цирк DREAM.exe: арена, коридор картин, зал экранов. Сюжет — в story.gd.

signal used(id: String)

const RED := Color(0.9, 0.12, 0.2)
const YELLOW := Color(1.0, 0.76, 0.14)
const BLUE := Color(0.16, 0.34, 0.9)
const GREEN := Color(0.2, 0.68, 0.32)
const PINK := Color(0.96, 0.36, 0.62)
const PURPLE := Color(0.52, 0.22, 0.76)
const PALETTE := [RED, YELLOW, BLUE, PINK, PURPLE, GREEN]
const PAD_COLORS := [RED, YELLOW, BLUE, GREEN]
const PADS := [Vector3(12.0, 0, -13.5), Vector3(14.6, 0, -13.5), Vector3(12.0, 0, -10.9), Vector3(14.6, 0, -10.9)]
const HOMES := {"face": Vector3(0, 0, -5), "visor": Vector3(-8, 0, -9), "fleur": Vector3(7.5, 0, -5), "kroll": Vector3(-8.5, 0, 6), "trigon": Vector3(9, 0, 5)}
const NODES := [Vector3(-9, 0, -52), Vector3(9, 0, -59), Vector3(-7, 0, -66)]

var actors := {}
var things := {}

var _rng := RandomNumberGenerator.new()
var _env: Environment
var _sky: ShaderMaterial
var _sun: DirectionalLight3D
var _floor_mat: StandardMaterial3D
var _lights: Array[OmniLight3D] = []
var _mirrors: Array[Node3D] = []
var _doors := {}
var _pads: Array[MeshInstance3D] = []
var _stars: Array[Node3D] = []
var _eye: MeshInstance3D
var _moving_stack: Node3D
var _glitch_tiles: Node3D
var _phase := -1
var _t := 0.0


func build() -> void:
	_rng.seed = 1987
	_environment()
	_floors()
	_perimeter()
	_decor()
	_playground()
	_stage()
	_bedroom()
	_puzzle()
	_corridor()
	_hall()
	_pickups()
	_people()
	apply_phase(0, true)
	apply_quality()


func _interact(id: String, pos: Vector3, reach: float, prompt: String, parent: Node3D = self) -> Interactable:
	return Interactable.make(parent, pos, reach, prompt, func(): used.emit(id))


## Склеить статику и добавить её отражение в полу
func _bake(kit: MeshKit, reflect := true, shadows := true) -> MeshInstance3D:
	var mi := kit.commit(self, shadows)
	if reflect:
		var m := MeshInstance3D.new()
		m.mesh = mi.mesh
		m.scale = Vector3(1, -1, 1)
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(m)
		_mirrors.append(m)
	return mi


func _block(kit: MeshKit, c: Vector3, size: Vector3, col: Color, yaw := 0.0, solid := true) -> void:
	var m := Mats.get_mat("block", col, 0.4, true)
	var b := Basis(Vector3.UP, yaw)
	var h := size * 0.5
	var p := func(x: float, y: float, z: float) -> Vector3: return c + b * Vector3(x * h.x, y * h.y, z * h.z)
	var uv := Rect2(0, 0, 1, 1)
	for f in [[[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], [[1, -1, -1], [-1, -1, -1], [-1, 1, -1], [1, 1, -1]],
			[[1, -1, 1], [1, -1, -1], [1, 1, -1], [1, 1, 1]], [[-1, -1, -1], [-1, -1, 1], [-1, 1, 1], [-1, 1, -1]],
			[[-1, 1, 1], [1, 1, 1], [1, 1, -1], [-1, 1, -1]]]:
		kit.quad(m, p.call(f[0][0], f[0][1], f[0][2]), p.call(f[1][0], f[1][1], f[1][2]), p.call(f[2][0], f[2][1], f[2][2]), p.call(f[3][0], f[3][1], f[3][2]), uv)
	if solid:
		MeshKit.collider(self, c, size, yaw)


func _star(kit: MeshKit, c: Vector3, r: float, mat: Material, basis := Basis()) -> void:
	var pts := []
	for i in 10:
		var a := PI * 0.5 + TAU * i / 10
		var rr := r if i % 2 == 0 else r * 0.46
		pts.append(c + basis * Vector3(cos(a) * rr, sin(a) * rr, 0))
	var f := basis * Vector3(0, 0, r * 0.28)
	for i in 10:
		var a: Vector3 = pts[i]
		var b: Vector3 = pts[(i + 1) % 10]
		var n1 := (a - c - f).cross(b - c - f).normalized()
		kit.tri(mat, [c + f, a, b], [n1, n1, n1], [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE])
		var n2 := (b - c + f).cross(a - c + f).normalized()
		kit.tri(mat, [c - f, b, a], [n2, n2, n2], [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE])


# ---------- небо и свет ----------

const SKY_SHADER := """
shader_type sky;
uniform vec3 top : source_color;
uniform vec3 horizon : source_color;
uniform vec3 cloud : source_color;
float h(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float n(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y);
}
void sky() {
	float y = max(EYEDIR.y, 0.0);
	vec3 c = mix(horizon, top, pow(y, 0.55));
	vec2 p = EYEDIR.xz / (y + 0.22) * 1.6 + vec2(TIME * 0.006, 0.0);
	float k = n(p) * 0.55 + n(p * 2.3) * 0.3 + n(p * 5.1) * 0.15;
	c = mix(c, cloud, smoothstep(0.52, 0.8, k) * smoothstep(0.02, 0.2, y) * 0.75);
	vec2 s = EYEDIR.xz / (y + 0.4) * 60.0;
	c += vec3(step(0.996, h(floor(s))) * smoothstep(0.25, 0.6, y) * 0.8);
	COLOR = c;
}
"""

const PHASES := [
	{"top": Color(0.24, 0.14, 0.62), "hor": Color(0.98, 0.52, 0.72), "cloud": Color(1.0, 0.8, 0.86), "sun": Color(1.0, 0.86, 0.8), "energy": 0.85, "amb": Color(0.78, 0.66, 0.9), "amb_e": 0.62, "fog": Color(0.8, 0.45, 0.72), "density": 0.004, "floor": Color(0.9, 0.86, 0.9), "omni": 1.0},
	{"top": Color(0.14, 0.05, 0.36), "hor": Color(0.86, 0.26, 0.46), "cloud": Color(0.9, 0.45, 0.62), "sun": Color(1.0, 0.64, 0.66), "energy": 0.7, "amb": Color(0.68, 0.45, 0.76), "amb_e": 0.58, "fog": Color(0.55, 0.2, 0.45), "density": 0.01, "floor": Color(0.95, 0.82, 0.9), "omni": 1.1},
	{"top": Color(0.03, 0.0, 0.07), "hor": Color(0.42, 0.02, 0.16), "cloud": Color(0.3, 0.02, 0.22), "sun": Color(0.86, 0.22, 0.4), "energy": 0.5, "amb": Color(0.5, 0.2, 0.52), "amb_e": 0.6, "fog": Color(0.2, 0.01, 0.1), "density": 0.022, "floor": Color(0.8, 0.45, 0.62), "omni": 1.3},
	{"top": Color(0.16, 0.42, 0.9), "hor": Color(1.0, 0.76, 0.62), "cloud": Color(1.0, 0.95, 0.9), "sun": Color(1.0, 0.93, 0.82), "energy": 1.0, "amb": Color(0.85, 0.8, 0.95), "amb_e": 0.7, "fog": Color(0.9, 0.75, 0.75), "density": 0.003, "floor": Color(1, 1, 1), "omni": 0.8},
]


func _environment() -> void:
	var sh := Shader.new()
	sh.code = SKY_SHADER
	_sky = ShaderMaterial.new()
	_sky.shader = sh
	var sky := Sky.new()
	sky.sky_material = _sky
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	_env = Environment.new()
	_env.background_mode = Environment.BG_SKY
	_env.sky = sky
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	_env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	_env.tonemap_white = 3.0
	_env.fog_enabled = true
	_env.fog_sky_affect = 0.0
	_env.glow_intensity = 0.7
	_env.glow_bloom = 0.08
	var we := WorldEnvironment.new()
	we.environment = _env
	add_child(we)
	_sun = DirectionalLight3D.new()
	_sun.rotation_degrees = Vector3(-48, 30, 0)
	_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	_sun.directional_shadow_max_distance = 30.0
	_sun.shadow_opacity = 0.75
	add_child(_sun)


func _omni(pos: Vector3, col: Color, reach: float, energy := 1.0) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.omni_range = reach
	l.light_energy = energy
	l.set_meta("base", energy)
	add_child(l)
	_lights.append(l)


func apply_phase(index: int, instant := false) -> void:
	if index == _phase:
		return
	_phase = index
	var p: Dictionary = PHASES[index]
	var time := 0.01 if instant else 4.0
	var tw := create_tween().set_parallel()
	for key in [["top", "top"], ["horizon", "hor"], ["cloud", "cloud"]]:
		var from = _sky.get_shader_parameter(key[0])
		tw.tween_method(func(c: Color): _sky.set_shader_parameter(key[0], c), from if from is Color else p[key[1]], p[key[1]], time)
	tw.tween_property(_sun, "light_color", p["sun"], time)
	tw.tween_property(_sun, "light_energy", p["energy"], time)
	tw.tween_property(_env, "ambient_light_color", p["amb"], time)
	tw.tween_property(_env, "ambient_light_energy", p["amb_e"], time)
	tw.tween_property(_env, "fog_light_color", p["fog"], time)
	tw.tween_property(_env, "fog_density", p["density"], time)
	tw.tween_property(_floor_mat, "albedo_color", Color(p["floor"], 0.8), time)
	for l in _lights:
		tw.tween_property(l, "light_energy", float(l.get_meta("base")) * p["omni"], time)


func apply_quality() -> void:
	var q: int = Settings.quality
	_sun.shadow_enabled = q > 0
	_env.glow_enabled = q > 0
	get_viewport().scaling_3d_scale = [0.6, 0.8, 1.0][q]
	get_viewport().msaa_3d = Viewport.MSAA_2X if q == 2 else Viewport.MSAA_DISABLED
	for m in _mirrors:
		m.visible = q > 0
	_floor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA if q > 0 else BaseMaterial3D.TRANSPARENCY_DISABLED
	for a in actors.values():
		a.make_mirror(q > 1)


# ---------- пол ----------

func _floors() -> void:
	_floor_mat = StandardMaterial3D.new()
	_floor_mat.albedo_texture = Mats.tex("checker")
	_floor_mat.albedo_color = Color(1, 1, 1, 0.8)
	_floor_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_floor_mat.roughness = 0.16
	_floor_mat.metallic_specular = 0.6
	var kit := MeshKit.new()
	var areas := [Rect2(-22, -22, 44, 44), Rect2(-3.5, -44, 7, 22), Rect2(-13, -70, 26, 26)]
	for r in areas:
		var step := 7.0 if r.size.x < 10 else 11.0
		var x: float = r.position.x
		while x < r.end.x - 0.01:
			var z: float = r.position.y
			while z < r.end.y - 0.01:
				var w: float = minf(step, r.end.x - x)
				var d: float = minf(step, r.end.y - z)
				kit.quad(_floor_mat, Vector3(x, 0, z + d), Vector3(x + w, 0, z + d), Vector3(x + w, 0, z), Vector3(x, 0, z),
					Rect2(x / 2.4, z / 2.4, w / 2.4, d / 2.4))
				z += step
			x += step
	var mi := kit.commit(self, false)
	mi.sorting_offset = -10.0
	for r in areas:
		MeshKit.collider(self, Vector3(r.get_center().x, -0.5, r.get_center().y), Vector3(r.size.x, 1, r.size.y))


# ---------- арена ----------

func _perimeter() -> void:
	# стены из огромных кубиков; с севера — проход в коридор
	for side in 4:
		var kit := MeshKit.new()
		var rot := Basis(Vector3.UP, side * PI * 0.5)
		var x := -22.0
		while x < 22.0:
			var w := _rng.randf_range(2.6, 4.4)
			var cx := x + w * 0.5
			x += w
			if side == 0 and absf(cx) < 5.5:
				continue
			var h := _rng.randf_range(2.4, 4.6)
			var pos := rot * Vector3(cx, 0, -23.4)
			_block(kit, pos + Vector3(0, h * 0.5, 0), Vector3(w, h, 2.6), PALETTE[_rng.randi() % PALETTE.size()], side * PI * 0.5 + _rng.randf_range(-0.06, 0.06), false)
			if _rng.randf() < 0.55:
				var s := _rng.randf_range(1.4, 2.6)
				_block(kit, pos + Vector3(0, h + s * 0.5, 0), Vector3(s, s, s), PALETTE[_rng.randi() % PALETTE.size()], _rng.randf(), false)
		_bake(kit)
	for s in [-1.0, 1.0]:
		MeshKit.collider(self, Vector3(s * 22.6, 3, 0), Vector3(1.2, 6, 46))
		MeshKit.collider(self, Vector3(s * 12.75, 3, -22.6), Vector3(18.5, 6, 1.2))
	MeshKit.collider(self, Vector3(0, 3, 22.6), Vector3(46, 6, 1.2))


func _tower(kit: MeshKit, p: Vector3, h: float, a: Color, b: Color, solid := true) -> void:
	var n := int(h / 0.8)
	for i in n:
		var col: Color = a if i % 2 == 0 else b
		kit.cylinder(Mats.toy(col), p + Vector3(0, i * 0.8, 0), 0.7, 0.58, 0.8, 16)
		if i % 3 == 1:
			kit.torus(Mats.toy(YELLOW, 0.25), p + Vector3(0, i * 0.8 + 0.4, 0), 1.15, 0.16, Basis(Vector3.RIGHT, _rng.randf_range(-0.2, 0.2)), 22)
	kit.cylinder(Mats.toy(PURPLE), p + Vector3(0, n * 0.8, 0), 1.2, 1.2, 0.3, 18)
	kit.blob(Mats.toy(a), p + Vector3(0, n * 0.8 + 0.8, 0), Vector3(0.7, 0.7, 0.7))
	_star(kit, p + Vector3(0, n * 0.8 + 2.0, 0), 0.6, Mats.glow(YELLOW, 0.9))
	if solid:
		MeshKit.collider(self, p + Vector3(0, 2, 0), Vector3(1.3, 4, 1.3))


func _arch(kit: MeshKit, c: Vector3, r: float, thick: float, leg: float, a: Color, b: Color, basis := Basis()) -> void:
	var seg := 18
	for i in seg:
		var a0 := PI * i / seg
		var a1 := PI * (i + 1) / seg
		var p0 := c + basis * Vector3(cos(a0) * r, leg + sin(a0) * r, 0)
		var p1 := c + basis * Vector3(cos(a1) * r, leg + sin(a1) * r, 0)
		kit.tube(Mats.toy(a if i % 2 == 0 else b), p0, p1, thick, thick, 12)
	for s in [-1.0, 1.0]:
		var foot := c + basis * Vector3(s * r, 0, 0)
		var n := int(ceil(leg / 0.9))
		for i in n:
			kit.tube(Mats.toy(a if i % 2 == 0 else b), foot + Vector3(0, leg * i / n, 0), foot + Vector3(0, leg * (i + 1) / n, 0), thick, thick, 12)
		MeshKit.collider(self, foot + Vector3(0, 1.5, 0), Vector3(thick * 2, 3, thick * 2))


func _decor() -> void:
	var kit := MeshKit.new()
	_tower(kit, Vector3(-18, 0, -17), 7.2, RED, YELLOW)
	_tower(kit, Vector3(6.8, 0, -18), 8.8, RED, PINK)
	_tower(kit, Vector3(-7, 0, -18), 6.4, BLUE, YELLOW)
	_tower(kit, Vector3(19, 0, 17), 5.6, PURPLE, PINK)
	_tower(kit, Vector3(19, 0, 2), 4.8, YELLOW, RED)
	_bake(kit)
	kit = MeshKit.new()
	_arch(kit, Vector3(0, 0, -21), 4.6, 0.55, 2.8, RED, YELLOW)
	_arch(kit, Vector3(0, 0, 17), 4.0, 0.4, 2.0, PINK, PURPLE)
	_arch(kit, Vector3(17.5, 0, 9), 3.0, 0.35, 1.6, YELLOW, BLUE, Basis(Vector3.UP, PI * 0.5))
	_bake(kit)
	# игрушечные кучки
	kit = MeshKit.new()
	for p in [[Vector3(-19, 0, 9), BLUE], [Vector3(6, 0, 18), RED], [Vector3(-6, 0, 19), YELLOW], [Vector3(18, 0, -8), PURPLE]]:
		var v: Vector3 = p[0]
		_block(kit, v + Vector3(0, 0.8, 0), Vector3(1.6, 1.6, 1.6), p[1], 0.3)
		_block(kit, v + Vector3(1.5, 0.55, 0.3), Vector3(1.1, 1.1, 1.1), PALETTE[_rng.randi() % 6], -0.4)
		_block(kit, v + Vector3(0.3, 2.1, 0.1), Vector3(1.0, 1.0, 1.0), PALETTE[_rng.randi() % 6], 0.8, false)
	for p in [Vector3(-11, 0, -4), Vector3(11, 0, -1), Vector3(-3, 0, -13), Vector3(4, 0, 13)]:
		kit.cylinder(Mats.toy(WHITEISH), p, 0.34, 0.3, 0.22, 16)
		kit.cylinder(Mats.toy(PINK), p + Vector3(0, 0.22, 0), 0.08, 0.08, 1.1, 8)
		kit.blob(Mats.glow(Color(1.0, 0.72, 0.85), 1.2), p + Vector3(0, 1.55, 0), Vector3(0.28, 0.28, 0.28))
		MeshKit.collider(self, p + Vector3(0, 0.7, 0), Vector3(0.5, 1.4, 0.5))
	_bake(kit)
	# дальние «замки» за стенами
	kit = MeshKit.new()
	for i in 16:
		var a := TAU * i / 16 + 0.1
		var r := _rng.randf_range(34.0, 48.0)
		var p := Vector3(sin(a) * r, 0, cos(a) * r - 10.0)
		if i % 3 == 0:
			_tower(kit, p, _rng.randf_range(9.0, 15.0), PALETTE[i % 6], PALETTE[(i + 2) % 6], false)
		elif i % 3 == 1:
			_arch(kit, p, _rng.randf_range(3.0, 6.0), 1.0, _rng.randf_range(4.0, 7.0), PALETTE[i % 6], PALETTE[(i + 1) % 6], Basis(Vector3.UP, a))
		else:
			for j in 4:
				var s := 4.0 - j * 0.6
				_block(kit, p + Vector3(0, 2.0 + j * 3.2, 0), Vector3(s, s, s), PALETTE[(i + j) % 6], j * 0.5, false)
	_bake(kit, false, false)
	# парящие звёзды
	for i in 14:
		var n := Node3D.new()
		var a := TAU * i / 14
		n.position = Vector3(sin(a) * _rng.randf_range(9, 20), _rng.randf_range(5.5, 10.0), cos(a) * _rng.randf_range(9, 20))
		add_child(n)
		var k := MeshKit.new()
		_star(k, Vector3.ZERO, _rng.randf_range(0.35, 0.7), Mats.glow(YELLOW if i % 3 else Color(1.0, 0.85, 0.95), 0.8))
		k.commit(n, false)
		_stars.append(n)
	# башенка, которая «переезжает»
	_moving_stack = Node3D.new()
	_moving_stack.position = Vector3(-4, 0, 8)
	add_child(_moving_stack)
	var mk := MeshKit.new()
	for i in 3:
		var s := 0.8 - i * 0.14
		mk.box(Mats.get_mat("block", PALETTE[i], 0.4, true), Vector3(0, 0.4 + i * 0.66, 0), Vector3(s, s * 0.9, s), i * 0.5)
	mk.commit(_moving_stack)
	MeshKit.collider(_moving_stack, Vector3(0, 0.8, 0), Vector3(0.8, 1.6, 0.8))
	_glitch_tiles = Node3D.new()
	_glitch_tiles.visible = false
	add_child(_glitch_tiles)
	var gk := MeshKit.new()
	for i in 14:
		var p := Vector3(_rng.randi_range(-6, 6) * 1.2, 0.012, _rng.randi_range(-6, 6) * 1.2)
		var m := Mats.glow(Color(0.1, 1.0, 0.9) if i % 2 else Color(1.0, 0.1, 0.6), 1.2)
		gk.quad(m, p + Vector3(0, 0, 1.2), p + Vector3(1.2, 0, 1.2), p + Vector3(1.2, 0, 0), p)
	gk.commit(_glitch_tiles, false)
	_omni(Vector3(0, 5, -16), Color(1.0, 0.55, 0.65), 16.0, 1.1)
	_omni(Vector3(-14, 4, 2), Color(0.55, 0.55, 1.0), 13.0, 1.0)
	_omni(Vector3(14, 4, -8), Color(1.0, 0.7, 0.35), 13.0, 1.0)
	_omni(Vector3(0, 5, 14), Color(0.9, 0.45, 0.9), 13.0, 0.8)


const WHITEISH := Color(0.95, 0.9, 0.95)


func shift_stack() -> void:
	_moving_stack.position = Vector3(3.2, 0, 7.0) if _moving_stack.position.x < 0 else Vector3(-4, 0, 8)


func glitch_floor(seconds := 1.6) -> void:
	for i in int(seconds / 0.12):
		if not is_inside_tree():
			return
		_glitch_tiles.visible = i % 3 != 2
		_glitch_tiles.position.x = _rng.randi_range(-2, 2) * 1.2
		await get_tree().create_timer(0.12, false).timeout
	_glitch_tiles.visible = false


func _playground() -> void:
	var kit := MeshKit.new()
	# ступени по 0.7 м — прыжок героя берёт ~1.1 м
	var steps := [[-13.0, 3.0, 1, BLUE], [-15.2, 1.4, 2, RED], [-16.0, -1.4, 3, YELLOW], [-14.0, -3.4, 4, PINK], [-17.6, -5.2, 3, GREEN], [-15.4, -7.4, 2, PURPLE]]
	for s in steps:
		var h: float = s[2] * 0.7
		_block(kit, Vector3(s[0], h * 0.5, s[1]), Vector3(2.0, h, 2.0), s[3])
	_bake(kit)


func star_spots() -> Array:
	return [Vector3(-15.2, 1.4, 1.4), Vector3(-14.0, 2.8, -3.4), Vector3(-17.6, 2.1, -5.2)]


func _stage() -> void:
	var kit := MeshKit.new()
	for s in [-1.0, 1.0]:
		kit.cylinder(Mats.toy(PURPLE), Vector3(13.3 + s * 3.3, 0, -15.3), 0.2, 0.2, 4.2, 12)
		kit.blob(Mats.glow(YELLOW, 1.2), Vector3(13.3 + s * 3.3, 4.4, -15.3), Vector3(0.3, 0.3, 0.3))
		MeshKit.collider(self, Vector3(13.3 + s * 3.3, 1.5, -15.3), Vector3(0.4, 3, 0.4))
	for i in 12:
		var x := 10.3 + i * 0.55
		kit.tube(Mats.cloth(RED if i % 2 == 0 else YELLOW), Vector3(x, 4.2, -15.4), Vector3(x, 3.6 - sin(i / 11.0 * PI) * -0.3, -15.4), 0.28, 0.12, 8)
	kit.tube(Mats.toy(PURPLE), Vector3(10.0, 4.2, -15.3), Vector3(16.6, 4.2, -15.3), 0.14, 0.14, 8)
	_bake(kit)
	for i in 4:
		var mi := MeshInstance3D.new()
		var m := CylinderMesh.new()
		m.top_radius = 1.0
		m.bottom_radius = 1.08
		m.height = 0.09
		mi.mesh = m
		mi.position = PADS[i] + Vector3(0, 0.045, 0)
		add_child(mi)
		_pads.append(mi)
		light_pad(i, false)
	_interact("show", Vector3(13.3, 0, -8.6), 1.8, "Начать представление")


func light_pad(index: int, on: bool) -> void:
	var col: Color = PAD_COLORS[index]
	_pads[index].material_override = Mats.glow(col.lightened(0.35), 1.7) if on else Mats.toy(col.darkened(0.25))


func _bedroom() -> void:
	var kit := MeshKit.new()
	var p := Vector3(-14, 0, 15)
	kit.box(Mats.toy(PURPLE), p + Vector3(0, 0.25, 0), Vector3(1.6, 0.3, 2.6))
	kit.box(Mats.cloth(WHITEISH), p + Vector3(0, 0.48, 0), Vector3(1.45, 0.18, 2.45))
	kit.box(Mats.cloth(Color(0.12, 0.6, 0.68)), p + Vector3(0, 0.6, 0.45), Vector3(1.55, 0.12, 1.5))
	kit.blob(Mats.cloth(Color(1.0, 0.86, 0.9)), p + Vector3(0, 0.66, -0.85), Vector3(0.5, 0.14, 0.28))
	for sx in [-1.0, 1.0]:
		for sz in [-1.0, 1.0]:
			kit.cylinder(Mats.toy(YELLOW), p + Vector3(sx * 0.95, 0, sz * 1.45), 0.07, 0.07, 2.4, 8)
	for i in 8:
		var x := -0.85 + i * 0.243
		kit.tube(Mats.cloth(RED if i % 2 == 0 else WHITEISH), p + Vector3(x, 2.9, 0), p + Vector3(x, 2.35, 1.5), 0.13, 0.13, 6)
		kit.tube(Mats.cloth(RED if i % 2 == 0 else WHITEISH), p + Vector3(x, 2.9, 0), p + Vector3(x, 2.35, -1.5), 0.13, 0.13, 6)
	_bake(kit)
	MeshKit.collider(self, p + Vector3(0, 0.35, 0), Vector3(1.6, 0.7, 2.6))
	_interact("bed", p, 2.6, "Лечь спать")


func _puzzle() -> void:
	var kit := MeshKit.new()
	var spots := [Vector3(12.0, 0, 10.5), Vector3(14.6, 0, 9.0), Vector3(16.2, 0, 6.4)]
	var cols := [RED, YELLOW, BLUE]
	var ids := ["btn_red", "btn_yellow", "btn_blue"]
	var names := ["Нажать красную", "Нажать жёлтую", "Нажать синюю"]
	for i in 3:
		kit.cylinder(Mats.toy(WHITEISH), spots[i], 0.34, 0.27, 0.9, 16)
		kit.blob(Mats.glow(cols[i], 0.5), spots[i] + Vector3(0, 0.94, 0), Vector3(0.3, 0.17, 0.3))
		MeshKit.collider(self, spots[i] + Vector3(0, 0.5, 0), Vector3(0.6, 1.0, 0.6))
		_interact(ids[i], spots[i], 1.4, names[i])
	_bake(kit)


# ---------- коридор картин ----------

func _wall(kit: MeshKit, a: Vector3, b: Vector3, h: float, mat: Material, flip := false) -> void:
	if flip:
		var t := a
		a = b
		b = t
	var w := a.distance_to(b)
	kit.quad(mat, a, b, b + Vector3(0, h, 0), a + Vector3(0, h, 0), Rect2(0, 0, w / 3.0, h / 3.0))


func _frame(kit: MeshKit, center: Vector3, yaw: float, painting: String) -> void:
	var b := Basis(Vector3.UP, yaw)
	var at := func(x: float, y: float, z: float) -> Vector3: return center + b * Vector3(x, y, z)
	var art := Mats.get_mat(painting, Color.WHITE, 0.5)
	kit.quad(art, at.call(-0.8, -1.0, 0.04), at.call(0.8, -1.0, 0.04), at.call(0.8, 1.0, 0.04), at.call(-0.8, 1.0, 0.04), Rect2(0, 0, 1, 1))
	var gold := Mats.toy(Color(0.86, 0.62, 0.16), 0.22)
	for s in [-1.0, 1.0]:
		kit.tube(gold, at.call(s * 0.86, -1.08, 0.08), at.call(s * 0.86, 1.08, 0.08), 0.09, 0.09, 8)
		kit.tube(gold, at.call(-0.92, s * 1.06, 0.08), at.call(0.92, s * 1.06, 0.08), 0.09, 0.09, 8)
		for s2 in [-1.0, 1.0]:
			kit.blob(gold, at.call(s * 0.86, s2 * 1.06, 0.1), Vector3(0.14, 0.14, 0.09), b)


func _door_panel(id: String, z: float, col: Color) -> void:
	var door := Node3D.new()
	door.position = Vector3(0, 0, z)
	add_child(door)
	var k := MeshKit.new()
	k.box(Mats.toy(col), Vector3(0, 2.7, 0), Vector3(7.0, 5.4, 0.35))
	for s in [-1.0, 1.0]:
		_star(k, Vector3(s * 1.7, 3.0, 0.24), 0.8, Mats.glow(YELLOW, 0.5))
		k.blob(Mats.toy(YELLOW, 0.2), Vector3(s * 0.35, 1.5, 0.22), Vector3(0.14, 0.14, 0.1))
	k.box(Mats.toy(YELLOW), Vector3(0, 2.7, 0.19), Vector3(0.1, 5.4, 0.04))
	k.commit(door)
	MeshKit.collider(door, Vector3(0, 2.7, 0), Vector3(7.0, 5.4, 0.4))
	_interact("door_" + id, Vector3(0, 0, z + 0.9), 1.9, "Дверь")
	_doors[id] = door


func set_door(id: String, open: bool, instant := false) -> void:
	var door: Node3D = _doors[id]
	var want := 5.6 if open else 0.0
	if is_equal_approx(door.position.y, want):
		return
	if not instant:
		Sound.play("door")
	create_tween().tween_property(door, "position:y", want, 0.01 if instant else 1.6).set_trans(Tween.TRANS_SINE)


func _corridor() -> void:
	var kit := MeshKit.new()
	var red := Mats.get_mat("plastic", Color(0.66, 0.05, 0.12), 0.55)
	_wall(kit, Vector3(-3.5, 0, -22), Vector3(-3.5, 0, -44), 5.4, red)
	_wall(kit, Vector3(3.5, 0, -44), Vector3(3.5, 0, -22), 5.4, red)
	var ceil := Mats.get_mat("plastic", Color(0.3, 0.02, 0.1), 0.8)
	kit.quad(ceil, Vector3(-3.5, 5.4, -44), Vector3(3.5, 5.4, -44), Vector3(3.5, 5.4, -22), Vector3(-3.5, 5.4, -22))
	for z in [-26.0, -31.0, -36.0, -41.0]:
		for s in [-1.0, 1.0]:
			kit.tube(Mats.toy(PURPLE), Vector3(s * 3.4, 0, z + 2.5), Vector3(s * 3.4, 5.4, z + 2.5), 0.18, 0.18, 10)
		_star(kit, Vector3(0, 4.9, z), 0.45, Mats.glow(YELLOW, 1.1), Basis(Vector3.RIGHT, PI * 0.5))
	var arts := [[-27.0, -1.0, "paint_spiral"], [-27.0, 1.0, "paint_star"], [-33.0, -1.0, "paint_friends"], [-33.0, 1.0, "paint_spiral"], [-38.5, -1.0, "paint_star"], [-38.5, 1.0, "paint_mother"]]
	for a in arts:
		_frame(kit, Vector3(a[1] * 3.45, 2.5, a[0]), -a[1] * PI * 0.5, a[2])
	_bake(kit)
	for s in [-1.0, 1.0]:
		MeshKit.collider(self, Vector3(s * 4.0, 2.7, -33), Vector3(1.0, 5.4, 22))
	_interact("painting_mother", Vector3(2.7, 0, -38.5), 1.7, "Рассмотреть картину")
	_interact("painting_friends", Vector3(-2.7, 0, -33), 1.7, "Рассмотреть картину")
	_door_panel("corridor", -22.4, PURPLE)
	_door_panel("hall", -44.0, Color(0.2, 0.02, 0.24))
	_omni(Vector3(0, 4.2, -28), Color(1.0, 0.35, 0.3), 9.0, 1.3)
	_omni(Vector3(0, 4.2, -38), Color(1.0, 0.45, 0.45), 9.0, 1.2)


func _terminal(id: String, pos: Vector3, yaw: float) -> Node3D:
	var n := Node3D.new()
	n.position = pos
	n.rotation.y = yaw
	add_child(n)
	var k := MeshKit.new()
	k.cylinder(Mats.toy(Color(0.2, 0.14, 0.26)), Vector3.ZERO, 0.3, 0.12, 0.9, 10)
	k.box(Mats.toy(Color(0.34, 0.26, 0.42)), Vector3(0, 1.18, 0), Vector3(0.86, 0.66, 0.34))
	k.quad(Mats.glow(Color(0.25, 0.95, 0.8), 0.9), Vector3(-0.34, 0.95, 0.18), Vector3(0.34, 0.95, 0.18), Vector3(0.34, 1.43, 0.18), Vector3(-0.34, 1.43, 0.18))
	for i in 4:
		k.box(Mats.color(Color(0.03, 0.2, 0.18)), Vector3(-0.08, 1.34 - i * 0.1, 0.19), Vector3(0.44 - (i % 2) * 0.14, 0.03, 0.005))
	k.commit(n)
	MeshKit.collider(n, Vector3(0, 0.8, 0), Vector3(0.7, 1.6, 0.4))
	_interact(id, Vector3(0, 0, 0.5), 1.7, "Прочитать запись", n)
	things[id] = n
	return n


# ---------- зал экранов ----------

func _hall() -> void:
	var kit := MeshKit.new()
	var wall := Mats.get_mat("plastic", Color(0.16, 0.02, 0.22), 0.3)
	_wall(kit, Vector3(-13, 0, -70), Vector3(13, 0, -70), 11.0, wall, false)
	_wall(kit, Vector3(-13, 0, -44), Vector3(-13, 0, -70), 11.0, wall)
	_wall(kit, Vector3(13, 0, -70), Vector3(13, 0, -44), 11.0, wall)
	_wall(kit, Vector3(-3.5, 0, -44.2), Vector3(-13, 0, -44.2), 11.0, wall)
	_wall(kit, Vector3(13, 0, -44.2), Vector3(3.5, 0, -44.2), 11.0, wall)
	# десятки экранов с помехами
	var screen := Mats.decal("static", 0.55)
	var case := Mats.toy(Color(0.26, 0.14, 0.34))
	for wallside in [[Vector3(-12.8, 0, -57), PI * 0.5, 12.0], [Vector3(12.8, 0, -57), -PI * 0.5, 12.0], [Vector3(0, 0, -69.8), 0.0, 11.5]]:
		var b := Basis(Vector3.UP, wallside[1])
		for i in 14:
			var c: Vector3 = wallside[0] + b * Vector3(_rng.randf_range(-wallside[2], wallside[2]), _rng.randf_range(1.2, 7.0), _rng.randf_range(0.0, 0.3))
			if absf(c.x) < 4.0 and c.z < -68 and c.y > 2.5:
				continue
			var s := _rng.randf_range(0.6, 1.35)
			var tilt := Basis(Vector3.BACK, _rng.randf_range(-0.25, 0.25))
			var tb := b * tilt
			kit.box(case, c, Vector3(s * 1.45, s * 1.15, 0.2), wallside[1], 0, tilt.get_euler().z)
			var f := c + b * Vector3(0, 0, 0.12)
			kit.quad(screen, f + tb * Vector3(-s * 0.62, -s * 0.47, 0), f + tb * Vector3(s * 0.62, -s * 0.47, 0), f + tb * Vector3(s * 0.62, s * 0.47, 0), f + tb * Vector3(-s * 0.62, s * 0.47, 0), Rect2(0, 0, 1, 1))
	_bake(kit)
	MeshKit.collider(self, Vector3(0, 3, -70.5), Vector3(27, 6, 1))
	for s in [-1.0, 1.0]:
		MeshKit.collider(self, Vector3(s * 13.5, 3, -57), Vector3(1, 6, 27))
		MeshKit.collider(self, Vector3(s * 8.5, 3, -43.8), Vector3(10, 6, 0.6))
	_eye = MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(9.5, 9.5)
	_eye.mesh = q
	_eye.material_override = Mats.decal("giant_eye", 0.6)
	_eye.position = Vector3(0, 5.2, -69.5)
	add_child(_eye)
	for i in 3:
		var n := Node3D.new()
		n.position = NODES[i]
		add_child(n)
		var k := MeshKit.new()
		k.cylinder(Mats.toy(Color(0.14, 0.04, 0.2)), Vector3.ZERO, 0.5, 0.34, 0.6, 8)
		k.commit(n)
		var cube := Node3D.new()
		cube.name = "cube"
		cube.position.y = 1.35
		n.add_child(cube)
		var ck := MeshKit.new()
		ck.box(Mats.glow(Color(1.0, 0.08, 0.35), 1.6), Vector3.ZERO, Vector3(0.6, 0.6, 0.6), PI * 0.25, 0.6)
		ck.commit(cube, false)
		MeshKit.collider(n, Vector3(0, 0.6, 0), Vector3(0.9, 1.2, 0.9))
		_interact("node%d" % i, Vector3.ZERO, 1.8, "Отключить узел", n)
		things["node%d" % i] = n
		_stars.append(cube)
	_interact("core", Vector3(0, 0, -64.5), 3.0, "Обратиться к Глазу")
	_omni(Vector3(0, 6, -62), Color(0.95, 0.15, 0.45), 17.0, 1.6)
	_omni(Vector3(-8, 4, -50), Color(0.45, 0.2, 1.0), 12.0, 1.3)
	_omni(Vector3(8, 4, -50), Color(0.7, 0.15, 0.9), 12.0, 1.0)


func set_node_dead(index: int) -> void:
	var cube: Node3D = things["node%d" % index].get_node("cube")
	cube.visible = false


# ---------- предметы и жители ----------

func _pickup(id: String, pos: Vector3, prompt: String, fill: Callable) -> void:
	var n := Node3D.new()
	n.position = pos
	add_child(n)
	var body := Node3D.new()
	body.position.y = 0.7
	n.add_child(body)
	var k := MeshKit.new()
	fill.call(k)
	k.commit(body, false)
	_interact(id, Vector3.ZERO, 1.5, prompt, n)
	things[id] = n
	_stars.append(body)


func _pickups() -> void:
	var spots := star_spots()
	for i in 3:
		_pickup("star%d" % i, spots[i], "Взять звезду", func(k: MeshKit): _star(k, Vector3.ZERO, 0.42, Mats.glow(YELLOW, 1.3)))
	var antenna := func(k: MeshKit):
		var m := Mats.glow(Color(0.75, 0.85, 1.0), 0.5)
		k.tube(m, Vector3(0, -0.3, 0), Vector3(0, 0.35, 0), 0.035, 0.02)
		k.blob(Mats.glow(RED, 1.0), Vector3(0, 0.4, 0), Vector3(0.09, 0.09, 0.09))
		k.torus(m, Vector3(0, 0.1, 0), 0.14, 0.02)
	_pickup("antenna0", Vector3(-3.5, 0, 17.5), "Взять антенну", antenna)
	_pickup("antenna1", Vector3(17.5, 0, -2.5), "Взять антенну", antenna)
	_pickup("mirror", Vector3(17.6, 0, -17.6), "Взять зеркальце", func(k: MeshKit):
		k.torus(Mats.toy(YELLOW, 0.2), Vector3.ZERO, 0.22, 0.05, Basis(Vector3.RIGHT, PI * 0.5))
		k.blob(Mats.glow(Color(0.8, 0.92, 1.0), 0.6), Vector3.ZERO, Vector3(0.21, 0.21, 0.03))
		k.tube(Mats.toy(PINK), Vector3(0, -0.24, 0), Vector3(0, -0.5, 0), 0.05, 0.04))
	_terminal("record1", Vector3(2.4, 0, -42.4), -0.5)
	_terminal("record2", Vector3(-10.8, 0, -60), PI * 0.5)
	_terminal("record3", Vector3(10.8, 0, -66.5), -PI * 0.5)


func _people() -> void:
	for id in HOMES:
		var c := Character.create(self, id, HOMES[id])
		actors[id] = c
		_interact("npc:" + id, Vector3.ZERO, 2.3, "Поговорить: " + c.display_name, c)
		var body := MeshKit.collider(c, Vector3(0, 0.9, 0), Vector3(0.55, 1.8, 0.45))
		body.set_meta("npc", id)


func _process(delta: float) -> void:
	_t += delta
	for i in _stars.size():
		_stars[i].rotation.y += delta * 0.8
	if _eye and actors.has("face"):
		var s := 1.0 + sin(_t * 0.7) * 0.03
		_eye.scale = Vector3(s, 1.0 if fmod(_t, 7.0) > 0.18 else 0.08, 1.0)
