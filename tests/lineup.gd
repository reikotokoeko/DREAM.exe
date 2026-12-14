extends Node3D
## Линейка персонажей для проверки моделей: ... res://tests/lineup.tscn -- <папка>


func _ready() -> void:
	var out: String = OS.get_cmdline_user_args()[0]
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.3, 0.14, 0.36)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.75, 0.65, 0.85)
	env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-35, 25, 0)
	add_child(sun)
	var cam := Camera3D.new()
	cam.position = Vector3(0, 1.3, 5.9)
	cam.fov = 36
	add_child(cam)
	var list: Array[Character] = []
	var ids := ["face", "visor", "fleur", "kroll", "trigon", "hero"]
	for i in ids.size():
		list.append(Character.create(self, ids[i], Vector3(-3.4 + i * 1.36, 0, 0)))
	for pass_name in ["calm", "dark"]:
		if pass_name == "dark":
			for c in list:
				if c.id != "hero":
					c.set_mood(2)
		for i in 20:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/lineup_%s.png" % [out, pass_name])
	get_tree().quit()
