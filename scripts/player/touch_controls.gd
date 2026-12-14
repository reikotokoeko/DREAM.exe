class_name TouchControls
extends Control
## Мультитач: стик слева, осмотр свайпом справа, кнопки «действие» и «бег».

signal interact_pressed
signal jump_pressed

const STICK_RADIUS := 90.0
const TOP_STRIP := 110.0

var move := Vector2.ZERO
var running := false
var can_interact := false:
	set(v):
		can_interact = v
		queue_redraw()
var active := false:
	set(v):
		active = v
		visible = v
		if not v:
			release()

var safe := Vector2(24, 24)
var _stick_id := -1
var _look_id := -1
var _origin := Vector2.ZERO
var _knob := Vector2.ZERO
var _look := Vector2.ZERO


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func release() -> void:
	_stick_id = -1
	_look_id = -1
	move = Vector2.ZERO
	_look = Vector2.ZERO
	queue_redraw()


func consume_look() -> Vector2:
	var out := _look
	_look = Vector2.ZERO
	return out


func jump_center() -> Vector2:
	return size - Vector2(100, 90) - safe


func run_center() -> Vector2:
	return size - Vector2(245, 75) - safe


func interact_center() -> Vector2:
	return size - Vector2(120, 240) - safe


func _input(event: InputEvent) -> void:
	if not active or get_tree().paused:
		return
	if event is InputEventScreenTouch:
		var p: Vector2 = event.position
		if event.pressed:
			if can_interact and p.distance_to(interact_center()) < 84.0:
				interact_pressed.emit()
			elif p.distance_to(jump_center()) < 70.0:
				jump_pressed.emit()
			elif p.distance_to(run_center()) < 58.0:
				running = not running
			elif p.y < TOP_STRIP:
				return
			elif p.x < size.x * 0.42 and _stick_id == -1:
				_stick_id = event.index
				_origin = p
				_knob = p
			elif _look_id == -1:
				_look_id = event.index
		else:
			if event.index == _stick_id:
				_stick_id = -1
				move = Vector2.ZERO
			elif event.index == _look_id:
				_look_id = -1
		queue_redraw()
	elif event is InputEventScreenDrag:
		if event.index == _stick_id:
			var d: Vector2 = (event.position - _origin).limit_length(STICK_RADIUS)
			_knob = _origin + d
			var v := d / STICK_RADIUS
			move = Vector2.ZERO if v.length() < 0.15 else v
			queue_redraw()
		elif event.index == _look_id:
			# полная ширина экрана ≈ 270° поворота
			_look += event.relative * (4.7 / maxf(size.x, 1.0))


func _draw() -> void:
	var font := get_theme_default_font()
	var origin := _origin if _stick_id != -1 else Vector2(170, size.y - 160) + Vector2(safe.x, -safe.y)
	var knob := _knob if _stick_id != -1 else origin
	draw_circle(origin, STICK_RADIUS, Color(0, 0, 0, 0.2))
	draw_arc(origin, STICK_RADIUS, 0, TAU, 48, Color(1, 1, 1, 0.35), 3.0, true)
	draw_circle(knob, 38.0, Color(1, 1, 1, 0.45))
	_button(font, run_center(), 50.0, "Бег", running, 0.9)
	_button(font, jump_center(), 62.0, "Прыжок", false, 0.9)
	if can_interact:
		_button(font, interact_center(), 66.0, "Действие", true, 1.0)


func _button(font: Font, c: Vector2, r: float, text: String, lit: bool, alpha: float) -> void:
	draw_circle(c, r, Color(0.95, 0.76, 0.36, 0.55 * alpha) if lit else Color(0, 0, 0, 0.28 * alpha))
	draw_arc(c, r, 0, TAU, 48, Color(1, 1, 1, 0.6 * alpha), 3.0, true)
	var fs := 20
	var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	draw_string(font, c + Vector2(-w * 0.5, 7), text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(1, 1, 1, alpha))
