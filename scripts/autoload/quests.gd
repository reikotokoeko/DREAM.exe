extends Node
## Журнал заданий. Тексты лежат в data/quests/quests.json

var defs := {}
var state := {}  # id -> {"step": int, "done": bool, "order": int}


func _ready() -> void:
	defs = Game.load_json("res://data/quests/quests.json")


func reset() -> void:
	state = {}


func status(id: String) -> String:
	if not state.has(id):
		return "none"
	return "done" if state[id]["done"] else "active"


func start(id: String) -> void:
	if state.has(id) or not defs.has(id):
		return
	state[id] = {"step": 0, "done": false, "order": state.size()}
	Game.toast.emit("Новое задание: " + str(defs[id]["title"]))
	Sound.play("quest")
	Game.changed.emit()


func set_step(id: String, step: int) -> void:
	if status(id) == "active" and int(state[id]["step"]) < step:
		state[id]["step"] = step
		Game.toast.emit("Задание обновлено")
		Game.changed.emit()


func complete(id: String) -> void:
	if status(id) == "active":
		state[id]["done"] = true
		Game.toast.emit("Выполнено: " + str(defs[id]["title"]))
		Sound.play("quest")
		Game.changed.emit()


func step_text(id: String) -> String:
	var steps: Array = defs[id]["steps"]
	var text := str(steps[clampi(int(state[id]["step"]), 0, steps.size() - 1)])
	var n := 0
	for c in defs[id].get("count", []):
		if Game.check([c]):
			n += 1
	return text.replace("{n}", str(n))


func ids_sorted(done: bool) -> Array:
	var out := state.keys().filter(func(i): return state[i]["done"] == done)
	out.sort_custom(func(a, b): return state[a]["order"] < state[b]["order"])
	return out


## Текущая цель: последнее начатое основное задание
func current_objective() -> String:
	var active := ids_sorted(false)
	active.reverse()
	for id in active:
		if not defs[id].get("optional", false):
			return step_text(id)
	return step_text(active[0]) if active.size() > 0 else ""
