"""Browser edit operations, modelled on the desktop edit controllers.

An edit is transactional at the stroke level: a single snapshot is kept per
successful action, so theme changes and door-kind cycles undo exactly.
"""
from donjuan.core.hallway import Hallway
from donjuan.core.room import Room
from donjuan.village.scene import VillageTree

THEMES = {"default", "treasury", "throne", "prison", "barracks", "crypt"}
TOOLS = {"building", "road", "tree", "erase"}


class EditError(ValueError):
    pass


def _cell(scene, row, col):
    if not (0 <= row < scene.n_rows and 0 <= col < scene.n_cols):
        raise EditError("Координаты вне сетки")
    return scene.grid.cells[row][col]


def _edge(scene, row, col, index):
    cell = _cell(scene, row, col)
    if not (0 <= index < len(cell.edges)):
        raise EditError("Неверный индекс грани")
    edge = cell.edges[index]
    if edge is None or edge.cell1 is None or edge.cell2 is None:
        raise EditError("Нельзя поставить дверь на границе карты")
    if edge.cell1.filled or edge.cell2.filled:
        raise EditError("Нельзя поставить дверь у сплошной стены")
    return edge


# ── Undo snapshots ──────────────────────────────────────────────────────────
# A shallow, scene-aware snapshot instead of ``copy.deepcopy``: the object graph
# (cells ↔ edges ↔ spaces) is cyclic and deep, and deep-copying a larger grid
# intermittently exceeds Python's recursion limit. The desktop edit controllers
# snapshot exactly these pieces, which is also far cheaper.


def _take_snapshot(scene) -> dict:
    cells = {}
    edges = {}
    spaces = {}

    for r in range(scene.n_rows):
        for c in range(scene.n_cols):
            cell = scene.grid.cells[r][c]
            cells[(r, c)] = (cell.filled, cell.space)

            space = cell.space
            if space is not None and id(space) not in spaces:
                spaces[id(space)] = {
                    "space": space,
                    "cells": set(space.cells),
                    "entrances": list(getattr(space, "entrances", [])),
                    "theme": getattr(space, "theme", None),
                    "ordered_cells": (
                        list(space._ordered_cells)
                        if isinstance(space, Hallway)
                        else None
                    ),
                }

            for edge in cell.edges or []:
                if edge is not None and id(edge) not in edges:
                    edges[id(edge)] = (
                        edge,
                        edge.has_door,
                        edge.door_kind,
                        edge.door_state,
                        edge.wall_kind,
                    )

    snapshot = {"cells": cells, "edges": edges, "spaces": spaces}

    if scene.scene_type == "village":
        snapshot.update(
            {
                "buildings": dict(scene.buildings),
                "roads": dict(scene.roads),
                "trees": dict(scene.trees),
                "building_entrances": dict(scene.building_entrances),
            }
        )
    else:
        snapshot.update(
            {
                "_rooms": dict(scene._rooms),
                "_hallways": dict(scene._hallways),
                "room_entrances": {
                    name: list(entrances)
                    for name, entrances in scene.room_entrances.items()
                },
            }
        )

    return snapshot


def _restore_snapshot(scene, snapshot: dict) -> None:
    if scene.scene_type == "village":
        scene.buildings = dict(snapshot["buildings"])
        scene.roads = dict(snapshot["roads"])
        scene.trees = dict(snapshot["trees"])
        scene.building_entrances = dict(snapshot["building_entrances"])
    else:
        scene._rooms = dict(snapshot["_rooms"])
        scene._hallways = dict(snapshot["_hallways"])
        scene.room_entrances = {
            name: list(entrances)
            for name, entrances in snapshot["room_entrances"].items()
        }

    for space_snapshot in snapshot["spaces"].values():
        space = space_snapshot["space"]
        space._cells = set(space_snapshot["cells"])
        if isinstance(space, Hallway) and space_snapshot["ordered_cells"] is not None:
            space._ordered_cells = list(space_snapshot["ordered_cells"])
        if hasattr(space, "entrances"):
            space.entrances = list(space_snapshot["entrances"])
        if hasattr(space, "theme"):
            space.theme = space_snapshot["theme"]
        if hasattr(space, "_cell_coordinates"):
            space.reset_cell_coordinates()

    for (r, c), (filled, space) in snapshot["cells"].items():
        cell = scene.grid.cells[r][c]
        cell.filled = filled
        cell.set_space(space)

    for _eid, (edge, has_door, door_kind, door_state, wall_kind) in snapshot[
        "edges"
    ].items():
        if has_door:
            edge.set_door(kind=door_kind, state=door_state)
        else:
            edge.clear_door()
        # ``set_door``/``clear_door`` reset the wall kind, so restore it last.
        edge.wall_kind = wall_kind


def apply_edit(session, *, action, cells=None, row=None, col=None, edge_index=None,
               theme="default", tool=None):
    """Apply an edit and return remaining undo depth. Raises before mutation for bad input."""
    scene = session['scene']
    kind = session['params']['scene_type']
    if kind not in ("Dungeon", "Village") or (
        kind == "Dungeon" and session['params']['grid_type'] != "Square"
    ):
        raise EditError("Редактирование этой сетки не поддерживается")
    if theme not in THEMES:
        raise EditError("Неизвестная тема")
    if action == "paint":
        if not cells or len(cells) > 10000:
            raise EditError("Укажите клетки для рисования")
        for r, c in cells:
            _cell(scene, r, c)
        if kind == "Village" and tool not in TOOLS:
            raise EditError("Неизвестный инструмент")
    elif action == "theme":
        cell = _cell(scene, row, col)
        if not isinstance(cell.space, (Room, Hallway)):
            raise EditError("Выберите комнату или коридор")
    elif action == "door":
        edge = _edge(scene, row, col, edge_index)
        if kind == "Village":
            a, b = edge.cell1.space, edge.cell2.space
            if not (isinstance(a, Room) ^ isinstance(b, Room)):
                raise EditError("Дверь можно поставить только на границе здания")
    else:
        raise EditError("Неизвестное действие")

    # Snapshot space memberships and entrances as well as cell flags. In
    # particular, a door-kind cycle cannot be undone by a second cycle and a
    # village stroke can create/prune multiple spaces.
    snapshot = _take_snapshot(scene)
    if action == "theme":
        cell.space.theme = theme
    elif action == "door":
        edge.cycle_door_kind()
        if kind == "Village":
            scene.rebuild_all_building_entrances()
    elif kind == "Dungeon":
        fill = not _cell(scene, *cells[0]).filled
        for r, c in dict.fromkeys(map(tuple, cells)):
            cell = _cell(scene, r, c)
            if cell.filled == fill:
                continue
            cell.filled = fill
            if fill:
                cell.set_space(None)
            for edge in cell.edges or []:
                if edge is not None:
                    edge.clear_door()
    else:
        target = None
        for r, c in dict.fromkeys(map(tuple, cells)):
            cell = _cell(scene, r, c)
            old = cell.space
            if tool == "building" and isinstance(old, Room):
                if target is None or target is old:
                    old.theme = theme
                    target = old
                continue
            if tool == "road" and isinstance(old, Hallway):
                if target is None or target is old:
                    old.theme = theme
                    target = old
                continue
            if tool in ("building", "road") and isinstance(old, Room):
                continue  # roads and other buildings cannot overwrite buildings
            if tool == "tree" and isinstance(old, (Room, VillageTree)):
                continue
            scene.clear_doors_for_cell(cell)
            if old is not None:
                cell.set_space(None)
                cell.filled = False
                scene.prune_empty_space(old)
            if tool == "erase":
                cell.filled = False
            elif tool == "tree":
                cell.filled = True
                tree = VillageTree(cells={cell}, name=scene.next_tree_name())
                scene.add_tree(tree)
                scene.emplace_space(tree)
            else:
                if target is None:
                    target = (Room(name=scene.next_building_name(), theme=theme)
                              if tool == "building" else
                              Hallway(name=scene.next_road_name(), theme=theme))
                    if tool == "building":
                        scene.add_building(target)
                    else:
                        scene.add_road(target)
                cell.filled = False
                cell.set_space(target)
                scene.rebuild_space_membership(target)
        scene.rebuild_all_building_entrances()

    history = session.setdefault('edit_history', [])
    history.append(snapshot)
    if len(history) > 20:
        history.pop(0)
    return len(history)


def undo_edit(session):
    history = session.setdefault('edit_history', [])
    if not history:
        raise EditError("Нечего отменять")
    scene = session['scene']
    _restore_snapshot(scene, history.pop())
    if session['params']['scene_type'] == 'Dungeon':
        session['dungeon'] = scene
    return len(history)
