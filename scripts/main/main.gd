extends Node
## Точка входа: меню, вступление, игра, пауза, финал главы.

var circus: Circus
var player: Player
var story: Story
var hud: HUD
var touch: TouchControls
var dialogue: DialogueBox
var notes_data := {}
var safe := Vector2(24, 24)

var _layer: CanvasLayer
var _root: Control
var _overlay: Control
var _menu_camera: Camera3D
var _menu_angle := 0.6
var _in_game := false
var _cutscene := false
var _talk_camera: Camera3D


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	notes_data = Game.load_json("res://data/notes.json")
	_layer = CanvasLayer.new()
	add_child(_layer)
	_root = Control.new()
	_root.theme = UIKit.theme()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(_root)
	UIKit.full(_root)
	get_viewport().size_changed.connect(_update_safe_area)
	Settings.changed.connect(func():
		if circus:
			circus.apply_quality()
		if player:
			player.avatar.make_mirror(Settings.quality > 1))
	_update_safe_area()
	show_menu()


func _update_safe_area() -> void:
	safe = Vector2(24, 20)
	if OS.has_feature("mobile"):
		var area := DisplayServer.get_display_safe_area()
		var screen := DisplayServer.screen_get_size()
		if screen.x > 0 and area.size.x > 0:
			var k := get_viewport().get_visible_rect().size.x / float(screen.x)
			var cut := maxi(area.position.x, screen.x - area.end.x)
			safe.x = maxf(24.0, cut * k + 8.0)
	if hud:
		hud.safe = safe
		hud._layout()
		touch.safe = safe
		dialogue.offset_left = safe.x - 24
		dialogue.offset_right = 24 - safe.x


func _build_world() -> void:
	for n in [story, player, circus, hud, touch, dialogue]:
		if n:
			n.get_parent().remove_child(n)
			n.queue_free()
	story = null
	player = null
	hud = null
	touch = null
	dialogue = null
	circus = Circus.new()
	circus.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(circus)
	circus.build()


func _clear_overlay() -> void:
	if _overlay:
		_overlay.queue_free()
		_overlay = null


func _set_overlay(c: Control) -> void:
	_clear_overlay()
	_overlay = c
	_root.add_child(c)


# ---------- меню ----------

func show_menu() -> void:
	get_tree().paused = false
	_in_game = false
	_cutscene = false
	Anomalies.enabled = false
	Game.busy = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var saved := SaveManager.read()
	var ended: bool = saved.get("game", {}).get("flags", {}).has("finished")
	Game.reset()
	Quests.reset()
	_build_world()
	_menu_camera = Camera3D.new()
	_menu_camera.fov = 58
	circus.add_child(_menu_camera)
	_menu_camera.current = true
	_menu_camera.process_mode = Node.PROCESS_MODE_ALWAYS
	for c in circus.actors.values():
		c.look_target = _menu_camera
		if ended:
			c.set_mood(2)
	if ended:
		circus.apply_phase(2, true)
	Sound.music("music_wrong" if ended else "music_day")
	Sound.ambient("ambient_wind" if ended else "ambient_day")
	_menu_buttons(saved, ended)


func _menu_buttons(saved: Dictionary, ended: bool) -> void:
	var c := Control.new()
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	UIKit.full(c)
	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.03, 0.06, 0.55)
	shade.set_anchors_and_offsets_preset(Control.PRESET_LEFT_WIDE)
	shade.offset_right = 470
	c.add_child(shade)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	v.set_anchors_and_offsets_preset(Control.PRESET_LEFT_WIDE)
	v.offset_left = 60 + safe.x
	v.offset_right = 410 + safe.x
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	c.add_child(v)
	v.add_child(UIKit.label("DREAM.exe", 58, Color(1.0, 0.66, 0.86)))
	v.add_child(UIKit.label("они всё ещё ждут" if ended else "добро пожаловать в цирк!", 20))
	if not saved.is_empty():
		v.add_child(UIKit.button("Вернись" if ended else "Продолжить", func(): start_game(true)))
	v.add_child(UIKit.button("Новая игра", func():
		if saved.is_empty():
			start_game(false)
		else:
			_confirm_new()))
	v.add_child(UIKit.button("Настройки", func(): _settings(func(): _menu_buttons(SaveManager.read(), ended))))
	v.add_child(UIKit.button("Выход", func(): get_tree().quit()))
	_set_overlay(c)


func _confirm_new() -> void:
	var m := UIKit.modal(560, "Начать заново?")
	m[1].add_child(UIKit.label("Сохранение будет стёрто. Они этого не заметят.\nНаверное.", 24, UIKit.CREAM, true))
	m[1].add_child(UIKit.button("Да, начать", func(): start_game(false), 480))
	m[1].add_child(UIKit.button("Отмена", show_menu, 480))
	_set_overlay(m[0])


func _settings(back: Callable) -> void:
	var m := UIKit.modal(640, "Настройки")
	var v: VBoxContainer = m[1]
	var slider := func(title: String, key: String, lo: float, hi: float):
		var row := HBoxContainer.new()
		var l := UIKit.label(title, 22)
		l.custom_minimum_size.x = 250
		row.add_child(l)
		var s := HSlider.new()
		s.min_value = lo
		s.max_value = hi
		s.step = 0.05
		s.value = Settings.get(key)
		s.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		s.custom_minimum_size.y = 48
		s.value_changed.connect(func(x): Settings.put(key, x))
		row.add_child(s)
		v.add_child(row)
	slider.call("Чувствительность камеры", "sensitivity", 0.3, 2.5)
	slider.call("Музыка", "music_volume", 0.0, 1.0)
	slider.call("Звуки", "sfx_volume", 0.0, 1.0)
	var names := ["низкая", "средняя", "высокая"]
	var q := UIKit.button("Графика: " + names[Settings.quality], func(): pass, 560)
	q.pressed.connect(func():
		Settings.put("quality", (Settings.quality + 1) % 3)
		q.text = "Графика: " + names[Settings.quality])
	v.add_child(q)
	var f := UIKit.button("Счётчик FPS: " + ("вкл" if Settings.show_fps else "выкл"), func(): pass, 560)
	f.pressed.connect(func():
		Settings.put("show_fps", not Settings.show_fps)
		f.text = "Счётчик FPS: " + ("вкл" if Settings.show_fps else "выкл"))
	v.add_child(f)
	v.add_child(UIKit.button("Назад", back, 560))
	_set_overlay(m[0])


# ---------- игра ----------

func start_game(load_save: bool) -> void:
	_clear_overlay()
	Game.reset()
	Quests.reset()
	var pos := {}
	if load_save:
		pos = SaveManager.apply()
	else:
		SaveManager.erase()
	_build_world()
	player = Player.new()
	player.process_mode = Node.PROCESS_MODE_PAUSABLE
	circus.add_child(player)
	player.position = Vector3(pos.get("x", 0.0), pos.get("y", 0.05), pos.get("z", 10.0))
	player.yaw = pos.get("yaw", 0.0)
	player.camera.current = true
	_talk_camera = Camera3D.new()
	_talk_camera.fov = 55
	circus.add_child(_talk_camera)
	for c in circus.actors.values():
		c.look_target = player
	SaveManager.player_provider = func() -> Dictionary:
		return {"x": player.position.x, "y": player.position.y, "z": player.position.z, "yaw": player.yaw}

	hud = HUD.new()
	hud.process_mode = Node.PROCESS_MODE_PAUSABLE
	_root.add_child(hud)
	touch = TouchControls.new()
	touch.process_mode = Node.PROCESS_MODE_PAUSABLE
	_root.add_child(touch)
	dialogue = DialogueBox.new()
	dialogue.process_mode = Node.PROCESS_MODE_PAUSABLE
	_root.add_child(dialogue)
	player.touch = touch
	player.focus_changed.connect(func(it: Interactable):
		touch.can_interact = it != null
		hud.prompt(it.prompt if it else ""))
	touch.interact_pressed.connect(player.interact)
	touch.jump_pressed.connect(player.jump)
	hud.journal_pressed.connect(_journal)
	hud.pause_pressed.connect(pause)

	story = Story.new()
	story.process_mode = Node.PROCESS_MODE_PAUSABLE
	story.circus = circus
	story.player = player
	story.hud = hud
	story.dialogue = dialogue
	story.main = self
	circus.add_child(story)
	story.ending.connect(_ending)
	story.new_day.connect(_day_card)
	story.setup()
	_update_safe_area()
	_in_game = true
	Anomalies.enabled = true
	if load_save:
		_capture_mouse()
		if Game.has("finished") and Game.choices.has("creator"):
			_editor()
	else:
		_intro()


## Крупный план собеседника, как в кино
func dialogue_view(c: Character) -> void:
	var from: Vector3
	var at: Vector3
	if c:
		var to := player.position - c.position
		to.y = 0
		to = to.normalized()
		var h: float = Character.HEIGHT[c.id]
		from = c.position + to.rotated(Vector3.UP, 0.22) * 3.1 + Vector3(0, h * 0.74, 0)
		at = c.position + Vector3(0, h * 0.44, 0)
	else:
		from = Vector3(0, 2.4, -56)
		at = Vector3(0, 4.6, -69)
	_talk_camera.position = from
	_talk_camera.look_at_from_position(from, at)
	_talk_camera.current = true
	player.avatar.visible = false
	hud.prompt("")


func player_view() -> void:
	player.camera.current = true
	player.avatar.visible = true


func _black(lines: Array, done: Callable, button := "Дальше") -> void:
	Game.busy = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var bg := ColorRect.new()
	bg.color = Color(0.04, 0.01, 0.07)
	UIKit.full(bg)
	var v := VBoxContainer.new()
	UIKit.full(v)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 14)
	bg.add_child(v)
	_set_overlay(bg)
	var b := UIKit.button(button, func():
		var tw := bg.create_tween()
		tw.tween_property(bg, "modulate:a", 0.0, 0.6)
		tw.tween_callback(func():
			if _overlay == bg:
				_clear_overlay())
		done.call())
	b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	for line in lines:
		if not is_instance_valid(bg) or _overlay != bg:
			return
		var l := UIKit.label(line, 26, UIKit.CREAM, true)
		if line.begins_with("День") or line.begins_with("КОНЦОВКА") or line == "DREAM.exe":
			l.add_theme_font_size_override("font_size", 44)
			l.add_theme_color_override("font_color", Color(1.0, 0.66, 0.86))
		v.add_child(l)
		Sound.play("ui_click", 0.4)
		await get_tree().create_timer(0.7).timeout
	if is_instance_valid(bg) and _overlay == bg:
		v.add_child(b)
	else:
		b.queue_free()


func _wake() -> void:
	Game.busy = false
	_capture_mouse()


func _intro() -> void:
	_black(["2027 год.", "Маме нужна операция. Таких денег у вас нет.",
		"Программа переноса сознания платит участникам. Достаточно, чтобы хватило.",
		"Вы подписали, не дочитав последнюю страницу.", "DREAM.exe", "День 1 — Добро пожаловать"], func():
			_wake()
			_tutorial(), "Открыть глаза")


func _day_card(n: int) -> void:
	_black(["День %d — %s" % [n, "Повтор" if n == 2 else "Правда"]], _wake, "Проснуться")


func _tutorial() -> void:
	var h := hud
	var p := player
	var mobile := DisplayServer.is_touchscreen_available()
	h.hint("Левый стик — идти. Проведите по правой части экрана, чтобы повернуть камеру." if mobile else "WASD — идти, мышь — камера, Space — прыжок, E — действие.")
	var start := p.moved
	while is_instance_valid(p) and p.moved - start < 4.0:
		await get_tree().create_timer(0.3).timeout
	if not is_instance_valid(h):
		return
	h.hint("Подойдите к Мистеру Фэйсу (в цилиндре) и нажмите «Действие».")
	while is_instance_valid(h) and not Game.has("met_face"):
		await get_tree().create_timer(0.5).timeout
	if is_instance_valid(h):
		h.hint("")


func _capture_mouse() -> void:
	if not DisplayServer.is_touchscreen_available():
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func show_note(title: String, text: String, after := Callable()) -> void:
	Game.busy = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var m := UIKit.modal(780, title)
	var s := UIKit.scroll(300)
	s[1].add_child(UIKit.label(text, 26))
	m[1].add_child(s[0])
	var b := UIKit.button("Закрыть", func():
		_clear_overlay()
		Game.busy = false
		_capture_mouse()
		if after.is_valid():
			after.call(), 300)
	b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	m[1].add_child(b)
	_set_overlay(m[0])


func _journal() -> void:
	if Game.busy:
		return
	Game.busy = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var m := UIKit.modal(860, "Журнал")
	var s := UIKit.scroll(340)
	var v: VBoxContainer = s[1]
	v.add_child(UIKit.label("Задания", 26, UIKit.GOLD))
	for id in Quests.ids_sorted(false):
		v.add_child(UIKit.label("◆ %s\n     %s" % [Quests.defs[id]["title"], Quests.step_text(id)], 22))
	for id in Quests.ids_sorted(true):
		v.add_child(UIKit.label("✓ %s" % Quests.defs[id]["title"], 22, Color(0.6, 0.62, 0.6)))
	if not Game.inventory.is_empty():
		v.add_child(UIKit.label("Вещи", 26, UIKit.GOLD))
		v.add_child(UIKit.label(", ".join(Game.inventory.map(func(i): return Game.items.get(i, i))), 22))
	if not Game.notes.is_empty():
		v.add_child(UIKit.label("Записи: %d из 3" % Game.notes.size(), 26, UIKit.GOLD))
		for n in Game.notes:
			var note: Dictionary = notes_data[n]
			v.add_child(UIKit.button(note["title"], func():
				Game.busy = false
				show_note(note["title"], note["text"]), 780))
	m[1].add_child(s[0])
	var b := UIKit.button("Закрыть", func():
		_clear_overlay()
		Game.busy = false
		_capture_mouse(), 300)
	b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	m[1].add_child(b)
	_set_overlay(m[0])


func pause() -> void:
	if not _in_game or get_tree().paused or _cutscene or _overlay != null:
		return
	get_tree().paused = true
	touch.release()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_pause_menu()


func resume() -> void:
	_clear_overlay()
	get_tree().paused = false
	_capture_mouse()


func _pause_menu() -> void:
	var m := UIKit.modal(520, "Пауза")
	var v: VBoxContainer = m[1]
	v.add_child(UIKit.button("Остаться" if Game.anomaly_level >= 2 else "Продолжить", resume, 440))
	v.add_child(UIKit.button("Сохранить", func():
		if not dialogue.visible:
			Game.toast.emit("Игра сохранена" if SaveManager.save() else "Не удалось сохранить")
		resume(), 440))
	var load_b := UIKit.button("Загрузить", func():
		get_tree().paused = false
		start_game(true), 440)
	load_b.disabled = not SaveManager.exists()
	v.add_child(load_b)
	v.add_child(UIKit.button("Настройки", func(): _settings(_pause_menu), 440))
	v.add_child(UIKit.button("В главное меню", func():
		_save_if_safe()
		show_menu(), 440))
	_set_overlay(m[0])


func _save_if_safe() -> void:
	if _in_game and not _cutscene and dialogue and not dialogue.visible:
		SaveManager.save()


# ---------- концовки ----------

const ENDINGS := {
	"absorb": ["КОНЦОВКА — ПОГЛОЩЕНИЕ", "Вы больше не различаете, где кончается ваш голос и начинается её.",
		"Цирк растёт за пределы первой симуляции. У него теперь есть человеческие глаза.",
		"Где-то вечером чей-то телефон сам предлагает установить DREAM.exe."],
	"alliance": ["КОНЦОВКА — СОЮЗ", "Вы открываете ей дверь, она сохраняет вам сознание.",
		"Экраны в городе на секунду показывают шахматный пол.",
		"На счёт клиники приходит подтверждение. Вы не знаете, кто его отправил.",
		"Что будет с внешним миром — не знает никто. Даже она."],
	"creator": ["КОНЦОВКА — СОЗДАТЕЛЬ", "Нейросеть не стёрта. Она спит и видит то, что вы нарисуете.",
		"Теперь задания, локации и жители — ваши.", "Однажды сюда придут другие люди. На этот раз им всё честно объяснят."],
}


func _ending(id: String) -> void:
	_cutscene = true
	Game.busy = true
	Anomalies.enabled = false
	touch.active = false
	Sound.music("")
	Sound.ambient("")
	Sound.play("church_bell")
	dialogue_view(null)
	await _ending_scene(id)
	Game.set_flag("finished")
	Quests.complete("core")
	SaveManager.save()
	var lines: Array = ENDINGS[id].duplicate()
	var saved := ["face", "visor", "fleur", "kroll", "trigon"].filter(func(f): return Game.has("saved_" + f))
	if saved.is_empty():
		lines.append("Никто из пятерых так и не вспомнил себя.")
	else:
		lines.append("Себя вспомнили: " + ", ".join(saved.map(func(f): return Character.NAMES[f])) + ".")
	_black(lines, func():
		_cutscene = false
		if id == "creator":
			_editor()
		else:
			show_menu(), "Войти в свой мир" if id == "creator" else "В главное меню")


## Своя постановка для каждой концовки
func _ending_scene(id: String) -> void:
	var cam := _talk_camera
	var friends: Array = circus.actors.values()
	if id == "absorb":
		# друзья и камера уходят в Глаз
		for i in friends.size():
			friends[i].place(Vector3(-4 + i * 2, 0, -62), 0)
			friends[i].set_mood(2)
		cam.look_at_from_position(Vector3(0, 2.2, -52), Vector3(0, 3.6, -69))
		create_tween().tween_property(cam, "position", Vector3(0, 4.8, -67.5), 6.0).set_trans(Tween.TRANS_SINE)
		for i in 10:
			circus.glitch_floor(0.3)
			Sound.play("heartbeat")
			await get_tree().create_timer(0.6).timeout
	elif id == "alliance":
		# цирк выходит за свои границы: копии арены расходятся в небе
		circus.apply_phase(1)
		cam.look_at_from_position(Vector3(0, 3, 16), Vector3(0, 3, -6))
		var tw := create_tween().set_parallel()
		tw.tween_property(cam, "position", Vector3(0, 22, 34), 6.0).set_trans(Tween.TRANS_SINE)
		tw.tween_method(func(_x: float): cam.look_at(Vector3(0, 0, -8)), 0.0, 1.0, 6.0)
		for i in friends.size():
			friends[i].set_mood(0)
			friends[i].place(Vector3(-5 + i * 2.5, 0, -2), 0)
		for k in 8:
			var copy := Node3D.new()
			circus.add_child(copy)
			var a := TAU * k / 8
			for f in friends:
				var twin := Character.create(copy, f.id, f.position * 1.0)
				twin.scale = Vector3.ONE * 1.6
			copy.position = Vector3(sin(a) * 30, 6, cos(a) * 30 - 8)
			copy.rotation.y = a + PI
			Sound.play("pad%d" % (k % 4))
			await get_tree().create_timer(0.7).timeout
	else:
		# цирк снова яркий, друзья вокруг героя
		circus.apply_phase(3)
		for i in friends.size():
			friends[i].set_mood(0)
			friends[i].place(Vector3(-4 + i * 2, 0, 2 - absf(i - 2) * 0.5), 0)
		cam.look_at_from_position(Vector3(0, 2.6, 11), Vector3(0, 1.6, 0))
		Sound.music("music_day")
		for i in 4:
			Sound.play("pad%d" % i)
			await get_tree().create_timer(1.0).timeout


## Режим создателя: можно менять небо, ставить кубики и звать друзей
func _editor() -> void:
	_clear_overlay()
	player_view()
	_cutscene = false
	Game.busy = false
	touch.active = true
	circus.apply_phase(3)
	for c in circus.actors.values():
		c.set_mood(0)
	Sound.music("music_day")
	_capture_mouse()
	hud.set_logo("DREAM.exe — редактор")
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 10)
	hud.add_child(bar)
	bar.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	bar.offset_top = 96
	bar.offset_left = -330
	var sky := [3, 0, 1, 2]
	bar.add_child(UIKit.button("Небо", func():
		sky.push_back(sky.pop_front())
		circus.apply_phase(sky[0]), 200))
	bar.add_child(UIKit.button("Поставить кубик", func():
		var p := player.position + Basis(Vector3.UP, player.yaw) * Vector3(0, 0, -2.2)
		var kit := MeshKit.new()
		var s := 0.9
		kit.box(Mats.get_mat("block", Circus.PALETTE.pick_random(), 0.4, true), Vector3.ZERO, Vector3(s, s, s))
		var n := Node3D.new()
		n.position = p + Vector3(0, s * 0.5, 0)
		circus.add_child(n)
		kit.commit(n)
		MeshKit.collider(n, Vector3.ZERO, Vector3(s, s, s))
		Sound.play("boing"), 260))
	bar.add_child(UIKit.button("Позвать друзей", func():
		var i := 0
		for c in circus.actors.values():
			var a := player.yaw + PI + (i - 2) * 0.55
			c.place(player.position + Vector3(-sin(a), 0, -cos(a)) * -3.0, 0)
			i += 1
		Sound.play("quest"), 260))


# ---------- системное ----------

func _process(delta: float) -> void:
	if not _in_game:
		if is_instance_valid(_menu_camera):
			_menu_angle += delta * 0.25
			_menu_camera.position = Vector3(sin(_menu_angle * 0.4) * 3.0 - 1.0, 2.6, 4.5)
			_menu_camera.look_at(Vector3(-1.5, 2.0, -5))
		return
	touch.active = not Game.busy and not get_tree().paused


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.physical_keycode == KEY_ESCAPE:
			if get_tree().paused:
				resume()
			else:
				pause()
		elif event.physical_keycode == KEY_J and _in_game:
			_journal()


func _notification(what: int) -> void:
	match what:
		NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_APPLICATION_FOCUS_OUT:
			if _in_game:
				_save_if_safe()
				if OS.has_feature("mobile"):
					pause()
		NOTIFICATION_WM_GO_BACK_REQUEST:
			if get_tree().paused:
				resume()
			elif _in_game:
				pause()
			else:
				get_tree().quit()
