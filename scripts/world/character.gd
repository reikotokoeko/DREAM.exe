class_name Character
extends Node3D
## Мистер Фэйс, Визор, Флёр, Кролл, Тригон и аватар героя. Модели собраны по листу персонажей.
## mood: 0 — обычный, 1 — сбои, 2 — искажённая версия (узнаваемые черты сохраняются).

const NAMES := {"face": "Мистер Фэйс", "visor": "Визор", "fleur": "Флёр", "kroll": "Кролл", "trigon": "Тригон", "hero": "Вы"}
const HEIGHT := {"face": 2.55, "visor": 2.5, "fleur": 2.5, "kroll": 2.45, "trigon": 2.2, "hero": 1.7}

const SKINNED := ["body", "head", "arm_0", "arm_1", "leg_0", "leg_1", "ear_l", "ear_r", "petals"]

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
var _head_y := 0.0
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
	if char_id == "hero":
		c._build_hero()
	else:
		c._load_model()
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

## Пять друзей: модели из Blender (tools/blender/build_characters.py)
func _load_model() -> void:
	var scene: PackedScene = load("res://assets/models/%s.glb" % id)
	var model := scene.instantiate()
	for child in model.get_children():
		model.remove_child(child)
		_clear_owner(child)
		rig.add_child(child)
	model.free()
	_dress(rig)
	head = rig.get_node("head")
	_head_y = head.position.y
	for i in 2:
		arms.append(rig.get_node("arm_%d" % i))
		legs.append(rig.get_node("leg_%d" % i))
	for expression in ["calm", "sly", "sad", "dark"]:
		_faces[expression] = head.get_node("face_" + expression)
	for part in ["halo", "petals", "ear_l", "ear_r"]:
		var n := head.get_node_or_null(part)
		if n == null:
			n = head.get_node_or_null(part + "_glow")
		if n:
			extras[part] = n
	set_face("calm")


func _clear_owner(n: Node) -> void:
	n.owner = null
	for c in n.get_children():
		_clear_owner(c)


func _dress(n: Node) -> void:
	if n is MeshInstance3D:
		var key := String(n.name)
		if key == "halo":
			n.material_override = Mats.glow(Color(1.0, 0.72, 0.25), 1.1)
		elif key == "halo_glow":
			n.material_override = Mats.glow(Color(0.95, 0.35, 0.68), 1.1)
		elif key.begins_with("red_glow"):
			n.material_override = Mats.glow(Color(1.0, 0.08, 0.2), 1.8)
		elif key.begins_with("screen_lit"):
			n.material_override = Mats.glow(Color(0.93, 0.86, 0.95), 0.22)
		elif key in SKINNED and ResourceLoader.exists("res://assets/models/%s_albedo.png" % id):
			n.material_override = Mats.skin(id)
		else:
			n.material_override = Mats.vinyl()
	for c in n.get_children():
		_dress(c)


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

func set_face(expression: String) -> void:
	for key in _faces:
		_faces[key].visible = key == expression


func set_mood(value: int) -> void:
	mood = value
	set_face("dark" if value >= 2 else "calm")
	for a in arms:
		a.scale = Vector3(1, (1.18 if id == "kroll" else 1.45) if value >= 2 else 1.0, 1)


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
		b.visible = a.visible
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
			extras["halo"].rotation.z = sin(ph * 1.6) * 0.12
		"fleur":  # ленивое покачивание, лепестки медленно вращаются
			sway = sin(ph * 0.8) * 0.06
			head_rot.z = 0.12 + sin(ph * 0.6) * 0.08
			extras["petals"].rotation.z += delta * (0.12 if mood < 2 else 1.4)
		"kroll":  # подпрыгивает и шевелит ушами
			bob = absf(sin(ph * 2.6)) * 0.035
			extras["ear_l"].rotation.z = sin(ph * 2.6) * 0.09
			extras["ear_r"].rotation.z = -sin(ph * 2.6 + 0.6) * 0.12
		"trigon":  # голова парит отдельно от тела
			head.position.y = _head_y + sin(ph * 1.7) * 0.05
			head_rot.z = sin(ph * 0.5) * 0.1
			extras["halo"].rotation.z = sin(ph * 0.9) * 0.1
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
