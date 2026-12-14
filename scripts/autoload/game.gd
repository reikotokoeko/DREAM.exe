extends Node
## Состояние истории: флаги, инвентарь, записки, выборы. Без знания о конкретных сценах.

signal changed
signal story_event(id: String)
signal toast(text: String)

var flags := {}
var inventory: Array = []
var notes: Array = []
var choices: Array = []
var seen_anomalies: Array = []
var relations := {}
var chapter := 1
var anomaly_level := 0
## true, пока открыт диалог/меню: игрок и аномалии ждут
var busy := false

var items := {}


func _ready() -> void:
	items = load_json("res://data/items.json")


func load_json(path: String) -> Variant:
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	if data == null:
		push_error("Не удалось прочитать " + path)
		return {}
	return data


func reset() -> void:
	flags = {}
	inventory = []
	notes = []
	choices = []
	seen_anomalies = []
	relations = {}
	chapter = 1
	anomaly_level = 0
	busy = false


func has(flag: String) -> bool:
	return flags.has(flag)


func set_flag(flag: String) -> void:
	if not flags.has(flag):
		flags[flag] = true
		changed.emit()


## Условия вида "flag", "!flag", "item:id", "quest:id:active|done|none"
func check(conditions: Array) -> bool:
	for raw in conditions:
		var c := str(raw)
		var negate := c.begins_with("!")
		if negate:
			c = c.substr(1)
		var result := false
		var p := c.split(":")
		if p[0] == "item":
			result = inventory.has(p[1])
		elif p[0] == "quest":
			result = Quests.status(p[1]) == p[2]
		elif p[0] == "level":
			result = anomaly_level >= int(p[1])
		else:
			result = flags.has(c)
		if result == negate:
			return false
	return true


func give(item: String) -> void:
	if not inventory.has(item):
		inventory.append(item)
		toast.emit("Получено: " + str(items.get(item, item)))
		Sound.play("pickup")
		changed.emit()


func take(item: String) -> void:
	inventory.erase(item)
	changed.emit()


## Действия из данных диалогов и интерактивных объектов
func run_actions(actions: Array) -> void:
	for raw in actions:
		var p := str(raw).split(":")
		match p[0]:
			"set": set_flag(p[1])
			"give": give(p[1])
			"take": take(p[1])
			"quest":
				if p[1] == "start":
					Quests.start(p[2])
				elif p[1] == "step":
					Quests.set_step(p[2], int(p[3]))
				elif p[1] == "done":
					Quests.complete(p[2])
			"rel": relations[p[1]] = int(relations.get(p[1], 0)) + int(p[2])
			"level": anomaly_level = max(anomaly_level, int(p[1]))
			"choice": choices.append(p[1])
			"event": story_event.emit(":".join(p.slice(1)))
			_: push_warning("Неизвестное действие: " + str(raw))


func serialize() -> Dictionary:
	return {
		"flags": flags, "inventory": inventory, "notes": notes, "choices": choices,
		"seen_anomalies": seen_anomalies, "relations": relations,
		"chapter": chapter, "anomaly_level": anomaly_level,
	}


func deserialize(d: Dictionary) -> void:
	reset()
	flags = d.get("flags", {})
	inventory = d.get("inventory", [])
	notes = d.get("notes", [])
	choices = d.get("choices", [])
	seen_anomalies = d.get("seen_anomalies", [])
	relations = d.get("relations", {})
	chapter = int(d.get("chapter", 1))
	anomaly_level = int(d.get("anomaly_level", 0))
