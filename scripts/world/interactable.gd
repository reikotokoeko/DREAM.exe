class_name Interactable
extends Node3D
## Всё, с чем можно взаимодействовать: игрок выбирает ближайший в радиусе.

var prompt := "Осмотреть"
var action := Callable()
var radius := 2.0
var active := true


static func make(parent: Node3D, pos: Vector3, reach: float, text: String, on_use: Callable) -> Interactable:
	var it := Interactable.new()
	it.prompt = text
	it.action = on_use
	it.radius = reach
	it.position = pos
	it.add_to_group("interact")
	parent.add_child(it)
	return it


func available() -> bool:
	return active and is_visible_in_tree()


func use() -> void:
	if action.is_valid():
		action.call()
