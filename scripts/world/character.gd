class_name Character
extends Node3D
## Мистер Фэйс, Визор, Флёр, Кролл, Тригон и аватар героя. Модели собраны по листу персонажей.
## mood: 0 — обычный, 1 — сбои, 2 — искажённая версия (узнаваемые черты сохраняются).

const NAMES := {"face": "Мистер Фэйс", "visor": "Визор", "fleur": "Флёр", "kroll": "Кролл", "trigon": "Тригон", "hero": "Вы"}
const HEIGHT := {"face": 2.55, "visor": 2.5, "fleur": 2.5, "kroll": 2.45, "trigon": 2.2, "hero": 1.7}

var id := ""
var display_name := ""
var mood := 0
var talking := false
var frozen := 0.0
var walking := 0.0
var look_target: Node3D
var home_yaw := 0.0
var mirror: Node3D

var rig: Node3D
var head: Node3D
var arms: Array[Node3D] = []
var legs: Array[Node3D] = []
var extras := {}
var _faces := {}
var _skull: MeshInstance3D
var _pairs: Array = []
var _t := 0.0


static func create(parent: Node3D, char_id: String, pos := Vector3.ZERO, yaw := 0.0) -> Character:
	var c := Character.new()
	c.id = char_id
	c.display_name = NAMES[char_id]
	c.position = pos
	c.rotation.y = yaw
	c.home_yaw = yaw
	parent.add_child(c)
	c.rig = Node3D.new()
	c.add_child(c.rig)
	c.call("_build_" + char_id)
	return c


# ---------- кирпичики ----------

func _node(parent: Node3D, pos := Vector3.ZERO) -> Node3D:
	var n := Node3D.new()
	n.position = pos
	parent.add_child(n)
	return n


func _part(parent: Node3D, pos: Vector3, fill: Callable) -> Node3D:
	var n := _node(parent, pos)
	var k := MeshKit.new()
	k.tile = 0.6
	fill.call(k)
	k.commit(n)
	return n


func _sphere(parent: Node3D, radius: float, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var m := SphereMesh.new()
	m.radius = radius
	m.height = radius * 2.0
	m.radial_segments = 32
	m.rings = 18
	mi.mesh = m
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _plane(parent: Node3D, pos: Vector3, size: Vector2, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = size
	mi.mesh = q
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


## Бант-бабочка
func _bow(k: MeshKit, c: Vector3, col: Color, s := 1.0) -> void:
	var m := Mats.toy(col, 0.4)
	for side in [-1.0, 1.0]:
		k.tube(m, c, c + Vector3(side * 0.19 * s, 0.01, 0), 0.025 * s, 0.1 * s, 10)
		k.blob(m, c + Vector3(side * 0.19 * s, 0.01, 0), Vector3(0.05, 0.1, 0.07) * s)
	k.blob(m, c, Vector3(0.055, 0.055, 0.075) * s)


## Мультяшная кисть в перчатке: ладонь и четыре пальца вниз
func _glove(k: MeshKit, c: Vector3, col: Color, side: float) -> void:
	var m := Mats.toy(col, 0.5)
	k.blob(m, c, Vector3(0.085, 0.095, 0.06))
	for i in 3:
		var x := (i - 1) * 0.05
		k.tube(m, c + Vector3(x, -0.05, 0), c + Vector3(x * 1.6, -0.17, 0.01), 0.027, 0.023, 6)
		k.blob(m, c + Vector3(x * 1.6, -0.17, 0.01), Vector3(0.024, 0.024, 0.024), Basis(), 8, 5)
	k.tube(m, c, c + Vector3(-side * 0.11, -0.07, 0.04), 0.032, 0.024, 6)
	k.torus(m, c + Vector3(0, 0.09, 0), 0.05, 0.025, Basis(), 12)


func _arm(side: float, shoulder: Vector3, length: float, fill: Callable) -> Node3D:
	var a := _part(rig, Vector3(shoulder.x * side, shoulder.y, shoulder.z), func(k: MeshKit): fill.call(k, side, length))
	a.rotation.z = side * 0.16
	arms.append(a)
	return a


func _leg(side: float, hip: Vector3, fill: Callable) -> void:
	legs.append(_part(rig, Vector3(hip.x * side, hip.y, hip.z), func(k: MeshKit): fill.call(k, side)))


# ---------- персонажи ----------

func _build_face() -> void:
	var black := Mats.toy(Color(0.09, 0.06, 0.11), 0.35)
	var red := Mats.toy(Color(0.82, 0.08, 0.14), 0.3)
	for s in [-1.0, 1.0]:
		_leg(s, Vector3(0.1, 1.2, 0), func(k: MeshKit, side: float):
			k.tube(black, Vector3.ZERO, Vector3(side * 0.09, -1.06, 0), 0.042, 0.036)
			k.blob(red, Vector3(side * 0.11, -1.1, 0.07), Vector3(0.12, 0.1, 0.2)))
		_arm(s, Vector3(0.07, 1.66, 0), 0.85, func(k: MeshKit, side: float, ln: float):
			k.tube(black, Vector3.ZERO, Vector3(side * 0.16, -ln, 0), 0.032, 0.03)
			_glove(k, Vector3(side * 0.165, -ln - 0.09, 0), Color(0.96, 0.95, 0.93), side))
	_part(rig, Vector3.ZERO, func(k: MeshKit):
		k.tube(black, Vector3(0, 1.16, 0), Vector3(0, 1.7, 0), 0.075, 0.055, 10)
		k.blob(black, Vector3(0, 1.2, 0), Vector3(0.12, 0.09, 0.09))
		_bow(k, Vector3(0, 1.66, 0.08), Color(0.85, 0.08, 0.14), 1.15))
	head = _node(rig, Vector3(0, 2.04, 0))
	_skull = _sphere(head, 0.35, _face_mat("face_mr_happy"))
	_faces = {"calm": "face_mr_happy", "sly": "face_mr_sly", "sad": "face_mr_sad", "dark": "face_mr_hollow"}
	var hat := _part(head, Vector3(0.03, 0.31, -0.02), func(k: MeshKit):
		k.cylinder(black, Vector3.ZERO, 0.29, 0.29, 0.035, 24)
		k.cylinder(black, Vector3(0, 0.03, 0), 0.19, 0.2, 0.3, 24)
		k.cylinder(red, Vector3(0, 0.05, 0), 0.198, 0.2, 0.07, 24))
	hat.rotation.z = -0.1


func _build_visor() -> void:
	var white := Mats.cloth(Color(0.93, 0.84, 0.92))
	var dark := Mats.cloth(Color(0.14, 0.07, 0.17))
	var case := Mats.toy(Color(0.56, 0.34, 0.66), 0.4)
	for s in [-1.0, 1.0]:
		_leg(s, Vector3(0.13, 1.18, 0), func(k: MeshKit, side: float):
			var m: Material = white if side < 0 else dark
			k.tube(Mats.toy(Color(0.93, 0.88, 0.92)), Vector3.ZERO, Vector3(side * 0.02, -0.45, 0), 0.06, 0.045)
			k.tube(m, Vector3(side * 0.02, -0.45, 0), Vector3(side * 0.03, -0.98, 0), 0.045, 0.13, 12)
			k.blob(m, Vector3(side * 0.04, -1.09, 0.05), Vector3(0.14, 0.11, 0.2))
			k.blob(white, Vector3(side * 0.04, -1.14, 0.06), Vector3(0.155, 0.05, 0.22)))
		_arm(s, Vector3(0.17, 1.68, 0), 0.78, func(k: MeshKit, side: float, ln: float):
			k.tube(white, Vector3.ZERO, Vector3(side * 0.08, -ln * 0.45, 0), 0.055, 0.05)
			k.tube(white, Vector3(side * 0.08, -ln * 0.45, 0), Vector3(side * 0.17, -ln, 0), 0.05, 0.2, 12)
			_glove(k, Vector3(side * 0.18, -ln - 0.07, 0), Color(0.6, 0.45, 0.68), side))
	_part(rig, Vector3.ZERO, func(k: MeshKit):
		k.lathe(dark, [Vector3(1.0, 0.2, 0.15), Vector3(1.18, 0.22, 0.17), Vector3(1.3, 0.12, 0.1), Vector3(1.6, 0.18, 0.12), Vector3(1.74, 0.07, 0.06)], 16)
		for i in 9:
			var a := TAU * i / 9
			k.blob(white, Vector3(sin(a) * 0.19, 1.0, cos(a) * 0.14), Vector3(0.07, 0.045, 0.06))
		for i in 3:
			k.blob(Mats.toy(Color(0.95, 0.72, 0.25), 0.25), Vector3(0, 1.32 + i * 0.1, 0.11 + i * 0.012), Vector3(0.025, 0.025, 0.02))
		_bow(k, Vector3(0, 1.7, 0.12), Color(0.95, 0.68, 0.22), 1.2)
		k.tube(case, Vector3(0, 1.74, 0), Vector3(0, 1.86, 0), 0.04, 0.04))
	head = _node(rig, Vector3(0, 2.13, 0))
	_part(head, Vector3.ZERO, func(k: MeshKit):
		k.box(case, Vector3(0, 0, -0.04), Vector3(0.74, 0.62, 0.4))
		var rimm := Mats.toy(Color(0.7, 0.48, 0.78), 0.35)
		for s in [-1.0, 1.0]:
			k.tube(rimm, Vector3(-0.36, s * 0.3, 0.17), Vector3(0.36, s * 0.3, 0.17), 0.035, 0.035)
			k.tube(rimm, Vector3(s * 0.36, -0.3, 0.17), Vector3(s * 0.36, 0.3, 0.17), 0.035, 0.035)
		k.blob(case, Vector3(0, 0, -0.27), Vector3(0.26, 0.22, 0.14))
		_bow(k, Vector3(0.3, 0.34, 0.1), Color(0.75, 0.08, 0.2), 0.7)
		for i in 2:
			k.blob(Mats.toy(Color(0.2, 0.08, 0.25)), Vector3(0.38, -0.08 - i * 0.14, 0.02), Vector3(0.03, 0.045, 0.045)))
	_skull = _plane(head, Vector3(0, 0, 0.162), Vector2(0.66, 0.54), Mats.decal("screen_calm", 0.35))
	_faces = {"calm": "screen_calm", "sly": "screen_wide", "sad": "screen_cross", "dark": "screen_void"}
	extras["halo"] = _part(head, Vector3(0, 0.55, 0), func(k: MeshKit): k.torus(Mats.glow(Color(1.0, 0.8, 0.3), 1.4), Vector3.ZERO, 0.25, 0.026))
	extras["halo"].rotation.z = 0.12


func _build_fleur() -> void:
	var skin := Mats.toy(Color(0.93, 0.62, 0.74), 0.45)
	var wine := Mats.cloth(Color(0.42, 0.05, 0.18))
	var pale := Mats.cloth(Color(0.96, 0.74, 0.84))
	var petal := Mats.toy(Color(0.86, 0.09, 0.26), 0.4)
	for s in [-1.0, 1.0]:
		_leg(s, Vector3(0.08, 1.2, 0), func(k: MeshKit, side: float):
			k.tube(skin, Vector3.ZERO, Vector3(side * 0.04, -1.08, 0), 0.055, 0.03)
			k.tube(wine, Vector3(side * 0.04, -1.1, 0), Vector3(side * 0.06, -1.17, 0.26), 0.07, 0.008))
		_arm(s, Vector3(0.14, 1.67, 0), 0.8, func(k: MeshKit, side: float, ln: float):
			k.tube(wine, Vector3.ZERO, Vector3(side * 0.08, -ln * 0.5, 0), 0.04, 0.035)
			k.tube(pale, Vector3(side * 0.08, -ln * 0.5, 0), Vector3(side * 0.17, -ln, 0), 0.04, 0.17, 12)
			_glove(k, Vector3(side * 0.175, -ln - 0.06, 0), Color(0.8, 0.3, 0.52), side))
	_part(rig, Vector3.ZERO, func(k: MeshKit):
		k.lathe(wine, [Vector3(1.02, 0.17, 0.13), Vector3(1.36, 0.09, 0.075), Vector3(1.6, 0.14, 0.1), Vector3(1.74, 0.055, 0.05)], 16)
		# асимметричная юбка из лепестков-клиньев
		for i in 7:
			var a := TAU * i / 7 + 0.3
			var low := 0.5 if i % 2 == 0 else 0.75
			k.tube(pale if i % 3 != 0 else wine, Vector3(sin(a) * 0.09, 1.16, cos(a) * 0.07), Vector3(sin(a) * 0.26, low, cos(a) * 0.21), 0.07, 0.1, 8)
		k.tube(wine, Vector3(0.1, 1.55, 0.06), Vector3(0.17, 0.78, 0.17), 0.02, 0.07)
		_bow(k, Vector3(0, 1.7, 0.09), Color(0.97, 0.72, 0.84), 1.15)
		k.tube(skin, Vector3(0, 1.72, 0), Vector3(0, 1.9, 0), 0.035, 0.035))
	head = _node(rig, Vector3(0, 2.1, 0))
	extras["petals"] = _part(head, Vector3(0, 0, -0.07), func(k: MeshKit):
		for i in 9:
			var a := TAU * i / 9
			var b := Basis(Vector3.BACK, a)
			k.blob(petal, b * Vector3(0, 0.37, 0), Vector3(0.155, 0.19, 0.07), b)
			k.blob(Mats.toy(Color(0.62, 0.02, 0.2)), b * Vector3(0, 0.33, 0.055), Vector3(0.022, 0.11, 0.02), b))
	_skull = _sphere(head, 0.29, _face_mat("face_fleur_calm"))
	_faces = {"calm": "face_fleur_calm", "sly": "face_fleur_happy", "sad": "face_fleur_calm", "dark": "face_fleur_evil"}


func _build_kroll() -> void:
	var fur := Mats.cloth(Color(0.82, 0.73, 0.93))
	var suit := Mats.cloth(Color(0.45, 0.3, 0.68))
	var patch := Mats.cloth(Color(0.24, 0.12, 0.4))
	var cream := Color(0.96, 0.86, 0.7)
	for s in [-1.0, 1.0]:
		_leg(s, Vector3(0.14, 1.05, 0), func(k: MeshKit, side: float):
			k.tube(suit, Vector3(0, 0.05, 0), Vector3(side * 0.08, -0.9, 0), 0.12, 0.22, 14)
			k.blob(Mats.toy(Color(0.95, 0.91, 0.96)), Vector3(side * 0.09, -0.96, 0.07), Vector3(0.17, 0.11, 0.24))
			if side < 0:
				k.box(patch, Vector3(-0.07, -0.42, 0.165), Vector3(0.11, 0.13, 0.02), 0, -0.1, 0.2))
		_arm(s, Vector3(0.22, 1.62, 0), 0.68, func(k: MeshKit, side: float, ln: float):
			k.tube(suit, Vector3.ZERO, Vector3(side * 0.13, -ln, 0), 0.085, 0.09)
			k.blob(fur, Vector3(side * 0.135, -ln - 0.01, 0), Vector3(0.11, 0.075, 0.1))
			_glove(k, Vector3(side * 0.14, -ln - 0.13, 0), Color(0.96, 0.93, 0.98), side))
	_part(rig, Vector3.ZERO, func(k: MeshKit):
		k.lathe(suit, [Vector3(0.95, 0.24, 0.17), Vector3(1.1, 0.25, 0.18), Vector3(1.35, 0.19, 0.14), Vector3(1.64, 0.22, 0.14), Vector3(1.75, 0.08, 0.07)], 18)
		for s in [-1.0, 1.0]:
			k.tube(patch, Vector3(s * 0.11, 1.3, 0.16), Vector3(s * 0.15, 1.66, 0.12), 0.025, 0.025)
			k.blob(Mats.toy(Color(0.95, 0.75, 0.3), 0.3), Vector3(s * 0.11, 1.32, 0.18), Vector3(0.03, 0.03, 0.02))
		k.box(patch, Vector3(0, 1.22, 0.175), Vector3(0.2, 0.15, 0.025))
		k.box(Mats.toy(Color(0.95, 0.66, 0.75)), Vector3(-0.1, 1.12, 0.18), Vector3(0.07, 0.07, 0.02), 0, 0, 0.78)
		_bow(k, Vector3(0, 1.71, 0.14), cream, 1.35))
	head = _node(rig, Vector3(0, 2.08, 0))
	_skull = _sphere(head, 0.33, _face_mat("face_kroll_calm"))
	_faces = {"calm": "face_kroll_calm", "sly": "face_kroll_calm", "sad": "face_kroll_calm", "dark": "face_kroll_torn"}
	# одно ухо стоит, второе свисает
	extras["ear_l"] = _part(head, Vector3(-0.13, 0.27, 0), func(k: MeshKit):
		var b := Basis(Vector3.BACK, 0.35)
		k.blob(fur, b * Vector3(0, 0.3, 0), Vector3(0.11, 0.34, 0.07), b)
		k.blob(Mats.cloth(Color(0.62, 0.44, 0.74)), b * Vector3(0, 0.31, 0.055), Vector3(0.05, 0.24, 0.025), b))
	extras["ear_r"] = _part(head, Vector3(0.14, 0.27, 0), func(k: MeshKit):
		var b := Basis(Vector3.BACK, -0.75)
		k.blob(fur, b * Vector3(0, 0.2, 0), Vector3(0.1, 0.23, 0.07), b)
		var b2 := Basis(Vector3.BACK, -2.25)
		k.blob(fur, b * Vector3(0, 0.38, 0) + b2 * Vector3(0, 0.2, 0), Vector3(0.095, 0.24, 0.06), b2))


func _build_trigon() -> void:
	var black := Mats.toy(Color(0.09, 0.06, 0.12), 0.35)
	var white := Mats.toy(Color(0.95, 0.93, 0.95), 0.4)
	for s in [-1.0, 1.0]:
		_leg(s, Vector3(0.08, 0.95, 0), func(k: MeshKit, side: float):
			for i in 8:
				var a := Vector3(side * 0.012 * i, -0.105 * i, 0)
				k.tube(white if i % 2 == 0 else black, a, a + Vector3(side * 0.012, -0.105, 0), 0.034, 0.034)
			k.blob(black, Vector3(side * 0.1, -0.88, 0.06), Vector3(0.09, 0.075, 0.17))
			k.tube(black, Vector3(side * 0.1, -0.89, 0.18), Vector3(side * 0.11, -0.85, 0.3), 0.05, 0.008))
		_arm(s, Vector3(0.06, 1.3, 0), 0.66, func(k: MeshKit, side: float, ln: float):
			k.tube(black, Vector3.ZERO, Vector3(side * 0.18, -ln, 0), 0.028, 0.028)
			_glove(k, Vector3(side * 0.185, -ln - 0.08, 0), Color(0.96, 0.95, 0.96), side))
	_part(rig, Vector3.ZERO, func(k: MeshKit):
		k.tube(black, Vector3(0, 0.92, 0), Vector3(0, 1.45, 0), 0.06, 0.045)
		_bow(k, Vector3(0, 1.33, 0.07), Color(0.85, 0.08, 0.16), 1.0))
	head = _node(rig, Vector3(0, 1.82, 0))
	_part(head, Vector3.ZERO, func(k: MeshKit):
		var m := Mats.toy(Color(0.96, 0.93, 0.95), 0.4)
		var p := [Vector3(-0.6, -0.34, 0), Vector3(0.6, -0.34, 0), Vector3(0, 0.62, 0)]
		var f := Vector3(0, 0, 0.11)
		var uv := [Vector2(0, 1), Vector2(1, 1), Vector2(0.5, 0)]
		k.tri(m, [p[0] + f, p[1] + f, p[2] + f], [Vector3.BACK, Vector3.BACK, Vector3.BACK], uv)
		k.tri(m, [p[1] - f, p[0] - f, p[2] - f], [Vector3.FORWARD, Vector3.FORWARD, Vector3.FORWARD], uv)
		for i in 3:
			var a: Vector3 = p[i]
			var b: Vector3 = p[(i + 1) % 3]
			k.quad(m, a + f, a - f, b - f, b + f)
			for z in [-1.0, 1.0]:
				k.tube(m, a + f * z, b + f * z, 0.025, 0.025, 6)
			k.blob(m, a, Vector3(0.04, 0.04, 0.12)))
	_skull = _plane(head, Vector3(0, -0.02, 0.14), Vector2(0.56, 0.56), Mats.decal("eye_calm"))
	_faces = {"calm": "eye_calm", "sly": "eye_wide", "sad": "eye_cross", "dark": "eye_void"}
	extras["halo"] = _part(head, Vector3(0, 0.84, 0), func(k: MeshKit): k.torus(Mats.glow(Color(1.0, 0.55, 0.75), 1.3), Vector3.ZERO, 0.24, 0.018))
	extras["halo"].rotation = Vector3(0.3, 0, -0.2)


## Аватар героя: намеренно простой, «недоделанный» — он единственный настоящий человек
func _build_hero() -> void:
	var suit := Mats.cloth(Color(0.12, 0.62, 0.66))
	var dark := Mats.cloth(Color(0.08, 0.26, 0.34))
	var skin := Mats.toy(Color(0.97, 0.9, 0.82), 0.55)
	var ink := Mats.color(Color(0.09, 0.04, 0.1), 0.3)
	var yellow := Color(0.98, 0.76, 0.2)
	for s in [-1.0, 1.0]:
		_leg(s, Vector3(0.11, 0.66, 0), func(k: MeshKit, side: float):
			k.tube(dark, Vector3.ZERO, Vector3(side * 0.02, -0.52, 0), 0.075, 0.065)
			k.blob(Mats.toy(yellow), Vector3(side * 0.02, -0.58, 0.05), Vector3(0.1, 0.08, 0.16)))
		_arm(s, Vector3(0.18, 1.03, 0), 0.34, func(k: MeshKit, side: float, ln: float):
			k.tube(suit, Vector3.ZERO, Vector3(side * 0.06, -ln, 0), 0.062, 0.052)
			_glove(k, Vector3(side * 0.065, -ln - 0.07, 0), Color(0.95, 0.95, 0.97), side))
	_part(rig, Vector3.ZERO, func(k: MeshKit):
		k.lathe(suit, [Vector3(0.6, 0.14, 0.11), Vector3(0.75, 0.19, 0.15), Vector3(1.02, 0.18, 0.13), Vector3(1.12, 0.08, 0.07)], 16)
		k.torus(Mats.toy(yellow), Vector3(0, 1.1, 0), 0.11, 0.045)
		k.tube(Mats.toy(yellow), Vector3(0.05, 1.08, -0.13), Vector3(0.16, 0.78, -0.24), 0.05, 0.02))
	head = _node(rig, Vector3(0, 1.38, 0))
	_part(head, Vector3.ZERO, func(k: MeshKit):
		k.blob(skin, Vector3.ZERO, Vector3(0.28, 0.27, 0.26), Basis(), 24, 16)
		for s in [-1.0, 1.0]:
			k.blob(ink, Vector3(s * 0.095, 0.01, 0.243), Vector3(0.04, 0.062, 0.022))
			k.blob(Mats.color(Color.WHITE), Vector3(s * 0.095 + 0.012, 0.035, 0.262), Vector3(0.012, 0.014, 0.008))
		k.tube(Mats.toy(Color(0.12, 0.62, 0.66)), Vector3(0, 0.25, 0), Vector3(0.1, 0.42, -0.02), 0.045, 0.008))


# ---------- жизнь ----------

func _face_mat(texture: String) -> StandardMaterial3D:
	return Mats.get_mat(texture, Color.WHITE, 0.4)


func set_face(expression: String) -> void:
	if not _faces.has(expression):
		return
	var t: String = _faces[expression]
	if id == "visor":
		_skull.material_override = Mats.decal(t, 0.5 if expression == "dark" else 0.35)
	elif id == "trigon":
		_skull.material_override = Mats.decal(t, 0.8 if expression == "dark" else 0.0)
	else:
		_skull.material_override = _face_mat(t)


func set_mood(value: int) -> void:
	mood = value
	set_face("dark" if value >= 2 else "calm")
	for a in arms:
		a.scale = Vector3(1, 1.45 if value >= 2 else 1.0, 1)


## Отражение в полу: копия модели вверх ногами, повторяющая все движения
func make_mirror(on: bool) -> void:
	if mirror:
		mirror.queue_free()
		mirror = null
		_pairs = []
	if not on:
		return
	mirror = Node3D.new()
	add_child(mirror)
	mirror.scale = Vector3(1, -1, 1)
	var copy := rig.duplicate()
	mirror.add_child(copy)
	_pair(rig, copy)


func _pair(a: Node, b: Node) -> void:
	_pairs.append([a, b])
	if b is GeometryInstance3D:
		b.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in a.get_child_count():
		_pair(a.get_child(i), b.get_child(i))


func _process(delta: float) -> void:
	for p in _pairs:
		var a: Node3D = p[0]
		var b: Node3D = p[1]
		b.transform = a.transform
		if a is MeshInstance3D:
			b.material_override = a.material_override
	if frozen > 0.0:
		frozen -= delta
		return
	_t += delta
	var ph := _t + id.length() * 1.7
	var breathe := sin(ph * 2.0)
	var bob := breathe * 0.012
	var head_rot := Vector3(0, 0, 0)
	var sway := 0.0
	match id:
		"face":  # покачивается, как метроном, и наклоняет голову
			sway = sin(ph * 1.3) * 0.045
			head_rot.z = sin(ph * 1.3 + 0.8) * 0.14
		"visor":  # резкие «кадровые» движения головой
			head_rot.y = snappedf(sin(ph * 0.7) * 0.35, 0.175)
			extras["halo"].rotation.y += delta * 1.6
		"fleur":  # ленивое покачивание, лепестки медленно вращаются
			sway = sin(ph * 0.8) * 0.06
			head_rot.z = 0.12 + sin(ph * 0.6) * 0.08
			extras["petals"].rotation.z += delta * (0.12 if mood < 2 else 1.4)
		"kroll":  # подпрыгивает и шевелит ушами
			bob = absf(sin(ph * 2.6)) * 0.035
			extras["ear_l"].rotation.z = sin(ph * 2.6) * 0.09
			extras["ear_r"].rotation.z = -sin(ph * 2.6 + 0.6) * 0.12
		"trigon":  # голова парит отдельно от тела
			head.position.y = 1.82 + sin(ph * 1.7) * 0.05
			head_rot.z = sin(ph * 0.5) * 0.1
			extras["halo"].rotation.y += delta * 0.9
	if walking > 0.05:
		var step := sin(_t * 9.0 * walking)
		for i in legs.size():
			legs[i].rotation.x = step * 0.6 * (1.0 if i == 0 else -1.0)
		for i in arms.size():
			arms[i].rotation.x = step * 0.55 * (-1.0 if i == 0 else 1.0)
		bob = absf(cos(_t * 9.0 * walking)) * 0.05
	else:
		for l in legs:
			l.rotation.x = lerpf(l.rotation.x, 0.0, delta * 8.0)
		for i in arms.size():
			var gesture := 0.0
			if talking:
				gesture = -0.9 + sin(_t * 6.0) * 0.25 if i == 1 else sin(_t * 3.0) * 0.1
			arms[i].rotation.x = lerp_angle(arms[i].rotation.x, gesture + breathe * 0.02, delta * 7.0)
	if mood >= 1 and randf() < delta * (0.6 if mood == 1 else 2.5):
		head_rot.z += randf_range(-0.6, 0.6)
		head.rotation.z = head_rot.z
		rig.position.x = randf_range(-0.05, 0.05)
	else:
		rig.position.x = lerpf(rig.position.x, 0.0, delta * 10.0)
	rig.position.y = bob
	rig.rotation.z = sway
	if id == "hero":
		return
	var yaw := home_yaw
	if look_target:
		var to := look_target.global_position - global_position
		if talking or mood >= 2 or to.length() < 5.0:
			var want := atan2(to.x, to.z)
			if talking or mood >= 2:
				yaw = want
			head_rot.y += clampf(wrapf(want - rotation.y, -PI, PI), -0.9, 0.9)
	rotation.y = lerp_angle(rotation.y, yaw, delta * (6.0 if talking else 2.5))
	head.rotation.y = lerp_angle(head.rotation.y, head_rot.y, delta * 6.0)
	head.rotation.z = lerp_angle(head.rotation.z, head_rot.z, delta * 6.0)


func place(pos: Vector3, yaw: float) -> void:
	position = pos
	home_yaw = yaw
	rotation.y = yaw
