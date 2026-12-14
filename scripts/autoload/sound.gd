extends Node
## Музыка, окружение и эффекты

var _cache := {}
var _music: AudioStreamPlayer
var _ambient: AudioStreamPlayer
var _pool: Array[AudioStreamPlayer] = []
var music_name := ""
var ambient_name := ""


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_music = _player()
	_ambient = _player()
	for i in 8:
		_pool.append(_player())
	Settings.changed.connect(_apply_volume)
	_apply_volume()


func _player() -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	add_child(p)
	return p


func _apply_volume() -> void:
	_music.volume_db = linear_to_db(maxf(0.0001, Settings.music_volume * 0.6))
	_ambient.volume_db = linear_to_db(maxf(0.0001, Settings.sfx_volume * 0.7))


func stream(name: String, loop := false) -> AudioStream:
	var key := name + ("@loop" if loop else "")
	if not _cache.has(key):
		var s := load("res://assets/audio/%s.wav" % name) as AudioStreamWAV
		if loop:
			s = s.duplicate()
			s.loop_mode = AudioStreamWAV.LOOP_FORWARD
			s.loop_end = int(s.get_length() * s.mix_rate)
		_cache[key] = s
	return _cache[key]


func play(name: String, volume := 1.0, pitch := 1.0) -> void:
	for p in _pool:
		if not p.playing:
			p.stream = stream(name)
			p.volume_db = linear_to_db(maxf(0.0001, volume * Settings.sfx_volume))
			p.pitch_scale = pitch
			p.play()
			return


func music(name: String) -> void:
	if name == music_name:
		return
	music_name = name
	_music.stop()
	if name != "":
		_music.stream = stream(name, true)
		_music.play()


func ambient(name: String) -> void:
	if name == ambient_name:
		return
	ambient_name = name
	_ambient.stop()
	if name != "":
		_ambient.stream = stream(name, true)
		_ambient.play()


## Тишина как приём: всё смолкает на несколько секунд
func hush(seconds: float) -> void:
	_music.stream_paused = true
	_ambient.stream_paused = true
	await get_tree().create_timer(seconds, false).timeout
	_music.stream_paused = false
	_ambient.stream_paused = false
