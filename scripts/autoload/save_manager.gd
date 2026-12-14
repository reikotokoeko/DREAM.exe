extends Node
## Версионируемые сохранения. При смене формата добавляйте шаг в _migrate().

const VERSION := 1
const PATH := "user://save.json"

## Поставляется миром: {"x","y","z","yaw"}
var player_provider := Callable()


func exists() -> bool:
	return not read().is_empty()


func save() -> bool:
	var data := {"version": VERSION, "game": Game.serialize(), "quests": Quests.state}
	if player_provider.is_valid():
		data["player"] = player_provider.call()
	var tmp := PATH + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		return false
	f.store_string(JSON.stringify(data))
	f.close()
	return DirAccess.rename_absolute(tmp, PATH) == OK


func read() -> Dictionary:
	if not FileAccess.file_exists(PATH):
		return {}
	var data = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	if not data is Dictionary or not data.has("version") or int(data["version"]) > VERSION:
		return {}
	return _migrate(data)


func _migrate(data: Dictionary) -> Dictionary:
	# match int(data["version"]): 1 -> преобразовать в 2 ...
	return data


## Применяет сохранение к состоянию; возвращает позицию игрока (или пусто)
func apply() -> Dictionary:
	var data := read()
	if data.is_empty():
		return {}
	Game.deserialize(data.get("game", {}))
	Quests.state = data.get("quests", {})
	return data.get("player", {})


func erase() -> void:
	if FileAccess.file_exists(PATH):
		DirAccess.remove_absolute(PATH)
