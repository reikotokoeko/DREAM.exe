extends Node
## Аномалии: данные в data/anomalies/anomalies.json, эффекты выполняет тот, кто слушает fired.
## Поля: id, level (мин. уровень), trigger ("random" или имя события), if, chance, once, effect, args

signal fired(def: Dictionary)

var defs: Array = []
var enabled := false
var _timer := 30.0
var _cooldown := {}


func _ready() -> void:
	defs = Game.load_json("res://data/anomalies/anomalies.json")
	Game.story_event.connect(trigger)


func _process(delta: float) -> void:
	for id in _cooldown.keys():
		_cooldown[id] -= delta
		if _cooldown[id] <= 0:
			_cooldown.erase(id)
	if not enabled or Game.busy:
		return
	_timer -= delta
	if _timer <= 0:
		_timer = randf_range(12.0, 24.0) - Game.anomaly_level * 3.0
		var pool := defs.filter(func(d): return d["trigger"] == "random" and _allowed(d))
		if not pool.is_empty():
			_fire(pool.pick_random())


func _allowed(d: Dictionary) -> bool:
	if _cooldown.has(d["id"]) or Game.anomaly_level < int(d.get("level", 0)):
		return false
	if d.get("once", false) and Game.seen_anomalies.has(d["id"]):
		return false
	return Game.check(d.get("if", []))


func trigger(event: String) -> void:
	if not enabled:
		return
	for d in defs:
		if d["trigger"] == event and _allowed(d) and randf() <= float(d.get("chance", 1.0)):
			_fire(d)


func _fire(d: Dictionary) -> void:
	if not Game.seen_anomalies.has(d["id"]):
		Game.seen_anomalies.append(d["id"])
	_cooldown[d["id"]] = float(d.get("cooldown", 60.0))
	fired.emit(d)
