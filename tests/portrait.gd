extends Node3D
## Крупный план персонажа в ракурсе 3D-кадра: ... res://tests/portrait.tscn -- <файл.png> <id> [настроение] [выражение] [поворот]


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.38, 0.2, 0.62)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.82, 0.5, 0.85)
	env.ambient_light_energy = 0.68
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	for l in [[Vector3(-24, 26, 0), Color(1.0, 0.82, 0.62), 1.3], [Vector3(-12, -125, 0), Color(1.0, 0.25, 0.65), 1.1], [Vector3(-20, 140, 0), Color(0.45, 0.35, 1.0), 0.7]]:
		var d := DirectionalLight3D.new()
		d.rotation_degrees = l[0]
		d.light_color = l[1]
		d.light_energy = l[2]
		add_child(d)
	for i in range(-8, 9):
		for j in range(-8, 4):
			var tile := MeshInstance3D.new()
			var m := PlaneMesh.new()
			m.size = Vector2(0.5, 0.5)
			tile.mesh = m
			tile.position = Vector3(i * 0.5, -0.005, j * 0.5)
			tile.material_override = Mats.color(Color(0.85, 0.55, 0.75) if (i + j) % 2 == 0 else Color(0.36, 0.1, 0.42), 0.3)
			add_child(tile)
	var cam := Camera3D.new()
	cam.position = Vector3(0.049, 1.286, 6.45)
	cam.fov = 24
	add_child(cam)
	var c := Character.create(self, args[1], Vector3.ZERO, float(args[4]) if args.size() > 4 else 0.06)
	if args.size() > 2:
		c.set_mood(int(args[2]))
	if args.size() > 3:
		c.set_face(args[3])
	c.set_process(false)
	if args[1] == "kroll":
		c.head.rotation = Vector3(0.02, 0.1, -0.07)
	for i in 8:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(args[0])
	get_tree().quit()
