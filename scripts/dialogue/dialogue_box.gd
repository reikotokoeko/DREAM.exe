class_name DialogueBox
extends Control
## Диалоги из data/dialogue/*.json: реплики, выборы, условия и действия.
## Действия узла ("do") выполняются, когда игрок уходит с него.

signal finished

var data := {}
var speaker_npc: Character
var node_id := ""

var _name: Label
var _text: Label
var _choices: VBoxContainer
var _next: Button
var _close: Button
var _visible_chars := 0.0
var _glitched := false


func _ready() -> void:
	data = Game.load_json("res://data/dialogue/story.json")
	UIKit.full(self)
	visible = false
	# касание в любом месте — дальше
	var catcher := Button.new()
	catcher.flat = true
	catcher.focus_mode = Control.FOCUS_NONE
	for s in ["normal", "hover", "pressed"]:
		catcher.add_theme_stylebox_override(s, StyleBoxEmpty.new())
	UIKit.full(catcher)
	catcher.pressed.connect(advance)
	add_child(catcher)
	var margin := MarginContainer.new()
	UIKit.full(margin)
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for side in ["left", "right"]:
		margin.add_theme_constant_override("margin_" + side, 90)
	margin.add_theme_constant_override("margin_bottom", 18)
	margin.add_theme_constant_override("margin_top", 16)
	add_child(margin)
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_END
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_theme_constant_override("separation", 10)
	margin.add_child(column)
	_choices = VBoxContainer.new()
	_choices.size_flags_horizontal = Control.SIZE_SHRINK_END
	_choices.add_theme_constant_override("separation", 10)
	column.add_child(_choices)
	var panel := PanelContainer.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(panel)
	var v := VBoxContainer.new()
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(v)
	var head := HBoxContainer.new()
	v.add_child(head)
	_name = UIKit.label("", 26, UIKit.GOLD)
	_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(_name)
	_close = UIKit.button("Закрыть", close, 140)
	_close.custom_minimum_size.y = 44
	head.add_child(_close)
	_text = UIKit.label("", 27)
	_text.custom_minimum_size.y = 96
	v.add_child(_text)
	_next = UIKit.button("Дальше", advance, 180)
	_next.size_flags_horizontal = Control.SIZE_SHRINK_END
	v.add_child(_next)


func entry_for(npc_id: String) -> String:
	for e in data["entries"].get(npc_id, []):
		if Game.check(e.get("if", [])):
			return e["start"]
	return ""


func open(npc_id: String, npc: Character = null) -> void:
	var start := entry_for(npc_id)
	if start == "":
		return
	speaker_npc = npc
	if npc:
		npc.talking = true
	Game.busy = true
	visible = true
	_show(start)


func _show(id: String) -> void:
	node_id = id
	var node: Dictionary = data["nodes"][id]
	_name.text = data["names"].get(node["who"], node["who"])
	_text.text = node["text"]
	_text.visible_characters = 0
	_visible_chars = 0.0
	_close.visible = not _is_critical(id, {})
	for c in _choices.get_children():
		c.queue_free()
	_next.visible = not node.has("choices")
	_next.text = "Дальше" if node.get("next", "") != "" else "Конец"
	for choice in node.get("choices", []):
		if not Game.check(choice.get("if", [])):
			continue
		var b := UIKit.button(choice["text"], _choose.bind(choice), 520)
		b.visible = false
		_choices.add_child(b)
	# аномалия: на миг проскакивает чужая реплика
	if Game.anomaly_level >= 1 and not _glitched and randf() < 0.18:
		_glitched = true
		var real := _text.text
		_text.text = "…ты это уже слышал. Ты это уже слышал."
		_text.visible_characters = -1
		Sound.play("glitch", 0.4)
		await get_tree().create_timer(0.55).timeout
		if node_id == id:
			_text.text = real
			_text.visible_characters = 0
			_visible_chars = 0.0


## Если дальше по ветке есть действия, закрывать разговор нельзя — иначе можно сломать задание
func _is_critical(id: String, seen: Dictionary) -> bool:
	if id == "" or seen.has(id):
		return false
	seen[id] = true
	var node: Dictionary = data["nodes"][id]
	if node.has("do") or _is_critical(node.get("next", ""), seen):
		return true
	for c in node.get("choices", []):
		if c.has("do") or _is_critical(c.get("next", ""), seen):
			return true
	return false


func _process(delta: float) -> void:
	if not visible or _text.visible_characters == -1:
		return
	var total := _text.text.length()
	var before := int(_visible_chars)
	_visible_chars = minf(_visible_chars + delta * 48.0, total)
	_text.visible_characters = int(_visible_chars)
	if int(_visible_chars) / 3 != before / 3 and node_id != "":
		var who: String = data["nodes"][node_id]["who"]
		Sound.play("voice_" + who, 0.5, randf_range(0.9, 1.12))
	if int(_visible_chars) >= total:
		_text.visible_characters = -1
		for c in _choices.get_children():
			c.visible = true


func advance() -> void:
	if not visible:
		return
	if _text.visible_characters != -1:
		_visible_chars = _text.text.length()
		return
	var node: Dictionary = data["nodes"][node_id]
	if node.has("choices"):
		return
	_leave(node, node.get("next", ""))


func _choose(choice: Dictionary) -> void:
	var node: Dictionary = data["nodes"][node_id]
	var actions: Array = node.get("do", []) + choice.get("do", [])
	_leave({"do": actions}, choice.get("next", ""))


func _leave(node: Dictionary, next: String) -> void:
	var actions: Array = node.get("do", [])
	if next != "":
		Game.run_actions(actions)
		_show(next)
	else:
		# сначала закрываем окно: действие может запустить кат-сцену
		close()
		Game.run_actions(actions)


func close() -> void:
	visible = false
	node_id = ""
	Game.busy = false
	if speaker_npc:
		speaker_npc.talking = false
	finished.emit()
