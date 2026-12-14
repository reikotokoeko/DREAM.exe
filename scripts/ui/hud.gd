class_name HUD
extends Control
## Цель, подсказки, уведомления, кнопки журнала и паузы, «системные» сообщения.

signal journal_pressed
signal pause_pressed

var _objective: Label
var _prompt: Label
var _toasts: VBoxContainer
var _system: Label
var _bubble: Label
var _hint: Label
var _fps: Label
var _buttons: HBoxContainer
var _logo: Label
var safe := Vector2(24, 24)


func _ready() -> void:
	UIKit.full(self)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_logo = _make(UIKit.label("DREAM.exe", 34, Color(1.0, 0.66, 0.86)), Control.PRESET_TOP_LEFT)
	_logo.add_theme_constant_override("outline_size", 8)
	_logo.add_theme_color_override("font_outline_color", Color(0.3, 0.02, 0.25, 0.8))
	_logo.custom_minimum_size.x = 300
	_objective = _make(UIKit.label("", 22), Control.PRESET_TOP_LEFT)
	_objective.custom_minimum_size.x = 700
	_prompt = _make(UIKit.label("", 26, UIKit.CREAM, true), Control.PRESET_CENTER)
	_bubble = _make(UIKit.label("", 26, Color.WHITE, true), Control.PRESET_CENTER)
	_system = _make(UIKit.label("", 24, Color(0.55, 1.0, 0.9), true), Control.PRESET_CENTER_TOP)
	_hint = _make(UIKit.label("", 24, UIKit.GOLD, true), Control.PRESET_CENTER_BOTTOM)
	_fps = _make(UIKit.label("", 18), Control.PRESET_CENTER_TOP)
	for l in [_objective, _prompt, _bubble, _system, _hint, _fps]:
		l.add_theme_constant_override("outline_size", 7)
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if l != _objective:
			l.custom_minimum_size.x = 800
	_toasts = VBoxContainer.new()
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_toasts)
	_buttons = HBoxContainer.new()
	_buttons.add_theme_constant_override("separation", 14)
	add_child(_buttons)
	_buttons.add_child(UIKit.button("Журнал", func(): journal_pressed.emit(), 150))
	_buttons.add_child(UIKit.button("Пауза", func(): pause_pressed.emit(), 130))
	resized.connect(_layout)
	_layout()
	Game.toast.connect(toast)


func set_logo(text: String) -> void:
	_logo.text = text


func _make(l: Label, _preset: int) -> Label:
	add_child(l)
	return l


func _layout() -> void:
	var s := size
	_logo.position = safe + Vector2(0, -8)
	_objective.position = safe + Vector2(0, 40)
	_buttons.position = Vector2(s.x - 294 - safe.x, safe.y)
	_toasts.position = Vector2(safe.x, 170)
	_prompt.position = Vector2(s.x * 0.5 - 400, s.y - 150)
	_bubble.position = Vector2(s.x * 0.5 - 400, s.y * 0.2)
	_system.position = Vector2(s.x * 0.5 - 400, 96)
	_hint.position = Vector2(s.x * 0.5 - 400, s.y - 100)
	_fps.position = Vector2(s.x * 0.5 - 400, 4)


func _process(_delta: float) -> void:
	_fps.text = "%d FPS" % Engine.get_frames_per_second() if Settings.show_fps else ""


func refresh() -> void:
	var goal := Quests.current_objective()
	_objective.text = "◆ " + goal if goal != "" else ""


func prompt(text: String) -> void:
	_prompt.text = text


func hint(text: String) -> void:
	_hint.text = text


func toast(text: String) -> void:
	var l := UIKit.label(text, 22, UIKit.GOLD)
	l.add_theme_constant_override("outline_size", 7)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
	l.custom_minimum_size.x = 520
	_toasts.add_child(l)
	var tw := l.create_tween()
	tw.tween_interval(3.2)
	tw.tween_property(l, "modulate:a", 0.0, 0.6)
	tw.tween_callback(l.queue_free)


func system_message(text: String) -> void:
	Sound.play("glitch", 0.5)
	_system.text = text
	for i in 5:
		_system.position.x += randf_range(-14, 14)
		await get_tree().create_timer(0.07, false).timeout
	await get_tree().create_timer(3.0, false).timeout
	_system.text = ""
	_layout()


func bubble(who: String, text: String) -> void:
	_bubble.text = "%s: «%s»" % [who, text]
	await get_tree().create_timer(3.0, false).timeout
	_bubble.text = ""
