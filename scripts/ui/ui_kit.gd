class_name UIKit
extends RefCounted
## Общая тема и заготовки экранов.

const CREAM := Color(0.97, 0.93, 0.82)
const GOLD := Color(0.95, 0.76, 0.36)


static func box(color: Color, radius := 14, pad := 18, border := Color.TRANSPARENT) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(radius)
	s.set_content_margin_all(pad)
	if border.a > 0:
		s.border_color = border
		s.set_border_width_all(2)
	return s


static func theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 24
	t.set_stylebox("normal", "Button", box(Color(0.12, 0.13, 0.17, 0.85), 12, 14, Color(1, 1, 1, 0.18)))
	t.set_stylebox("hover", "Button", box(Color(0.2, 0.2, 0.25, 0.92), 12, 14, Color(1, 1, 1, 0.3)))
	t.set_stylebox("pressed", "Button", box(Color(0.5, 0.38, 0.18, 0.95), 12, 14, GOLD))
	t.set_stylebox("disabled", "Button", box(Color(0.1, 0.1, 0.12, 0.5), 12, 14))
	t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	t.set_color("font_color", "Button", CREAM)
	t.set_color("font_color", "Label", CREAM)
	t.set_color("default_color", "RichTextLabel", CREAM)
	t.set_stylebox("panel", "PanelContainer", box(Color(0.07, 0.075, 0.1, 0.92), 18, 24, Color(0.95, 0.76, 0.36, 0.35)))
	return t


static func label(text: String, size := 24, color := CREAM, center := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if center:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	return l


static func button(text: String, on_press: Callable, width := 320.0) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(width, 62)
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(func():
		Sound.play("ui_click")
		on_press.call())
	return b


static func full(c: Control) -> Control:
	c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return c


## Затемнение + панель по центру. Возвращает [корень, VBox для содержимого]
static func modal(width: float, title: String, dim := 0.55) -> Array:
	var root := ColorRect.new()
	root.color = Color(0, 0, 0, dim)
	full(root)
	var center := CenterContainer.new()
	full(center)
	root.add_child(center)
	var panel := PanelContainer.new()
	panel.custom_minimum_size.x = width
	center.add_child(panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	panel.add_child(v)
	if title != "":
		v.add_child(label(title, 32, GOLD, true))
	return [root, v]


static func scroll(height: float) -> Array:
	var s := ScrollContainer.new()
	s.custom_minimum_size.y = height
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 10)
	s.add_child(v)
	return [s, v]
