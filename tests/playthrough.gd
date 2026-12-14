extends Node
## Автопрохождение всей игры, включая три концовки. Запуск:
##   godot --headless --path . res://tests/playthrough.tscn

var main: Node
var fails := 0
var checks := 0


func ok(cond: bool, what: String) -> void:
	checks += 1
	if not cond:
		fails += 1
		print("  FAIL: ", what)


func wait(frames := 4) -> void:
	for i in frames:
		await get_tree().physics_frame
	await get_tree().process_frame


func sec(s: float) -> void:
	await get_tree().create_timer(s).timeout


func P() -> Player:
	return main.player


func S() -> Story:
	return main.story


func _ready() -> void:
	Engine.time_scale = 4.0
	SaveManager.erase()
	main = load("res://scenes/main/main.tscn").instantiate()
	add_child(main)
	await wait()
	main.start_game(false)
	await press("Открыть глаза")
	await run()
	print("ИТОГО: %d проверок, ошибок: %d" % [checks, fails])
	SaveManager.erase()
	get_tree().quit(1 if fails else 0)


## Нажать кнопку на полноэкранной заставке или в записке
func press(text: String) -> void:
	for i in 600:
		if main._overlay:
			for b in main._overlay.find_children("*", "Button", true, false):
				if b.text == text and not b.is_queued_for_deletion():
					b.pressed.emit()
					await wait(8)
					main._clear_overlay()
					return
		await get_tree().process_frame
	ok(false, "нет кнопки «%s»" % text)


func go(at: Vector3, face: Vector3) -> void:
	P().position = Vector3(at.x, at.y + 0.05, at.z)
	P().velocity = Vector3.ZERO
	var d := face - at
	P().yaw = atan2(-d.x, -d.z)
	await wait(5)


func use(target: Vector3, offset: Vector3, expect: String) -> bool:
	await go(target + offset, target)
	var it := P().focused
	var good := it != null and it.prompt.contains(expect)
	ok(good, "ожидалось «%s» у %s, есть: %s" % [expect, target, it.prompt if it else "ничего"])
	if good:
		P().interact()
		await wait()
	return good


func thing(id: String, expect: String, offset := Vector3(0, 0, 0.9)) -> bool:
	var n: Node3D = main.circus.things[id]
	return await use(n.global_position, offset, expect)


func talk(id: String, choices: Array = []) -> Array:
	var c: Character = main.circus.actors[id]
	var seen: Array = []
	if not await use(c.position, Vector3(0, 0, 1.7), "Поговорить: " + c.display_name):
		return seen
	await drive(seen, choices)
	return seen


func drive(seen: Array, choices: Array) -> void:
	var box: DialogueBox = main.dialogue
	var guard := 0
	while box.visible and guard < 60:
		guard += 1
		if seen.is_empty() or seen.back() != box.node_id:
			seen.append(box.node_id)
		box._text.visible_characters = -1
		var buttons := box._choices.get_children().filter(func(b): return not b.is_queued_for_deletion())
		if not buttons.is_empty():
			var index: int = choices.pop_front() if not choices.is_empty() else 0
			buttons[mini(index, buttons.size() - 1)].pressed.emit()
		else:
			box.advance()
		await get_tree().process_frame
	ok(not box.visible, "диалог не закончился")
	await wait()


## Честно допрыгать по кубикам
func climb(points: Array) -> bool:
	for point in points:
		var reached := false
		for i in 240:
			var to: Vector3 = point - P().position
			var flat := Vector2(to.x, to.z).length()
			if flat < 0.45 and absf(to.y) < 0.2 and P().is_on_floor():
				reached = true
				break
			P().override_move = Vector3(to.x, 0, to.z).normalized() * (1.0 if flat > 0.3 else 0.2)
			# прыгать, если цель выше и близко или впереди обрыв
			var ahead: Vector3 = P().position + Vector3(to.x, 0, to.z).normalized() * 0.3
			var ray := PhysicsRayQueryParameters3D.create(ahead + Vector3.UP * 0.2, ahead + Vector3.DOWN * 0.4, 1)
			var edge := P().position.y > 0.3 and P().get_world_3d().direct_space_state.intersect_ray(ray).is_empty()
			if P().is_on_floor() and ((to.y > 0.3 and flat < 2.3) or (edge and flat > 0.9)):
				P().jump()
			await get_tree().physics_frame
		P().override_move = Vector3.ZERO
		if not reached:
			print("    застрял у ", P().position, " цель ", point)
			return false
	return true


func play_show() -> void:
	await use(Vector3(13.3, 0, -8.6), Vector3(0, 0, 0.9), "представление")
	ok(S().show_active, "представление началось")
	var rounds := 0
	var failed_once := false
	while S().show_active and rounds < 8:
		for i in 900:
			if S().show_listening or not S().show_active:
				break
			await get_tree().process_frame
		if not S().show_active:
			break
		rounds += 1
		var seq: Array = S().sequence.duplicate()
		if not failed_once:
			failed_once = true
			await stand((seq[0] + 1) % 4)
			continue
		for n in seq:
			await stand(n)


func stand(n: int) -> void:
	P().position = Vector3(13.3, 0.1, -9.5)
	await wait(6)
	P().position = Circus.PADS[n] + Vector3(0, 0.12, 0)
	P().velocity = Vector3.ZERO
	await wait(10)


func reachable() -> Dictionary:
	var space: PhysicsDirectSpaceState3D = P().get_world_3d().direct_space_state
	var shape := CapsuleShape3D.new()
	shape.radius = 0.32
	shape.height = 1.3
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.collision_mask = 1
	var step := 0.5
	var start := Vector2i(0, 20)
	var seen := {start: true}
	var queue := [start]
	while not queue.is_empty():
		var c: Vector2i = queue.pop_back()
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var n: Vector2i = c + d
			if seen.has(n) or absi(n.x) > 48 or n.y > 48 or n.y < -145:
				continue
			q.transform = Transform3D(Basis(), Vector3(n.x * step, 0.85, n.y * step))
			if space.intersect_shape(q, 1).is_empty():
				seen[n] = true
				queue.append(n)
	return seen


func near(cells: Dictionary, p: Vector3, r := 1.5) -> bool:
	for c in cells:
		if Vector2(c.x * 0.5, c.y * 0.5).distance_to(Vector2(p.x, p.z)) < r:
			return true
	return false


func run() -> void:
	var circus: Circus = main.circus
	print("— сенсорное управление")
	await wait(10)
	var size: Vector2 = main.touch.size
	ok(main.touch.active and size.x > 0, "сенсор включён")
	var touch := func(index: int, pos: Vector2, pressed: bool):
		var e := InputEventScreenTouch.new()
		e.index = index
		e.position = pos
		e.pressed = pressed
		main.touch._input(e)
	var drag := func(index: int, pos: Vector2, rel: Vector2):
		var e := InputEventScreenDrag.new()
		e.index = index
		e.position = pos
		e.relative = rel
		main.touch._input(e)
	var z0 := P().position.z
	var yaw0 := P().yaw
	touch.call(0, Vector2(150, size.y - 150), true)
	drag.call(0, Vector2(150, size.y - 260), Vector2(0, -110))
	await wait(30)
	touch.call(0, Vector2(150, size.y - 260), false)
	touch.call(1, Vector2(size.x * 0.7, 300), true)
	drag.call(1, Vector2(size.x * 0.7 + 100, 300), Vector2(100, 0))
	await wait(3)
	touch.call(1, Vector2(size.x * 0.7, 300), false)
	ok(z0 - P().position.z > 1.0, "стик двигает героя")
	ok(absf(P().yaw - yaw0) > 0.2, "свайп крутит камеру")
	await wait(30)
	touch.call(2, main.touch.jump_center(), true)
	await wait(12)
	ok(P().position.y > 0.5, "кнопка прыжка")
	touch.call(2, main.touch.jump_center(), false)
	await wait(60)

	print("— проходимость арены")
	var cells := reachable()
	for id in ["antenna0", "antenna1", "mirror"]:
		ok(near(cells, circus.things[id].global_position), "не дойти: " + id)
	for id in circus.actors:
		ok(near(cells, circus.actors[id].position, 2.0), "не дойти: " + id)
	for p in Circus.PADS + [Vector3(13.3, 0, -8.6), Vector3(-14, 0, 15), Vector3(12, 0, 10.5)]:
		ok(near(cells, p, 2.4), "не дойти: %s" % p)

	print("— день 1")
	await talk("face", [0])
	ok(Game.has("met_face"), "знакомство с Фэйсом")
	await talk("visor", [0])
	await talk("fleur", [1])
	await talk("kroll", [0])
	await talk("trigon")
	ok(Quests.status("meet") == "done" and Quests.status("tasks") == "active", "все знакомы")

	await go(Vector3(-11, 0, 4), Vector3(-13, 0, 3))
	var path := [Vector3(-13, 0.7, 3), Vector3(-15.2, 1.4, 1.4)]
	ok(await climb(path), "прыжки: первые ступени")
	await wait()
	await thing_here("star0")
	ok(await climb([Vector3(-16, 2.1, -1.4), Vector3(-14, 2.8, -3.4)]), "прыжки: верх")
	await thing_here("star1")
	ok(await climb([Vector3(-16, 2.1, -1.4), Vector3(-17.6, 2.1, -5.2)]), "прыжки: дальний кубик")
	await thing_here("star2")
	await talk("kroll")
	ok(Game.has("kroll_done"), "звёзды отданы")

	await thing("antenna0", "антенну")
	await thing("antenna1", "антенну")
	await talk("visor")
	ok(Game.has("visor_done"), "антенны отданы")

	print("— сохранение в середине")
	ok(SaveManager.save(), "сохранение")
	var had := Quests.state.duplicate(true)
	main.start_game(true)
	await wait(10)
	circus = main.circus
	ok(Quests.status("fleur") == "active" and Quests.status("kroll") == "done" and Quests.state.size() == had.size(), "загрузка восстановила задания")

	await thing("mirror", "зеркальце")
	await talk("fleur")
	for pair in [["btn_red", Vector3(12, 0, 10.5), "красную"], ["btn_yellow", Vector3(14.6, 0, 9), "жёлтую"], ["btn_blue", Vector3(16.2, 0, 6.4), "синюю"]]:
		await use(pair[1], Vector3(-0.9, 0, 0), pair[2])
	ok(Game.has("puzzle_done"), "кнопки")
	await talk("trigon")
	ok(Quests.status("show1") == "active", "все просьбы выполнены")

	await play_show()
	ok(Game.has("show1_done"), "представление пройдено")
	await use(Vector3(-14, 0, 15), Vector3(1.8, 0, 0), "спать")
	await press("Проснуться")

	print("— день 2")
	ok(S().day() == 2 and Game.anomaly_level == 1, "второй день")
	var seen := await talk("face", [0])
	ok(seen.has("f2_hello") and Game.has("met2_face"), "Фэйс повторяется")
	await talk("kroll", [0])
	await play_show()
	await sec(8)
	ok(Game.has("show2_done") and Quests.status("corridor") == "active", "дверь открылась")
	await wait(20)
	ok(near(reachable(), Vector3(2.4, 0, -41.5)), "коридор проходим")
	await use(Vector3(2.7, 0, -38.5), Vector3(-1, 0, 0), "картину")
	await press("Закрыть")
	await thing("record1", "запись", Vector3(-0.8, 0, 0.9))
	await press("Закрыть")
	await talk("visor")
	ok(Game.has("told_visor"), "Визор узнала")
	for d in Anomalies.defs:
		Anomalies._fire(d)
		await wait(2)
	await use(Vector3(-14, 0, 15), Vector3(1.8, 0, 0), "спать")
	await press("Проснуться")

	print("— день 3")
	ok(S().day() == 3 and main.circus.actors["face"].mood == 2, "друзья исказились")
	await wait(30)
	ok(near(reachable(), Vector3(0, 0, -64.5), 2.5), "зал проходим")
	seen = []
	await use(Vector3(0, 0, -64.5), Vector3(0, 0, 1.5), "Глазу")
	await drive(seen, [])
	ok(seen == ["c_silent"], "без записей Глаз молчит")
	await thing("record2", "запись", Vector3(1.2, 0, 0))
	await press("Закрыть")
	await thing("record3", "запись", Vector3(-1.2, 0, 0))
	await press("Закрыть")
	ok(Game.has("truth"), "правда открыта")

	print("— преследователь")
	await go(Vector3(0, 0, -50), Vector3(0, 0, -40))
	var start: Vector3 = S().watcher.position
	await sec(1.5)
	ok(S().watcher.visible and S().watcher.position.distance_to(start) > 0.5, "движется, пока не смотрят")
	await go(S().watcher.position + Vector3(0, 0, 6), S().watcher.position)
	await wait(10)
	start = S().watcher.position
	await sec(1.0)
	ok(S().watcher.position.distance_to(start) < 0.1, "замирает под взглядом")
	await go(S().watcher.position + Vector3(0, 0, 1.0), S().watcher.position + Vector3(0, 0, 9))
	await sec(0.5)
	ok(P().position.z > -47, "поймал и вернул ко входу")

	print("— напоминания")
	await talk("face", [1])
	ok(not Game.has("saved_face"), "неверный ответ не спасает")
	await talk("face", [0])
	await talk("visor", [1])
	await talk("fleur", [2])
	await talk("kroll", [0])
	await talk("trigon", [1])
	ok(Quests.status("remember") == "done", "все пятеро вспомнили себя")
	ok(main.circus.actors["kroll"].mood == 0, "вид восстановлен")

	print("— узлы и выбор")
	seen = []
	await use(Vector3(0, 0, -64.5), Vector3(0, 0, 1.5), "Глазу")
	var labels: Array = []
	main.dialogue.advance()
	for i in 12:
		main.dialogue._text.visible_characters = -1
		if main.dialogue.node_id == "c_offer":
			break
		main.dialogue.advance()
		await get_tree().process_frame
	labels = main.dialogue._choices.get_children().map(func(b): return b.text)
	ok(labels.size() == 3, "без узлов нет концовки Создатель: %s" % [labels])
	await drive([], [2])
	for i in 3:
		main.story.watcher.position = Vector3(0, 0, -68)
		await use(Circus.NODES[i], Vector3(0, 0, 1.2), "узел")
	ok(Quests.status("nodes") == "done", "узлы отключены")
	ok(SaveManager.save(), "сохранение перед выбором")
	var checkpoint := FileAccess.get_file_as_string(SaveManager.PATH)

	for pick in [["alliance", 0], ["absorb", 1], ["creator", 2]]:
		print("— концовка: ", pick[0])
		var f := FileAccess.open(SaveManager.PATH, FileAccess.WRITE)
		f.store_string(checkpoint)
		f.close()
		main.start_game(true)
		await wait(10)
		await use(Vector3(0, 0, -64.5), Vector3(0, 0, 1.5), "Глазу")
		await drive([], [pick[1]])
		await press("Войти в свой мир" if pick[0] == "creator" else "В главное меню")
		await wait(10)
		ok(SaveManager.read()["game"]["flags"].has("finished"), "концовка сохранена")
		if pick[0] == "creator":
			var buttons: Array = main.hud.find_children("*", "Button", true, false)
			var made := 0
			for b in buttons:
				if b.text in ["Небо", "Поставить кубик", "Позвать друзей"]:
					b.pressed.emit()
					made += 1
			await wait(10)
			ok(made == 3 and not Game.busy, "редактор создателя работает")
		else:
			ok(not main._in_game, "вернулись в меню")

	print("— пауза")
	main.start_game(true)
	await wait(10)
	main.pause()
	ok(get_tree().paused, "пауза")
	main.resume()
	ok(not get_tree().paused, "снятие паузы")


func thing_here(id: String) -> void:
	await wait(4)
	var n: Node3D = main.circus.things[id]
	P().yaw = atan2(-(n.global_position.x - P().position.x), -(n.global_position.z - P().position.z))
	await wait(3)
	ok(P().focused != null and P().focused.prompt.contains("звезду"), "звезда под рукой: " + id)
	P().interact()
	await wait()
	ok(Game.inventory.has(id), "взята " + id)
