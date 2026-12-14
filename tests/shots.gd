extends Node
## Скриншоты: xvfb-run godot --path . res://tests/shots.tscn -- <папка>

var main: Node
var out := ""


func _ready() -> void:
	out = OS.get_cmdline_user_args()[0]
	SaveManager.erase()
	Settings.quality = 2
	main = load("res://scenes/main/main.tscn").instantiate()
	add_child(main)
	await shot("menu", 60)
	main.start_game(false)
	await frames(3)
	main._clear_overlay()
	Game.busy = false
	Anomalies.enabled = false
	await view(Vector3(0, 0, 6), 0.0, -0.16, "arena")
	await view(Vector3(3, 0, 1), -0.55, -0.1, "arena_east")
	await view(Vector3(-6, 0, 9), 0.65, -0.18, "blocks")
	main.dialogue_view(main.circus.actors["fleur"])
	main.dialogue.open("fleur", main.circus.actors["fleur"])
	await shot("talk", 70)
	main.dialogue.close()
	main.player_view()
	Game.chapter = 2
	Game.set_flag("show2_done")
	await view(Vector3(0, 0, -25), 0.0, -0.12, "corridor", 90)
	Game.chapter = 3
	Game.set_flag("day3")
	Game.anomaly_level = 2
	Game.set_flag("truth")
	main.story.sync(true)
	await view(Vector3(0, 0, 8), 0.0, -0.1, "arena_dark", 60)
	Game.set_flag("node0")
	Game.set_flag("node1")
	Game.set_flag("node2")
	await view(Vector3(0, 0, -53), 0.0, 0.08, "hall", 60)
	main.dialogue_view(main.circus.actors["kroll"])
	await shot("kroll_dark", 60)
	SaveManager.erase()
	get_tree().quit()


func frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func view(pos: Vector3, yaw: float, pitch: float, name: String, wait := 45) -> void:
	main.player.position = pos + Vector3(0, 0.05, 0)
	main.player.yaw = yaw
	main.player.pitch = pitch
	await shot(name, wait)


func shot(name: String, wait: int) -> void:
	await frames(wait)
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, name])
	print(name, " draw=", Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), " tris=", Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
