extends Node
## Настройки игрока (user://settings.cfg)

signal changed
const PATH := "user://settings.cfg"

var sensitivity := 1.0
var quality := 1  # 0 низкое, 1 среднее, 2 высокое
var music_volume := 0.8
var sfx_volume := 1.0
var show_fps := false


func _ready() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) == OK:
		for key in ["sensitivity", "quality", "music_volume", "sfx_volume", "show_fps"]:
			set(key, cfg.get_value("main", key, get(key)))


func put(key: String, value: Variant) -> void:
	set(key, value)
	var cfg := ConfigFile.new()
	for k in ["sensitivity", "quality", "music_volume", "sfx_volume", "show_fps"]:
		cfg.set_value("main", k, get(k))
	cfg.save(PATH)
	changed.emit()
