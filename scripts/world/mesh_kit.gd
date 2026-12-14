class_name MeshKit
extends RefCounted
## Сборщик статической геометрии: копит треугольники по материалам и склеивает в один меш.
## UV задаются в метрах / tile, поэтому текстуры не растягиваются.

var _st := {}
var xform := Transform3D.IDENTITY
var tile := 2.0


func _tool(mat: Material) -> SurfaceTool:
	if not _st.has(mat):
		var s := SurfaceTool.new()
		s.begin(Mesh.PRIMITIVE_TRIANGLES)
		_st[mat] = s
	return _st[mat]


func _vert(s: SurfaceTool, p: Vector3, n: Vector3, uv: Vector2) -> void:
	s.set_normal((xform.basis * n).normalized())
	s.set_uv(uv)
	s.add_vertex(xform * p)


func tri(mat: Material, p: Array, n: Array, uv: Array) -> void:
	var s := _tool(mat)
	for i in [0, 2, 1]:
		_vert(s, p[i], n[i], uv[i])


## a, b, c, d — против часовой стрелки, если смотреть с лицевой стороны (a — низ слева)
func quad(mat: Material, a: Vector3, b: Vector3, c: Vector3, d: Vector3, uv_rect := Rect2()) -> void:
	var n := (b - a).cross(d - a).normalized()
	var u := a.distance_to(b) / tile
	var v := a.distance_to(d) / tile
	var r := uv_rect if uv_rect.has_area() else Rect2(0, 0, u, v)
	var uv := [Vector2(r.position.x, r.end.y), r.end, Vector2(r.end.x, r.position.y), r.position]
	tri(mat, [a, b, c], [n, n, n], [uv[0], uv[1], uv[2]])
	tri(mat, [a, c, d], [n, n, n], [uv[0], uv[2], uv[3]])


func box(mat: Material, center: Vector3, size: Vector3, yaw := 0.0, pitch := 0.0, roll := 0.0) -> void:
	var b := Basis.from_euler(Vector3(pitch, yaw, roll))
	var h := size * 0.5
	var p := func(x: float, y: float, z: float) -> Vector3: return center + b * Vector3(x * h.x, y * h.y, z * h.z)
	quad(mat, p.call(-1, -1, 1), p.call(1, -1, 1), p.call(1, 1, 1), p.call(-1, 1, 1))
	quad(mat, p.call(1, -1, -1), p.call(-1, -1, -1), p.call(-1, 1, -1), p.call(1, 1, -1))
	quad(mat, p.call(1, -1, 1), p.call(1, -1, -1), p.call(1, 1, -1), p.call(1, 1, 1))
	quad(mat, p.call(-1, -1, -1), p.call(-1, -1, 1), p.call(-1, 1, 1), p.call(-1, 1, -1))
	quad(mat, p.call(-1, 1, 1), p.call(1, 1, 1), p.call(1, 1, -1), p.call(-1, 1, -1))
	quad(mat, p.call(-1, -1, -1), p.call(1, -1, -1), p.call(1, -1, 1), p.call(-1, -1, 1))


## Тело вращения по профилю: [Vector3(y, радиус_x, радиус_z), ...] снизу вверх
func lathe(mat: Material, profile: Array, sides := 10, center := Vector3.ZERO) -> void:
	var rings := []
	var normals := []
	for i in profile.size():
		var pr: Vector3 = profile[i]
		var prev: Vector3 = profile[maxi(i - 1, 0)]
		var next: Vector3 = profile[mini(i + 1, profile.size() - 1)]
		var slope := -((next.y + next.z) - (prev.y + prev.z)) * 0.5 / maxf(next.x - prev.x, 0.001)
		var ring := []
		var nr := []
		for s in sides + 1:
			var a := TAU * s / sides
			ring.append(center + Vector3(sin(a) * pr.y, pr.x, cos(a) * pr.z))
			nr.append(Vector3(sin(a), clampf(slope, -2.0, 2.0), cos(a)).normalized())
		rings.append(ring)
		normals.append(nr)
	for i in profile.size() - 1:
		for s in sides:
			var u0 := float(s) / sides * 2.0
			var u1 := float(s + 1) / sides * 2.0
			var v0: float = -profile[i].x / tile
			var v1: float = -profile[i + 1].x / tile
			tri(mat, [rings[i][s], rings[i][s + 1], rings[i + 1][s + 1]], [normals[i][s], normals[i][s + 1], normals[i + 1][s + 1]],
				[Vector2(u0, v0), Vector2(u1, v0), Vector2(u1, v1)])
			tri(mat, [rings[i][s], rings[i + 1][s + 1], rings[i + 1][s]], [normals[i][s], normals[i + 1][s + 1], normals[i + 1][s]],
				[Vector2(u0, v0), Vector2(u1, v1), Vector2(u0, v1)])


func cylinder(mat: Material, base: Vector3, r_bottom: float, r_top: float, height: float, sides := 10) -> void:
	lathe(mat, [Vector3(0, r_bottom, r_bottom), Vector3(height, r_top, r_top)], sides, base)
	for s in sides:
		var a := TAU * s / sides
		var b := TAU * (s + 1) / sides
		var top := base + Vector3(0, height, 0)
		tri(mat, [top, top + Vector3(sin(a), 0, cos(a)) * r_top, top + Vector3(sin(b), 0, cos(b)) * r_top],
			[Vector3.UP, Vector3.UP, Vector3.UP], [Vector2(0.5, 0.5), Vector2(sin(a), cos(a)), Vector2(sin(b), cos(b))])


## Эллипсоид с произвольным поворотом
func blob(mat: Material, center: Vector3, radii: Vector3, basis := Basis(), seg := 14, rings := 8) -> void:
	var pts := []
	var nrm := []
	for i in rings + 1:
		var v := PI * i / rings - PI * 0.5
		var row := []
		var nr := []
		for j in seg + 1:
			var a := TAU * j / seg
			var d := Vector3(cos(v) * sin(a), sin(v), cos(v) * cos(a))
			row.append(center + basis * (d * radii))
			nr.append(basis * (d / radii).normalized())
		pts.append(row)
		nrm.append(nr)
	for i in rings:
		for j in seg:
			var u0 := float(j) / seg
			var u1 := float(j + 1) / seg
			var v0 := 1.0 - float(i) / rings
			var v1 := 1.0 - float(i + 1) / rings
			tri(mat, [pts[i][j], pts[i][j + 1], pts[i + 1][j + 1]], [nrm[i][j], nrm[i][j + 1], nrm[i + 1][j + 1]], [Vector2(u0, v0), Vector2(u1, v0), Vector2(u1, v1)])
			tri(mat, [pts[i][j], pts[i + 1][j + 1], pts[i + 1][j]], [nrm[i][j], nrm[i + 1][j + 1], nrm[i + 1][j]], [Vector2(u0, v0), Vector2(u1, v1), Vector2(u0, v1)])


## Конусная труба между двумя точками (конечности, дуги)
func tube(mat: Material, a: Vector3, b: Vector3, ra: float, rb: float, sides := 8) -> void:
	var up := (b - a).normalized()
	var x := up.cross(Vector3.FORWARD if absf(up.z) < 0.9 else Vector3.RIGHT).normalized()
	var z := x.cross(up)
	var vlen := a.distance_to(b) / tile
	for i in sides:
		var a0 := TAU * i / sides
		var a1 := TAU * (i + 1) / sides
		var n0 := x * sin(a0) + z * cos(a0)
		var n1 := x * sin(a1) + z * cos(a1)
		var u0 := float(i) / sides
		var u1 := float(i + 1) / sides
		tri(mat, [a + n0 * ra, a + n1 * ra, b + n1 * rb], [n0, n1, n1], [Vector2(u0, 0), Vector2(u1, 0), Vector2(u1, vlen)])
		tri(mat, [a + n0 * ra, b + n1 * rb, b + n0 * rb], [n0, n1, n0], [Vector2(u0, 0), Vector2(u1, vlen), Vector2(u0, vlen)])


func torus(mat: Material, center: Vector3, radius: float, thick: float, basis := Basis(), seg := 28) -> void:
	for i in seg:
		var a0 := TAU * i / seg
		var a1 := TAU * (i + 1) / seg
		tube(mat, center + basis * Vector3(sin(a0) * radius, 0, cos(a0) * radius), center + basis * Vector3(sin(a1) * radius, 0, cos(a1) * radius), thick, thick, 6)


func mesh() -> ArrayMesh:
	var out: ArrayMesh = null
	for mat in _st:
		var s: SurfaceTool = _st[mat]
		if mat is StandardMaterial3D and mat.normal_enabled:
			s.generate_tangents()
		s.set_material(mat)
		out = s.commit(out)
	return out


func commit(parent: Node3D, shadows := true) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh()
	if not shadows:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	_st = {}
	return mi


static func collider(parent: Node3D, center: Vector3, size: Vector3, yaw := 0.0) -> StaticBody3D:
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	shape.shape = bs
	body.add_child(shape)
	body.position = center
	body.rotation.y = yaw
	parent.add_child(body)
	return body
