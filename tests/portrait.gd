extends Node3D
## Все пятеро в тех же местах и масштабе, что на референсе (1672x941):
## godot --resolution 1672x941 res://tests/portrait.tscn -- <файл.png> [настроение] [выражение] [поворот]

const M := 0.0032  # метров в пикселе референса
const AT := {"face": 185.0, "visor": 480.0, "fleur": 794.0, "kroll": 1132.5, "trigon": 1470.0}


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color8(29, 23, 33)
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.size = 941 * M
	cam.position = Vector3(0, (882.5 - 470.5) * M, 6)
	add_child(cam)
	for id in AT:
		var yaw := float(args[3]) if args.size() > 3 else 0.0
		var c := Character.create(self, id, Vector3((AT[id] - 836.0) * M, 0, 0), yaw)
		if args.size() > 1:
			c.set_mood(int(args[1]))
		if args.size() > 2:
			c.set_face(args[2])
		c.set_process(false)
	for i in 6:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(args[0])
	get_tree().quit()
