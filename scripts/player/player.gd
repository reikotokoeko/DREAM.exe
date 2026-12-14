class_name Player
extends CharacterBody3D
## Управление от третьего лица: камера на «пружине», бег, прыжок, выбор ближайшего предмета.

signal focus_changed(item: Interactable)

const WALK := 3.6
const RUN := 6.0
const JUMP := 6.3
const GRAVITY := 15.0

var touch: TouchControls
var camera: Camera3D
var avatar: Character
var focused: Interactable
var yaw := 0.0
var pitch := -0.28
var moved := 0.0
var spawn := Vector3(0, 0.05, 10)
## Для автотестов: принудительное направление в координатах мира
var override_move := Vector3.ZERO

var _pivot: Node3D
var _arm: SpringArm3D
var _jump_queued := false
var _step := 0.0
var _air := false


func _ready() -> void:
	collision_layer = 4
	collision_mask = 1 | 8
	floor_snap_length = 0.25
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.32
	cap.height = 1.5
	cs.shape = cap
	cs.position.y = 0.75
	add_child(cs)
	avatar = Character.create(self, "hero")
	avatar.make_mirror(Settings.quality > 1)
	_pivot = Node3D.new()
	_pivot.position.y = 1.7
	add_child(_pivot)
	_arm = SpringArm3D.new()
	_arm.spring_length = 4.4
	_arm.collision_mask = 1
	var probe := SphereShape3D.new()
	probe.radius = 0.2
	_arm.shape = probe
	_arm.add_excluded_object(get_rid())
	_pivot.add_child(_arm)
	camera = Camera3D.new()
	camera.fov = 66.0
	camera.near = 0.1
	camera.far = 140.0
	_arm.add_child(camera)


func look_delta(d: Vector2) -> void:
	yaw -= d.x
	pitch = clampf(pitch - d.y, -1.1, 0.45)


func jump() -> void:
	if not Game.busy:
		_jump_queued = true


func _unhandled_input(event: InputEvent) -> void:
	if Game.busy:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		look_delta(event.relative * 0.0025 * Settings.sensitivity)
	elif event is InputEventKey and event.pressed and not event.echo:
		if event.physical_keycode == KEY_E:
			interact()
		elif event.physical_keycode == KEY_SPACE:
			jump()


func interact() -> void:
	if focused and not Game.busy:
		Sound.play("ui_click", 0.6)
		focused.use()


func _physics_process(delta: float) -> void:
	_pivot.rotation = Vector3(pitch, yaw, 0)
	var input := Vector2.ZERO
	var run := false
	if not Game.busy:
		if touch:
			input = touch.move
			run = touch.running
			look_delta(touch.consume_look() * Settings.sensitivity)
		var keys := Vector2(
			float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A)),
			float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W)))
		if keys != Vector2.ZERO:
			input = keys.normalized()
			run = Input.is_physical_key_pressed(KEY_SHIFT)
	var dir := Basis(Vector3.UP, yaw) * Vector3(input.x, 0, input.y)
	if override_move != Vector3.ZERO:
		dir = override_move
	var target := dir * (RUN if run else WALK)
	var accel := 26.0 if is_on_floor() else 12.0
	velocity.x = move_toward(velocity.x, target.x, delta * accel)
	velocity.z = move_toward(velocity.z, target.z, delta * accel)
	if is_on_floor():
		if _jump_queued:
			velocity.y = JUMP
			floor_snap_length = 0.0
			Sound.play("jump", 0.7)
		else:
			floor_snap_length = 0.25
			velocity.y = -0.5
	else:
		velocity.y -= GRAVITY * delta
	_jump_queued = false
	move_and_slide()
	if position.y < -3.0:
		position = spawn
	var speed := Vector2(velocity.x, velocity.z).length()
	moved += speed * delta
	if speed > 0.3:
		avatar.rotation.y = lerp_angle(avatar.rotation.y, atan2(velocity.x, velocity.z), delta * 12.0)
	avatar.walking = clampf(speed / WALK, 0.0, 1.4) if is_on_floor() else 0.0
	if is_on_floor():
		if _air:
			Sound.play("step_tile1", 0.7)
		_step += speed * delta
		if _step > 1.3:
			_step = 0.0
			Sound.play("step_tile%d" % (randi() % 3), 0.45, randf_range(0.92, 1.1))
	_air = not is_on_floor()
	_update_focus()


func _update_focus() -> void:
	var best: Interactable = null
	var best_score := INF
	if not Game.busy:
		var forward := Basis(Vector3.UP, yaw) * Vector3.FORWARD
		for node in get_tree().get_nodes_in_group("interact"):
			var it := node as Interactable
			if not it.available():
				continue
			var to := it.global_position - global_position
			if absf(to.y) > 1.3:
				continue
			to.y = 0
			var dist := to.length()
			if dist > it.radius:
				continue
			# из двух близких выбирается тот, на который смотрит камера
			var score := dist - forward.dot(to.normalized()) * 0.6
			if score < best_score:
				best_score = score
				best = it
	if best != focused:
		focused = best
		focus_changed.emit(focused)
