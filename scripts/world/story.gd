class_name Story
extends Node
## Режиссёр: три дня, мини-игры, преследователь, концовки.
## sync() восстанавливает мир по флагам, поэтому загрузка всегда согласована.

signal ending(id: String)
signal new_day(day: int)

var circus: Circus
var player: Player
var hud: HUD
var dialogue: DialogueBox
var main: Node
var watcher: Character

var _autosave := 0.0
var _dirty := false
var _linger := 0.0
var _order: Array = []
# представление
var show_active := false
var show_listening := false
var sequence: Array = []
var _step := 0
var _round := 0
var _rounds: Array = []
var _on_pad := -1


func setup() -> void:
	circus.used.connect(_on_used)
	Game.story_event.connect(_on_event)
	Game.changed.connect(_on_changed)
	Anomalies.fired.connect(_on_anomaly)
	dialogue.finished.connect(_on_dialogue_end)
	if not Game.has("begun"):
		Game.set_flag("begun")
		Quests.start("meet")
	watcher = Character.create(circus, "face", Vector3(0, 0, -68))
	watcher.set_mood(2)
	watcher.visible = false
	sync(true)


func day() -> int:
	return Game.chapter


func _on_changed() -> void:
	_dirty = true
	_check_progress()
	sync()


func _show_thing(id: String, shown: bool) -> void:
	circus.things[id].visible = shown


func sync(instant := false) -> void:
	for i in 3:
		var id := "star%d" % i
		_show_thing(id, Quests.status("kroll") == "active" and not Game.inventory.has(id))
	for i in 2:
		var id := "antenna%d" % i
		_show_thing(id, Quests.status("visor") == "active" and not Game.inventory.has(id))
	_show_thing("mirror", Quests.status("fleur") == "active" and not Game.inventory.has("mirror"))
	_show_thing("record1", day() >= 2)
	_show_thing("record2", day() >= 3)
	_show_thing("record3", day() >= 3)
	for i in 3:
		if Game.has("node%d" % i):
			circus.set_node_dead(i)
	circus.set_door("corridor", Game.has("show2_done") or day() >= 3, instant)
	circus.set_door("hall", day() >= 3, instant)
	circus.apply_phase(day() - 1, instant)
	for id in circus.actors:
		var c: Character = circus.actors[id]
		var mood := day() - 1
		if Game.has("saved_" + id):
			mood = 0
		if c.mood != mood:
			c.set_mood(mood)
	Sound.music(["music_day", "music_wrong", "drone"][day() - 1])
	Sound.ambient("ambient_day" if day() < 3 else "ambient_wind")
	hud.set_logo("DREAM.exe" if day() < 3 else "DRE4M.ex_")
	hud.refresh()


func _process(delta: float) -> void:
	if show_listening and not Game.busy:
		var on := -1
		if player.is_on_floor():
			for i in 4:
				if Vector2(player.position.x - Circus.PADS[i].x, player.position.z - Circus.PADS[i].z).length() < 1.0:
					on = i
		if on != _on_pad:
			_on_pad = on
			if on >= 0:
				pad_step(on)
	if show_active and player.position.distance_to(Vector3(13.3, 0, -12)) > 9.0:
		_stop_show()
		hud.toast("Представление прервано")
	_update_watcher(delta)
	_update_linger(delta)
	_autosave += delta
	if not Game.busy and not show_active and (_dirty and _autosave > 2.0 or _autosave > 45.0):
		_autosave = 0.0
		_dirty = false
		SaveManager.save()


func _update_linger(delta: float) -> void:
	var near: Character = null
	for c in circus.actors.values():
		if c.position.distance_to(player.position) < 2.4:
			near = c
	_linger = _linger + delta if near and not Game.busy else 0.0
	if _linger > 7.0:
		_linger = -20.0
		set_meta("near", near)
		Anomalies.trigger("linger")


## Искажённый Фэйс в зале: движется, только пока на него не смотрят
func _update_watcher(delta: float) -> void:
	var on := day() >= 3 and Game.has("truth") and player.position.z < -45.0 and not Game.check(["node0", "node1", "node2"]) and not Game.has("finished")
	if on != watcher.visible:
		watcher.visible = on
		watcher.position = Vector3(0, 0, -68)
		if on:
			Sound.play("glitch", 0.6)
	if not on or Game.busy:
		return
	var to := player.position - watcher.position
	to.y = 0
	var cam := player.camera
	var seen := not cam.is_position_behind(watcher.position + Vector3(0, 1.5, 0)) \
		and cam.get_viewport().get_visible_rect().has_point(cam.unproject_position(watcher.position + Vector3(0, 1.5, 0)))
	watcher.frozen = 1.0 if seen else 0.0
	if not seen:
		watcher.position += to.normalized() * 1.9 * delta
		watcher.rotation.y = atan2(to.x, to.z)
	if to.length() < 1.2:
		caught()


func caught() -> void:
	Sound.play("glitch")
	Sound.play("heartbeat")
	hud.system_message("Он улыбался слишком близко")
	player.position = Vector3(0, 0.05, -46)
	player.velocity = Vector3.ZERO
	watcher.position = Vector3(0, 0, -68)


# ---------- взаимодействие ----------

func _on_used(id: String) -> void:
	if id.begins_with("npc:"):
		var npc_id := id.substr(4)
		var c: Character = circus.actors[npc_id]
		main.dialogue_view(c)
		dialogue.open(npc_id, c)
	elif id.begins_with("star") or id.begins_with("antenna") or id == "mirror":
		Game.give(id)
		sync()
	elif id.begins_with("record"):
		_read_record(id)
	elif id.begins_with("node"):
		_kill_node(int(id.substr(4)))
	elif id.begins_with("btn_"):
		_press(id.substr(4))
	elif id.begins_with("door_"):
		if id == "door_corridor" and circus.things.size() > 0 and not (Game.has("show2_done") or day() >= 3):
			hud.toast("Заперто. Замочной скважины нет.")
		elif id == "door_hall" and day() < 3:
			hud.toast("За дверью кто-то дышит. Заперто.")
	elif id == "show":
		_start_show()
	elif id == "bed":
		_sleep()
	elif id == "core":
		main.dialogue_view(null)
		dialogue.open("core")
	elif id == "painting_mother":
		Game.set_flag("saw_mother")
		main.show_note("Картина", "Больничная палата. Капельница, окно, женщина под белым одеялом.\n\nЭто мама. Вы никому не показывали эту палату. Вы почти забыли, зачем вы здесь.\n\nОперация. Деньги за участие." if day() >= 2 else "Белая комната.")
	elif id == "painting_friends":
		main.show_note("Картина", "Пять фигурок держатся вместе. Над ними кто-то огромный нарисовал глаз — и потом старательно стёр.")


func _on_dialogue_end() -> void:
	main.player_view()
	_dirty = true
	sync()


func _on_event(event: String) -> void:
	if event.begins_with("ending:"):
		ending.emit(event.substr(7))


## Переходы между этапами: всё, что зависит от нескольких флагов сразу
func _check_progress() -> void:
	if Game.check(["met_face", "met_visor", "met_fleur", "met_kroll", "met_trigon"]) and Quests.status("meet") == "active":
		Quests.complete("meet")
		Quests.start("tasks")
	if Game.check(["visor_done", "fleur_done", "kroll_done", "trigon_done"]) and Quests.status("tasks") == "active":
		Game.set_flag("tasks_done")
		Quests.complete("tasks")
		Quests.start("show1")
	if Game.check(["saved_face", "saved_visor", "saved_fleur", "saved_kroll", "saved_trigon"]):
		Quests.complete("remember")


func _press(color: String) -> void:
	if Quests.status("trigon") != "active" or Game.has("puzzle_done"):
		Sound.play("pad0", 0.5)
		return
	var want := ["red", "yellow", "blue"]
	Sound.play("pad%d" % want.find(color))
	_order.append(color)
	if _order != want.slice(0, _order.size()):
		_order = []
		Sound.play("fail")
		hud.toast("Кнопки погасли. Сначала.")
	elif _order.size() == 3:
		_order = []
		Game.set_flag("puzzle_done")
		Sound.play("quest")
		hud.toast("Получилось! Вернитесь к Тригону")


# ---------- представление (повтори последовательность) ----------

func _start_show() -> void:
	var needed := (day() == 1 and Quests.status("show1") == "active") or (day() == 2 and Quests.status("show2") == "active")
	if show_active:
		return
	if not needed:
		hud.toast("Сцена пока пустует")
		return
	show_active = true
	_rounds = [3, 4, 5] if day() == 1 else [3, 4]
	_round = 0
	hud.hint("Смотрите на круги, потом наступайте в том же порядке")
	_play_round()


func _play_round() -> void:
	show_listening = false
	sequence = []
	var last := -1
	for i in _rounds[_round]:
		var n := randi() % 4
		while n == last:
			n = randi() % 4
		sequence.append(n)
		last = n
	await _replay()


func _replay() -> void:
	show_listening = false
	await get_tree().create_timer(1.0, false).timeout
	for n in sequence:
		if not show_active:
			return
		await _flash(n)
		await get_tree().create_timer(0.15, false).timeout
	if show_active:
		_step = 0
		_on_pad = -1
		show_listening = true
		hud.toast("Ваш черёд! Раунд %d из %d" % [_round + 1, _rounds.size()])


func _flash(n: int) -> void:
	circus.light_pad(n, true)
	Sound.play("pad%d" % n)
	await get_tree().create_timer(0.45, false).timeout
	circus.light_pad(n, false)


func pad_step(n: int) -> void:
	if not show_listening:
		return
	_flash(n)
	if n != sequence[_step]:
		Sound.play("fail")
		hud.toast("Не тот круг. Смотрите ещё раз")
		_replay()
		return
	_step += 1
	if _step < sequence.size():
		return
	show_listening = false
	_round += 1
	if _round < _rounds.size():
		_play_round()
	else:
		_finish_show()


func _stop_show() -> void:
	show_active = false
	show_listening = false
	hud.hint("")


func _finish_show() -> void:
	_stop_show()
	Sound.play("quest")
	if day() == 1:
		Game.set_flag("show1_done")
		Quests.complete("show1")
		Quests.start("sleep1")
		hud.toast("Браво!")
		return
	# день второй: круги продолжают играть сами
	for k in 10:
		_flash(0)
		Sound.play("glitch", 0.5)
		await get_tree().create_timer(0.2, false).timeout
	circus.glitch_floor(2.0)
	Game.set_flag("show2_done")
	Quests.complete("show2")
	Quests.start("corridor")
	Game.story_event.emit("door_opened")


func _sleep() -> void:
	if day() == 1 and Game.has("show1_done"):
		_next_day(2)
	elif day() == 2 and Game.has("told_visor"):
		_next_day(3)
	else:
		hud.toast("Спать пока не хочется")


func _next_day(n: int) -> void:
	Game.busy = true
	Game.chapter = n
	Game.anomaly_level = n - 1
	Game.set_flag("day%d" % n)
	if n == 2:
		Quests.complete("sleep1")
		Quests.start("wake2")
	else:
		Quests.complete("sleep2")
		Quests.start("records")
		Quests.start("remember")
	player.position = Vector3(-12, 0.05, 15)
	player.yaw = -PI * 0.5
	sync(true)
	SaveManager.save()
	new_day.emit(n)


func _read_record(id: String) -> void:
	var note: Dictionary = main.notes_data[id]
	if not Game.notes.has(id):
		Game.notes.append(id)
	Sound.play("pickup")
	Game.set_flag("rec_" + id)
	if id == "record1" and day() == 2 and Quests.status("corridor") == "active":
		Quests.complete("corridor")
		Quests.start("tell")
	sync()
	main.show_note(note["title"], note["text"], _after_record)


func _after_record() -> void:
	if day() >= 3 and Game.check(["rec_record1", "rec_record2", "rec_record3"]) and not Game.has("truth"):
		Game.set_flag("truth")
		Quests.complete("records")
		Quests.start("nodes")
		Quests.start("core")
		hud.system_message("Участников: 1")


func _kill_node(i: int) -> void:
	if not Game.has("truth"):
		hud.toast("Сначала разберитесь, что здесь произошло")
		return
	if Game.has("node%d" % i):
		return
	Sound.play("glitch")
	Sound.play("boing")
	Game.set_flag("node%d" % i)
	circus.glitch_floor(1.0)
	if Game.check(["node0", "node1", "node2"]):
		Quests.complete("nodes")
		hud.system_message("Права администратора переданы участнику")


func _on_anomaly(d: Dictionary) -> void:
	var args: Dictionary = d.get("args", {})
	var friends: Array = circus.actors.values()
	match d["effect"]:
		"sound_repeat":
			Sound.play(args["sound"])
			await get_tree().create_timer(1.1, false).timeout
			Sound.play(args["sound"])
		"npc_freeze":
			friends.pick_random().frozen = float(args["seconds"])
		"move_stack":
			if player.position.distance_to(Vector3(-4, 0, 8)) > 2.0 and player.position.distance_to(Vector3(3.2, 0, 7)) > 2.0:
				circus.shift_stack()
		"floor_glitch":
			Sound.play("glitch", 0.35)
			circus.glitch_floor()
		"bubble":
			var c: Character = get_meta("near", friends.pick_random())
			hud.bubble(c.display_name, args["texts"].pick_random())
		"hush":
			Sound.hush(float(args["seconds"]))
		"system_message":
			hud.system_message(args["text"])
