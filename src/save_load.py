import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from board import Board
from blocks import Block
from sand_container import SandContainer


LEVELS_DIR = Path(__file__).resolve().parent.parent / "levels"
LEVEL_FORMAT_VERSION = 1


def _color_to_list(color):
    if not isinstance(color, (tuple, list)) or len(color) != 3:
        raise ValueError("Every block and container must have an RGB colour.")
    values = [int(channel) for channel in color]
    if any(channel < 0 or channel > 255 for channel in values):
        raise ValueError("RGB colour values must be between 0 and 255.")
    return values


def _shape_to_list(shape):
    cells = sorted((int(x), int(y)) for x, y in shape)
    if not cells or len(cells) != len(set(cells)):
        raise ValueError("Object shapes must contain unique cells.")
    return [list(cell) for cell in cells]


def board_to_dict(board):
    return {
        "format_version": LEVEL_FORMAT_VERSION,
        "width": board.width,
        "height": board.height,
        "playable_cells": [list(cell) for cell in sorted(board.playable_cells)],
        "walls": [list(cell) for cell in sorted(board.walls)],
        "blocks": [
            {
                "id": block.block_id,
                "color": _color_to_list(block.color),
                "shape": _shape_to_list(block.shape),
                "position": [block.x, block.y],
            }
            for block in board.blocks
        ],
        "containers": [
            {
                "id": container.container_id,
                "color": _color_to_list(container.color),
                "shape": _shape_to_list(container.shape),
                "position": [container.x, container.y],
            }
            for container in board.containers
        ],
    }


def _read_int_pair(value, label):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{label} must be a pair of integers.")
    if any(type(item) is not int for item in value):
        raise ValueError(f"{label} must contain integers.")
    return tuple(value)


def _read_shape(value, label):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must contain at least one cell.")
    shape = [_read_int_pair(cell, label) for cell in value]
    if len(shape) != len(set(shape)):
        raise ValueError(f"{label} contains duplicate cells.")
    return shape


def _read_color(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("An object has an invalid RGB colour.")
    if any(type(channel) is not int or not 0 <= channel <= 255 for channel in value):
        raise ValueError("RGB colour values must be integers from 0 to 255.")
    return tuple(value)


def board_from_dict(data):
    if not isinstance(data, dict):
        raise ValueError("The level file must contain a JSON object.")
    if data.get("format_version") != LEVEL_FORMAT_VERSION:
        raise ValueError("This level file version is not supported.")

    width, height = data.get("width"), data.get("height")
    if type(width) is not int or type(height) is not int or not (1 <= width <= 100 and 1 <= height <= 100):
        raise ValueError("Board dimensions must be between 1 and 100.")

    new_board = Board(width, height)
    raw_playable = data.get("playable_cells")
    if not isinstance(raw_playable, list) or not raw_playable:
        raise ValueError("The level has no playable board cells.")
    playable = {_read_int_pair(cell, "Playable cell") for cell in raw_playable}
    if len(playable) != len(raw_playable):
        raise ValueError("The playable-cell list contains duplicates.")
    if any(not (0 <= x < width and 0 <= y < height) for x, y in playable):
        raise ValueError("A playable cell is outside the board.")
    new_board.playable_cells = playable

    raw_walls = data.get("walls", [])
    if not isinstance(raw_walls, list):
        raise ValueError("The wall list is invalid.")
    for raw_cell in raw_walls:
        x, y = _read_int_pair(raw_cell, "Wall position")
        if not new_board.add_wall(x, y):
            raise ValueError("A wall is outside the playable board or overlaps another object.")

    raw_blocks = data.get("blocks", [])
    if not isinstance(raw_blocks, list):
        raise ValueError("The block list is invalid.")
    seen_block_ids = set()
    for item in raw_blocks:
        block_id = item.get("id")
        if type(block_id) is not int or block_id in seen_block_ids:
            raise ValueError("A block has an invalid or duplicate ID.")
        seen_block_ids.add(block_id)
        color = _read_color(item.get("color"))
        shape = _read_shape(item.get("shape"), "Block shape")
        x, y = _read_int_pair(item.get("position"), "Block position")
        block = Block(block_id, color, shape, (x, y))
        if not new_board.add_block(block):
            raise ValueError(f"Block {block_id} is outside the board or overlaps another object.")

    raw_containers = data.get("containers", [])
    if not isinstance(raw_containers, list):
        raise ValueError("The sand-container list is invalid.")
    seen_container_ids = set()
    for item in raw_containers:
        container_id = item.get("id")
        if type(container_id) is not int or container_id in seen_container_ids:
            raise ValueError("A sand container has an invalid or duplicate ID.")
        seen_container_ids.add(container_id)
        color = _read_color(item.get("color"))
        shape = _read_shape(item.get("shape"), "Sand-container shape")
        x, y = _read_int_pair(item.get("position"), "Sand-container position")
        container = SandContainer(container_id, color, shape, (x, y))
        if not new_board.add_container(container):
            raise ValueError(f"Sand container {container_id} is outside the board or overlaps another object.")

    return new_board


def _dialog_root():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return root


def save_level_dialog(board):
    LEVELS_DIR.mkdir(parents=True, exist_ok=True)
    root = _dialog_root()
    try:
        path = filedialog.asksaveasfilename(
            parent=root,
            title="Save puzzle level",
            initialdir=str(LEVELS_DIR),
            defaultextension=".json",
            filetypes=[("JSON level", "*.json")],
        )
        if not path:
            return False
        data = board_to_dict(board)
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
        messagebox.showinfo("Level saved", f"Level saved successfully:\n{path}", parent=root)
        return True
    except (OSError, ValueError, TypeError) as error:
        messagebox.showerror("Could not save level", str(error), parent=root)
        return False
    finally:
        root.destroy()


def load_level_dialog(board):
    LEVELS_DIR.mkdir(parents=True, exist_ok=True)
    root = _dialog_root()
    try:
        path = filedialog.askopenfilename(
            parent=root,
            title="Load puzzle level",
            initialdir=str(LEVELS_DIR),
            filetypes=[("JSON level", "*.json")],
        )
        if not path:
            return False

        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)

        loaded_board = board_from_dict(data)
        # Replace the existing board's contents only after full validation.
        board.__dict__.update(loaded_board.__dict__)
        messagebox.showinfo("Level loaded", f"Level loaded successfully:\n{path}", parent=root)
        return True
    except (OSError, json.JSONDecodeError, ValueError, TypeError, KeyError, AttributeError) as error:
        messagebox.showerror("Could not load level", str(error), parent=root)
        return False
    finally:
        root.destroy()
