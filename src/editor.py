
import pygame
import sys
import threading
import queue
import time
from pathlib import Path

# solver.py is kept in the project root, one folder above src/.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from blocks import Block
from sand_container import SandContainer
from save_load import save_level_dialog, load_level_dialog
from solver import Solver


class Editor:
    def __init__(self, board, renderer):
        self.board = board
        self.renderer = renderer
        self.screen = renderer.screen
        self.mode = "select"
        self.edit_setup_width = board.width
        self.edit_setup_height = board.height

        # Application screen: home, edit, or solve.
        self.screen_mode = "home"

        # Solver interface state.
        self.solve_target = None
        self.solve_stage = "target"  # target -> destination
        self.solve_destination = None
        self.solution = None
        self.solve_message = "Select a block on the board."
        self.solver_running = False
        self.solver_started_at = 0.0
        self.solver_result_queue = queue.Queue()
        self.solver_cancel_event = None
        self.solver_stats = None
        # Progress is latest-value-only: the worker never floods the UI queue.
        self.solver_progress_lock = threading.Lock()
        self.solver_progress_latest = None
        self.solve_remove_mode = False
        self.solve_rule_mode = None  # None, "freeze", or "return"
        self.frozen_block_ids = set()
        self.return_block_positions = {}
        self.solve_scroll = 0
        self.home_dragging_block = False
        self.home_drag_block = None
        self.home_drag_offset = (0, 0)
        self.executing = False
        self.execution_index = 0
        self.execution_next_time = 0

        # Shape designer
        self.shape_size = 5
        self.shape_grid = [
            [False for _ in range(self.shape_size)]
            for _ in range(self.shape_size)
        ]

        # Colour
        self.color = [32, 173, 97]
        self.palette = [
            (32, 173, 97),
            (40, 117, 223),
            (227, 76, 89),
            (242, 189, 24),
            (150, 80, 210),
            (220, 97, 189),
            (100, 100, 100),
            (240, 240, 240)
        ]

        self.dragging_slider = None
        self.selected_block = None
        self.dragging_block = False
        self.drag_offset = (0, 0)
        self.selected_container = None
        self.dragging_container = False
        self.drawing_container = False
        self.container_cells = set()
        self.container_last_cell = None
        self.container_drag_offset = (0, 0)

        self.cell_size = 30
        self.panel_x = getattr(renderer, "panel_x", (
            renderer.margin + board.width * renderer.cell_size + 20
        ))

    def screen_to_grid(self, position):
        mx, my = position

        x = (mx - self.renderer.margin) // self.renderer.cell_size
        y = (my - self.renderer.margin) // self.renderer.cell_size

        return int(x), int(y)

    def get_block_at(self, x, y):
        for block in reversed(self.board.blocks):
            if (x, y) in block.get_cells():
                return block
        return None

    def get_shape(self):
        return [
            (x, y)
            for y in range(self.shape_size)
            for x in range(self.shape_size)
            if self.shape_grid[y][x]
        ]

    def get_container_at(self, x, y):
        for container in reversed(self.board.containers):
            if (x, y) in container.get_cells():
                return container
        return None

    def can_place_container(self, container, new_x, new_y):
        return self.board.can_place_container(
            container, new_x, new_y
        )

    def can_place_container_cell(self, x, y):
        return self.board.is_inside(x, y) and not self.board.is_occupied(x, y) and not any(
            (x, y) in c.get_cells() for c in self.board.containers
        )

    def create_container_from_cells(self):
        if not self.container_cells:
            return

        min_x = min(x for x, y in self.container_cells)
        min_y = min(y for x, y in self.container_cells)

        shape = [
            (x - min_x, y - min_y)
            for x, y in self.container_cells
        ]

        container_id = max(
            (c.container_id for c in self.board.containers),
            default=0
        ) + 1

        container = SandContainer(
            container_id,
            tuple(self.color),
            shape,
            (min_x, min_y)
        )

        if self.board.add_container(container):
            self.selected_container = container

        self.container_cells.clear()

    def create_block(self):
        shape = self.get_shape()

        if not shape:
            return

        # Normalize the shape so its top-left cell is (0, 0)
        min_x = min(x for x, y in shape)
        min_y = min(y for x, y in shape)

        shape = [
            (x - min_x, y - min_y)
            for x, y in shape
        ]

        block_id = max(
            (b.block_id for b in self.board.blocks),
            default=0
        ) + 1

        block = Block(
            block_id,
            tuple(self.color),
            shape,
            (0, 0)
        )

        if self.board.can_place(block, 0, 0):
            self.board.add_block(block)
            self.selected_block = block

        else:
            # Find the first available position
            for y in range(self.board.height):
                for x in range(self.board.width):
                    if self.board.can_place(block, x, y):
                        block.move_to(x, y)
                        self.board.add_block(block)
                        self.selected_block = block
                        return

    def draw_button(self, rect, text, color=(65, 65, 65)):
        pygame.draw.rect(
            self.screen, color, rect, border_radius=6
        )

        font = pygame.font.SysFont("Arial", 17)
        surface = font.render(text, True, (255, 255, 255))

        self.screen.blit(
            surface,
            surface.get_rect(center=rect.center)
        )

    def draw_edit_setup_ui(self):
        self.draw_panel_background()
        title_font = pygame.font.SysFont("Arial", 20, bold=True)
        font = pygame.font.SysFont("Arial", 16)
        x = self.panel_x + 18
        self.screen.blit(title_font.render("BOARD SIZE", True, (35, 35, 35)), (x, 35))
        self.screen.blit(font.render("Set the dimensions before editing the level.", True, (65, 65, 65)), (x, 75))

        self.screen.blit(font.render("Width", True, (35, 35, 35)), (x, 145))
        self.edit_width_minus = pygame.Rect(x, 175, 38, 34)
        self.edit_width_plus = pygame.Rect(x + 150, 175, 38, 34)
        self.edit_width_value = pygame.Rect(x + 48, 175, 94, 34)
        self.draw_button(self.edit_width_minus, "-")
        self.draw_button(self.edit_width_plus, "+")
        pygame.draw.rect(self.screen, (245, 245, 245), self.edit_width_value, border_radius=5)
        self.screen.blit(font.render(str(self.edit_setup_width), True, (35, 35, 35)),
                         font.render(str(self.edit_setup_width), True, (35, 35, 35)).get_rect(center=self.edit_width_value.center))

        self.screen.blit(font.render("Height", True, (35, 35, 35)), (x, 235))
        self.edit_height_minus = pygame.Rect(x, 265, 38, 34)
        self.edit_height_plus = pygame.Rect(x + 150, 265, 38, 34)
        self.edit_height_value = pygame.Rect(x + 48, 265, 94, 34)
        self.draw_button(self.edit_height_minus, "-")
        self.draw_button(self.edit_height_plus, "+")
        pygame.draw.rect(self.screen, (245, 245, 245), self.edit_height_value, border_radius=5)
        value_surface = font.render(str(self.edit_setup_height), True, (35, 35, 35))
        self.screen.blit(value_surface, value_surface.get_rect(center=self.edit_height_value.center))

        self.apply_board_size_rect = pygame.Rect(x, 335, 188, 40)
        self.draw_button(self.apply_board_size_rect, "START EDITING", (35, 130, 75))
        self.setup_back_rect = pygame.Rect(x, 390, 188, 34)
        self.draw_button(self.setup_back_rect, "BACK TO MENU")

    def apply_board_dimensions(self):
        # Preserve a loaded level when the dimensions have not changed.
        dimensions_changed = (
            self.board.width != self.edit_setup_width
            or self.board.height != self.edit_setup_height
        )
        self.board.width = self.edit_setup_width
        self.board.height = self.edit_setup_height
        if dimensions_changed:
            # A different size starts a fresh level so objects cannot be left outside it.
            self.board.blocks.clear()
            self.board.walls.clear()
            if hasattr(self.board, "containers"):
                self.board.containers.clear()
            if hasattr(self.board, "playable_cells"):
                self.board.playable_cells = {
                    (x, y) for y in range(self.board.height)
                    for x in range(self.board.width)
                }

        # Recalculate the display dimensions and cell size for the new board.
        if hasattr(self.renderer, "resize_for_board"):
            self.renderer.resize_for_board()
        else:
            info = pygame.display.Info()
            available_w = int(info.current_w * 0.90) - 2 * self.renderer.margin - self.renderer.sidebar_width
            available_h = int(info.current_h * 0.85) - 2 * self.renderer.margin
            self.renderer.cell_size = max(18, min(65, available_w // self.board.width,
                                                  available_h // self.board.height))
            self.renderer.width = self.board.width * self.renderer.cell_size + 2 * self.renderer.margin + self.renderer.sidebar_width
            self.renderer.height = max(795, self.board.height * self.renderer.cell_size + 2 * self.renderer.margin)
            self.renderer.screen = pygame.display.set_mode((self.renderer.width, self.renderer.height))
        self.screen = self.renderer.screen
        self.panel_x = self.renderer.panel_x
        self.screen_mode = "edit"

    def draw_editor_ui(self):
        font = pygame.font.SysFont("Arial", 16, bold=True)
        small_font = pygame.font.SysFont("Arial", 14)

        panel = pygame.Rect(
            self.panel_x,
            10,
            self.renderer.width - self.panel_x - 20,
            self.renderer.height - 20
        )

        pygame.draw.rect(
            self.screen,
            (215, 215, 215),
            panel,
            border_radius=10
        )

        def heading(text, y):
            surface = font.render(text, True, (35, 35, 35))
            self.screen.blit(surface, (self.panel_x + 10, y))

        heading("SHAPE DESIGNER", 10)

        # Level file controls
        self.save_button_rect = pygame.Rect(self.panel_x + 155, 10, 43, 25)
        self.load_button_rect = pygame.Rect(self.panel_x + 202, 10, 41, 25)
        self.draw_button(self.save_button_rect, "SAVE")
        self.draw_button(self.load_button_rect, "LOAD")

        # Editing mode buttons
        mode_buttons = [
            ("select", "SELECT", 55),
            ("wall", "WALL", 45),
            ("board", "BOARD", 58),
            ("container", "SAND", 50)
        ]

        button_x = self.panel_x + 10

        for mode, label, width in mode_buttons:
            rect = pygame.Rect(button_x, 48, width, 28)

            color = (
                (35, 130, 75)
                if self.mode == mode
                else (75, 75, 75)
            )

            self.draw_button(rect, label, color)
            button_x += width + 5

        # Shape grid
        grid_x = self.panel_x + 20
        grid_y = 85
        cell = self.cell_size

        for y in range(self.shape_size):
            for x in range(self.shape_size):
                rect = pygame.Rect(
                    grid_x + x * cell,
                    grid_y + y * cell,
                    cell - 2,
                    cell - 2
                )

                color = (
                    tuple(self.color)
                    if self.shape_grid[y][x]
                    else (245, 245, 245)
                )

                pygame.draw.rect(
                    self.screen, color, rect, border_radius=3
                )

                pygame.draw.rect(
                    self.screen, (100, 100, 100), rect, 1,
                    border_radius=3
                )

        # Clear shape button
        self.draw_button(
            pygame.Rect(self.panel_x + 15, 225, 200, 32),
            "Clear Shape"
        )

        heading("COLOUR PALETTE", 275)

        # Preset colour buttons
        for i, color in enumerate(self.palette):
            x = self.panel_x + 15 + (i % 4) * 48
            y = 310 + (i // 4) * 42

            rect = pygame.Rect(x, y, 36, 30)

            pygame.draw.rect(
                self.screen, color, rect, border_radius=5
            )

            if tuple(self.color) == color:
                pygame.draw.rect(
                    self.screen, (20, 20, 20), rect, 3,
                    border_radius=5
                )

        heading("CUSTOM RGB", 400)

        # RGB sliders
        slider_x = self.panel_x + 45
        slider_width = 155

        for i, (name, color) in enumerate([
            ("R", (220, 60, 60)),
            ("G", (60, 180, 60)),
            ("B", (60, 100, 220))
        ]):
            y = 445 + i * 48

            value = self.color[i]

            self.screen.blit(
                small_font.render(name, True, (30, 30, 30)),
                (self.panel_x + 15, y - 7)
            )

            pygame.draw.line(
                self.screen,
                (130, 130, 130),
                (slider_x, y),
                (slider_x + slider_width, y),
                5
            )

            knob_x = slider_x + int(
                value / 255 * slider_width
            )

            pygame.draw.circle(
                self.screen, color, (knob_x, y), 9
            )

            self.screen.blit(
                small_font.render(str(value), True, (30, 30, 30)),
                (slider_x + slider_width + 8, y - 8)
            )

        # Colour preview
        pygame.draw.rect(
            self.screen,
            tuple(self.color),
            (self.panel_x + 15, 600, 200, 35),
            border_radius=5
        )


        # Block preview - positioned relative to window height
        preview_heading_y = self.renderer.height - 135
        preview_y = self.renderer.height - 105
        preview_cell = 12

        heading("BLOCK PREVIEW", preview_heading_y)

        shape = self.get_shape()

        if shape:
            min_x = min(x for x, y in shape)
            min_y = min(y for x, y in shape)

            for x, y in shape:
                px = self.panel_x + 70 + (x - min_x) * preview_cell
                py = preview_y + (y - min_y) * preview_cell

                rect = pygame.Rect(
                    px, py, preview_cell - 1, preview_cell - 1
                )

                pygame.draw.rect(
                    self.screen,
                    tuple(self.color),
                    rect,
                    border_radius=2
                )

                pygame.draw.rect(
                    self.screen,
                    (35, 35, 35),
                    rect,
                    1,
                    border_radius=2
                )

        # Create button - always near the bottom
        self.create_button_rect = pygame.Rect(
            self.panel_x + 15,
            self.renderer.height - 48,
            200,
            36
        )

        self.draw_button(
            self.create_button_rect,
            "CREATE BLOCK",
            (35, 130, 75)
        )


    def refresh_after_load(self):
        self.selected_block = None
        self.selected_container = None
        self.dragging_block = False
        self.dragging_container = False
        self.drawing_container = False
        self.container_cells.clear()
        self.renderer.resize_for_board()
        self.screen = self.renderer.screen
        self.panel_x = self.renderer.panel_x

    def handle_editor_event(self, event):

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_s and event.mod & pygame.KMOD_CTRL:
                save_level_dialog(self.board)
                return
            if event.key == pygame.K_o and event.mod & pygame.KMOD_CTRL:
                if load_level_dialog(self.board):
                    self.refresh_after_load()
                return

        if event.type == pygame.MOUSEBUTTONDOWN:

            mx, my = event.pos

            # Level file controls
            if event.button == 1:
                if self.save_button_rect.collidepoint(event.pos):
                    save_level_dialog(self.board)
                    return
                if self.load_button_rect.collidepoint(event.pos):
                    if load_level_dialog(self.board):
                        self.refresh_after_load()
                    return

            # Editing mode selection
            if event.button == 1:
                mode_buttons = [
                    ("select", 55),
                    ("wall", 45),
                    ("board", 58),
                    ("container", 50)
                ]

                button_x = self.panel_x + 10

                for mode, width in mode_buttons:
                    rect = pygame.Rect(button_x, 48, width, 28)

                    if rect.collidepoint(event.pos):
                        self.mode = mode
                        return

                    button_x += width + 5

            # Shape grid
            grid_x = self.panel_x + 20
            grid_y = 85

            if (
                event.button == 1
                and grid_x <= mx < grid_x + 5 * self.cell_size
                and grid_y <= my < grid_y + 5 * self.cell_size
            ):
                x = (mx - grid_x) // self.cell_size
                y = (my - grid_y) // self.cell_size

                self.shape_grid[y][x] = not self.shape_grid[y][x]
                return

            # Clear shape
            if (
                event.button == 1
                and self.panel_x + 15 <= mx <= self.panel_x + 215
                and 225 <= my <= 257
            ):
                self.shape_grid = [
                    [False] * 5 for _ in range(5)
                ]
                return

            # Palette
            if event.button == 1:
                for i, color in enumerate(self.palette):
                    x = self.panel_x + 15 + (i % 4) * 48
                    y = 310 + (i // 4) * 42

                    if pygame.Rect(x, y, 36, 30).collidepoint(event.pos):
                        self.color = list(color)
                        return

            # RGB slider interaction
            if event.button == 1:
                slider_x = self.panel_x + 45

                for i in range(3):
                    y = 445 + i * 48

                    if abs(my - y) <= 12 and slider_x - 5 <= mx <= slider_x + 160:
                        self.dragging_slider = i
                        self.update_slider(mx)
                        return

            # Create block
            if (
                    event.button == 1
                    and self.create_button_rect.collidepoint(event.pos)
            ):
                self.create_block()
                return

            # Board interaction
            if event.button == 1:
                x, y = self.screen_to_grid(event.pos)

                if not (0 <= x < self.board.width and
                        0 <= y < self.board.height):
                    return

                # Blocks can be selected and moved in every editing mode.
                # A click on a block takes priority over the mode's empty-cell tool.
                block = self.get_block_at(x, y)
                if block:
                    self.selected_block = block
                    self.dragging_block = True
                    self.drag_offset = (
                        x - block.x,
                        y - block.y
                    )
                    return

                if self.mode == "wall":
                    if (x, y) in self.board.walls:
                        self.board.remove_wall(x, y)
                    else:
                        self.board.add_wall(x, y)
                    return

                if self.mode == "board":
                    self.board.toggle_cell(x, y)
                    return

                if self.mode == "container":
                    container = self.get_container_at(x, y)
                    if container:
                        self.selected_container = container
                        self.dragging_container = True
                        self.container_drag_offset = (
                            x - container.x,
                            y - container.y
                        )
                    elif self.can_place_container_cell(x, y):
                        self.drawing_container = True
                        self.container_cells = {(x, y)}
                        self.container_last_cell = (x, y)
                    return


            elif event.button == 3 and self.mode in ("select", "container"):
                x, y = self.screen_to_grid(event.pos)

                if self.mode == "container":
                    container = self.get_container_at(x, y)

                    if container:
                        self.board.remove_container(container)

                        if container == self.selected_container:
                            self.selected_container = None

                else:
                    block = self.get_block_at(x, y)

                    if block:
                        self.board.blocks.remove(block)

                        if block == self.selected_block:
                            self.selected_block = None


        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                self.dragging_block = False
                self.dragging_slider = None
                self.dragging_container = False
                if self.drawing_container:
                    self.create_container_from_cells()
                self.drawing_container = False
                self.container_last_cell = None

        elif event.type == pygame.MOUSEMOTION:

            if self.dragging_slider is not None:
                self.update_slider(event.pos[0])
                return

            if self.drawing_container:
                x, y = self.screen_to_grid(event.pos)
                last_x, last_y = self.container_last_cell

                dx = x - last_x
                dy = y - last_y
                steps = max(abs(dx), abs(dy), 1)

                for step in range(1, steps + 1):
                    cell_x = round(last_x + dx * step / steps)
                    cell_y = round(last_y + dy * step / steps)
                    if self.can_place_container_cell(cell_x, cell_y):
                        self.container_cells.add((cell_x, cell_y))

                self.container_last_cell = (x, y)
                return

            if self.dragging_container and self.selected_container:
                x, y = self.screen_to_grid(event.pos)
                target_x = x - self.container_drag_offset[0]
                target_y = y - self.container_drag_offset[1]

                if self.board.can_place_container(
                    self.selected_container, target_x, target_y
                ):
                    self.selected_container.move_to(target_x, target_y)
                return

            if self.dragging_block and self.selected_block:
                x, y = self.screen_to_grid(event.pos)

                target_x = x - self.drag_offset[0]
                target_y = y - self.drag_offset[1]

                block = self.selected_block

                # Move horizontally one cell at a time
                while block.x != target_x:
                    step = 1 if target_x > block.x else -1
                    next_x = block.x + step

                    if self.board.can_place(block, next_x, block.y):
                        block.move_to(next_x, block.y)
                    else:
                        break

                # Move vertically one cell at a time
                while block.y != target_y:
                    step = 1 if target_y > block.y else -1
                    next_y = block.y + step

                    if self.board.can_place(block, block.x, next_y):
                        block.move_to(block.x, next_y)
                    else:
                        break

    def update_slider(self, mouse_x):
        slider_x = self.panel_x + 45
        slider_width = 155

        value = int(
            (mouse_x - slider_x) / slider_width * 255
        )

        self.color[self.dragging_slider] = max(
            0, min(255, value)
        )


    # ------------------------------------------------------------------
    # Main menu and solver interface
    # ------------------------------------------------------------------

    def draw_panel_background(self):
        panel = pygame.Rect(
            self.panel_x, 10,
            self.renderer.width - self.panel_x - 20,
            self.renderer.height - 20
        )
        pygame.draw.rect(self.screen, (215, 215, 215), panel, border_radius=10)

    def draw_home_ui(self):
        self.draw_panel_background()
        title_font = pygame.font.SysFont("Arial", 24, bold=True)
        subtitle_font = pygame.font.SysFont("Arial", 14)
        title = title_font.render("PUZZLE MENU", True, (35, 35, 35))
        self.screen.blit(title, (self.panel_x + 18, 35))
        subtitle = subtitle_font.render("Choose an action", True, (75, 75, 75))
        self.screen.blit(subtitle, (self.panel_x + 18, 70))

        x = self.panel_x + 18
        width = max(185, self.renderer.width - self.panel_x - 66)
        self.home_buttons = {}
        for label, y in (("LOAD", 125), ("SAVE", 185), ("EDIT", 245), ("SOLVE", 305)):
            rect = pygame.Rect(x, y, width, 42)
            self.home_buttons[label.lower()] = rect
            color = (35, 130, 75) if label == "SOLVE" else (65, 65, 65)
            self.draw_button(rect, label, color)

    def draw_solve_ui(self):
        self.draw_panel_background()
        font = pygame.font.SysFont("Arial", 19, bold=True)
        small = pygame.font.SysFont("Arial", 15)
        panel_right = self.renderer.width - 25

        panel_width = panel_right - self.panel_x

        controls_width = min(320, max(240, panel_width * 0.34))
        result_gap = 25

        button_width = int(controls_width - 36)

        def write(text, x, y, color=(35, 35, 35), use_font=small):
            surface = use_font.render(str(text), True, color)
            self.screen.blit(surface, (x, y))

        x = self.panel_x + 18
        controls_x = x
        result_x = x + controls_width + result_gap
        result_width = panel_right - result_x - 18
        write("SOLVE PUZZLE", x, 20, use_font=font)
        write("STEP 1 — SELECT TARGET" if self.solve_stage == "target"
              else "STEP 2 — SELECT DESTINATION", x, 62, (35, 100, 55), font)
        write("Click the block you want to move." if self.solve_stage == "target"
              else "Click the destination anchor cell.", x, 92)
        write(f"Target: {self.solve_target.block_id if self.solve_target else 'not selected'}", x, 125)
        write(f"Destination: {self.solve_destination if self.solve_destination else 'not selected'}", x, 150)

        self.find_route_rect = pygame.Rect(x, 190, button_width, 36)
        self.draw_button(self.find_route_rect,
                         "SEARCHING..." if self.solver_running else "FIND ROUTE",
                         (120, 120, 120) if self.solver_running else
                         ((35, 130, 75) if self.solve_target and self.solve_destination else (120, 120, 120)))
        self.find_route_rect_active = bool(self.solve_target and self.solve_destination) and not self.solver_running

        self.execute_route_rect = pygame.Rect(x, 235, button_width, 36)
        self.draw_button(self.execute_route_rect, "EXECUTE ROUTE",
                         (55, 100, 160) if self.solution and not self.executing else (120, 120, 120))
        self.execute_route_rect_active = bool(self.solution) and not self.executing

        self.cancel_solve_rect = pygame.Rect(x, 280, button_width, 34)
        self.draw_button(self.cancel_solve_rect,
                         "CANCEL SEARCH" if self.solver_running else "CLEAR / RESET",
                         (150, 85, 45) if self.solver_running else (85, 85, 85))

        self.remove_blocks_rect = pygame.Rect(x, 322, button_width, 34)
        self.draw_button(self.remove_blocks_rect,
                         "DONE REMOVING" if self.solve_remove_mode else "REMOVE BLOCKS",
                         (150, 85, 45) if self.solve_remove_mode else (85, 85, 85))

        self.block_rules_rect = pygame.Rect(x, 364, button_width, 34)
        self.draw_button(self.block_rules_rect,
                         "DONE SETTING RULES" if self.solve_rule_mode else "BLOCK RULES",
                         (55, 100, 150) if self.solve_rule_mode else (85, 85, 85))

        sub_width = max(150, (button_width - 10) // 2)
        self.freeze_rule_rect = pygame.Rect(x, 406, sub_width, 34)
        self.return_rule_rect = pygame.Rect(x + sub_width + 10, 406, sub_width, 34)
        self.draw_button(self.freeze_rule_rect, "FREEZE BLOCK",
                         (45, 115, 165) if self.solve_rule_mode == "freeze" else (100, 100, 100))
        self.draw_button(self.return_rule_rect, "RETURN TO START",
                         (165, 115, 45) if self.solve_rule_mode == "return" else (100, 100, 100))

        write(f"Frozen blocks: {len(self.frozen_block_ids)}", x, 450)
        write(f"Must return: {len(self.return_block_positions)}", x + 180, 450)
        write("Select a rule, then click blocks on the board." if self.solve_rule_mode
              else "Block rules remain active for this solve session.", x, 472,
              (65, 85, 105))

        # Results occupy their own column and start near the top instead of
        # leaving a large unused area above them.
        write("RESULT", result_x, 62, use_font=font)
        msg_color = (35, 100, 55) if self.solution else (65, 65, 65)
        message_lines = self.solve_message.splitlines() or [""]
        for i, line in enumerate(message_lines[:3]):
            write(line[:140], result_x, 92 + i * 20, msg_color)

        stats_y = 165
        if self.solver_stats:
            stats = self.solver_stats
            stat_lines = [
                f"Algorithm: {stats.get('algorithm', 'A*').upper()}",
                f"Explored: {stats.get('explored', 0):,}    Discovered: {stats.get('discovered', 0):,}",
                f"Frontier: {stats.get('frontier', 0):,}    Speed: {stats.get('states_per_second', 0):,.0f}/sec",
                f"Elapsed: {stats.get('elapsed', 0):.2f}s    Target distance: {stats.get('target_distance', 0)}",
                f"Path blockers: {stats.get('path_blockers', 0)}    Dependency pressure: {stats.get('dependency_pressure', 0)}",
            ]
            for i, line in enumerate(stat_lines):
                write(line, result_x, stats_y + i * 20)
            stats_y += len(stat_lines) * 20 + 8

        # The route preview is clipped and scrollable so long solutions never
        # push controls off-screen or disappear below the window.
        self.route_view_rect = pygame.Rect(
            result_x,
            stats_y,
            result_width,
            max(40, self.renderer.height - stats_y - 72))
        pygame.draw.rect(self.screen, (205, 205, 205), self.route_view_rect, border_radius=5)
        old_clip = self.screen.get_clip()
        self.screen.set_clip(self.route_view_rect)
        route_lines = []
        if self.solution is not None:
            route_lines.append(f"Route preview — {len(self.solution)} moves")
            route_lines.extend(
                f"{i + 1}. Block {bid}: {old} -> {new}"
                for i, (bid, old, new) in enumerate(self.solution)
            )
        elif self.solver_running:
            route_lines.append("Searching for a route...")
        else:
            route_lines.append("No route preview yet.")
        line_height = 21
        max_scroll = max(0, len(route_lines) * line_height - self.route_view_rect.height)
        self.solve_scroll = max(0, min(self.solve_scroll, max_scroll))
        for i, line in enumerate(route_lines):
            write(line, result_x + 10, stats_y + 8 + i * line_height - self.solve_scroll)
        self.screen.set_clip(old_clip)
        self.back_button_rect = pygame.Rect(x, self.renderer.height - 48, button_width, 32)
        self.draw_button(self.back_button_rect, "BACK TO MENU")

        # Visual markers for block rules.
        for block in self.board.blocks:
            if block.block_id in self.frozen_block_ids:
                color = (35, 105, 190)
                width = 4
            elif block.block_id in self.return_block_positions:
                color = (205, 125, 30)
                width = 4
                start_x, start_y = self.return_block_positions[block.block_id]
                for ox, oy in block.shape:
                    goal_rect = pygame.Rect(
                        self.renderer.margin + (start_x + ox) * self.renderer.cell_size + 5,
                        self.renderer.margin + (start_y + oy) * self.renderer.cell_size + 5,
                        self.renderer.cell_size - 10, self.renderer.cell_size - 10)
                    pygame.draw.rect(self.screen, (205, 125, 30), goal_rect, 2, border_radius=5)
            else:
                continue
            for cx, cy in block.get_cells():
                rect = pygame.Rect(self.renderer.margin + cx * self.renderer.cell_size + 2,
                                   self.renderer.margin + cy * self.renderer.cell_size + 2,
                                   self.renderer.cell_size - 4, self.renderer.cell_size - 4)
                pygame.draw.rect(self.screen, color, rect, width, border_radius=7)

        if self.solve_target is not None:
            for cell_x, cell_y in self.solve_target.get_cells():
                rect = pygame.Rect(self.renderer.margin + cell_x * self.renderer.cell_size + 2,
                                   self.renderer.margin + cell_y * self.renderer.cell_size + 2,
                                   self.renderer.cell_size - 4, self.renderer.cell_size - 4)
                pygame.draw.rect(self.screen, (20, 20, 20), rect, 3, border_radius=8)

        if self.solve_target is not None and self.solve_destination is not None:
            dx, dy = self.solve_destination
            for ox, oy in self.solve_target.shape:
                rect = pygame.Rect(self.renderer.margin + (dx + ox) * self.renderer.cell_size + 4,
                                   self.renderer.margin + (dy + oy) * self.renderer.cell_size + 4,
                                   self.renderer.cell_size - 8, self.renderer.cell_size - 8)
                pygame.draw.rect(self.screen, (35, 150, 75), rect, 3, border_radius=6)

        if self.solve_stage == "destination" and self.solve_target is not None:
            gx, gy = self.screen_to_grid(pygame.mouse.get_pos())
            if 0 <= gx < self.board.width and 0 <= gy < self.board.height:
                for ox, oy in self.solve_target.shape:
                    px, py = gx + ox, gy + oy
                    if 0 <= px < self.board.width and 0 <= py < self.board.height:
                        rect = pygame.Rect(self.renderer.margin + px * self.renderer.cell_size + 5,
                                           self.renderer.margin + py * self.renderer.cell_size + 5,
                                           self.renderer.cell_size - 10, self.renderer.cell_size - 10)
                        pygame.draw.rect(self.screen, (35, 130, 75), rect, 2, border_radius=5)

    def draw_ui(self):
        self.screen = self.renderer.screen
        if self.screen_mode == "home":
            self.draw_home_ui()
        elif self.screen_mode == "edit_setup":
            self.draw_edit_setup_ui()
        elif self.screen_mode == "edit":
            self.draw_editor_ui()
            self.back_button_rect = pygame.Rect(
                self.panel_x + 15, self.renderer.height - 90, 200, 30
            )
            self.draw_button(self.back_button_rect, "BACK TO MENU")
        elif self.screen_mode == "solve":
            self.draw_solve_ui()

    def reset_solution(self):
        self.solution = None
        self.solve_message = "Click the block you want to move."
        self.solve_target = None
        self.solve_stage = "target"
        self.solve_destination = None
        self.executing = False
        self.execution_index = 0
        self.solve_remove_mode = False
        self.solve_rule_mode = None
        self.frozen_block_ids.clear()
        self.return_block_positions.clear()
        self.solve_scroll = 0
        self.solver_stats = None

    def calculate_route(self):
        if self.solver_running:
            return
        if self.solve_target is None:
            self.solve_message = "Select a target block first."
            return
        if self.solve_destination is None:
            self.solve_message = "Click a destination cell first."
            return

        self.solver_running = True
        self.solver_started_at = time.monotonic()
        self.solver_cancel_event = threading.Event()
        self.solver_stats = {
            "algorithm": "astar", "explored": 0, "discovered": 1,
            "frontier": 1, "elapsed": 0.0, "states_per_second": 0.0
        }
        with self.solver_progress_lock:
            self.solver_progress_latest = None
        self.solution = None
        self.solve_scroll = 0
        self.solve_message = "Searching without a fixed state limit..."
        target = self.solve_target
        destination = self.solve_destination
        cancel_event = self.solver_cancel_event
        frozen_ids_snapshot = set(self.frozen_block_ids)
        return_positions_snapshot = dict(self.return_block_positions)

        def worker():
            try:
                solver = Solver(self.board)

                def report_progress(stats):
                    # Replace the previous snapshot instead of queueing every
                    # update. The UI only needs the newest statistics.
                    with self.solver_progress_lock:
                        self.solver_progress_latest = stats

                result = solver.solve_detailed(
                    target, destination,
                    max_states=None,
                    algorithm="astar",
                    cancel_event=cancel_event,
                    progress_callback=report_progress,
                    frozen_block_ids=frozen_ids_snapshot,
                    return_positions=return_positions_snapshot
                )
                self.solver_result_queue.put(("done", result))
            except Exception as error:
                self.solver_result_queue.put(("error", str(error)))

        threading.Thread(target=worker, daemon=True, name="PuzzleSolver").start()

    def poll_solver(self):
        if not self.solver_running:
            return

        completed = None
        while True:
            try:
                message_type, payload = self.solver_result_queue.get_nowait()
            except queue.Empty:
                break
            if message_type in ("done", "error"):
                completed = (message_type, payload)

        with self.solver_progress_lock:
            latest_progress = self.solver_progress_latest
        if latest_progress is not None:
            self.solver_stats = dict(latest_progress)

        if completed is None:
            elapsed = time.monotonic() - self.solver_started_at
            if self.solver_stats is not None:
                self.solver_stats["elapsed"] = elapsed
            stats = self.solver_stats or {}
            self.solve_message = (
                f"Searching... {elapsed:.1f}s\n"
                f"Explored: {stats.get('explored', 0):,}"
            )
            return

        message_type, payload = completed
        self.solver_running = False
        self.solver_cancel_event = None

        if message_type == "error":
            self.solution = None
            self.solve_message = f"Solver error: {payload}"
            return

        result = payload
        self.solver_stats = result["stats"]
        status = result["status"]
        self.solution = result["moves"] if status == "solved" else None

        if status == "solved":
            self.solve_message = (
                "Route found. Board unchanged."
                if self.solution else "Block is already at destination."
            )
        elif status == "no_solution":
            self.solve_message = "No route exists. Search exhausted."
        elif status == "limit_reached":
            self.solve_message = "Search limit reached. No conclusion yet."
        elif status == "cancelled":
            self.solve_message = "Search cancelled by user."

    def start_execution(self):
        if not self.solution or self.executing:
            return
        self.executing = True
        self.execution_index = 0
        self.execution_next_time = pygame.time.get_ticks()
        self.solve_message = "Executing route..."

    def update(self):
        self.poll_solver()
        if not self.executing:
            return
        now = pygame.time.get_ticks()
        if now < self.execution_next_time:
            return
        if self.execution_index >= len(self.solution):
            self.executing = False
            self.solve_message = "Route executed successfully."
            self.solution = None
            return

        block_id, old_position, new_position = self.solution[self.execution_index]
        block = next((b for b in self.board.blocks if b.block_id == block_id), None)
        if block is None or (block.x, block.y) != old_position:
            self.executing = False
            self.solve_message = "Execution stopped: board no longer matches route."
            return

        block.move_to(*new_position)
        self.execution_index += 1
        self.execution_next_time = now + 180

    def handle_solve_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.screen_mode = "home"
            self.executing = False
            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        if self.back_button_rect.collidepoint(event.pos):
            if not self.solver_running:
                self.screen_mode = "home"
                self.executing = False
            return
        if self.solver_running:
            if self.cancel_solve_rect.collidepoint(event.pos):
                if self.solver_cancel_event is not None:
                    self.solver_cancel_event.set()
                    self.solve_message = "Cancelling search..."
            return
        if self.find_route_rect.collidepoint(event.pos):
            if self.find_route_rect_active:
                self.calculate_route()
            return
        if self.execute_route_rect.collidepoint(event.pos):
            if self.execute_route_rect_active:
                self.start_execution()
            return
        if self.cancel_solve_rect.collidepoint(event.pos):
            self.reset_solution()
            return
        if self.remove_blocks_rect.collidepoint(event.pos):
            self.solve_remove_mode = not self.solve_remove_mode
            if self.solve_remove_mode:
                self.solve_rule_mode = None
            self.solve_message = (
                "Click blocks to remove them. Select DONE REMOVING when finished."
                if self.solve_remove_mode
                else "Block removal finished. Select a target block."
            )
            if self.solve_remove_mode:
                self.solve_target = None
                self.solve_destination = None
                self.solution = None
                self.solve_stage = "target"
            return

        # Block-rule controls: select a rule, then click one or more blocks.
        if self.block_rules_rect.collidepoint(event.pos):
            self.solve_remove_mode = False
            self.solve_rule_mode = None if self.solve_rule_mode else "freeze"
            self.solve_message = "Choose FREEZE BLOCK or RETURN TO START." if self.solve_rule_mode else "Block-rule selection closed."
            return
        if self.freeze_rule_rect.collidepoint(event.pos):
            self.solve_rule_mode = None if self.solve_rule_mode == "freeze" else "freeze"
            self.solve_message = "Click blocks to freeze/unfreeze them." if self.solve_rule_mode else "Freeze selection finished."
            return
        if self.return_rule_rect.collidepoint(event.pos):
            self.solve_rule_mode = None if self.solve_rule_mode == "return" else "return"
            self.solve_message = "Click blocks that must return to their original positions." if self.solve_rule_mode else "Return-to-start selection finished."
            return

        # In removal mode, clicking a block removes it from the puzzle.
        if self.solve_remove_mode:
            gx, gy = self.screen_to_grid(event.pos)
            block = self.get_block_at(gx, gy)
            if block is not None:
                self.board.blocks.remove(block)
                self.frozen_block_ids.discard(block.block_id)
                self.return_block_positions.pop(block.block_id, None)
                if block is self.solve_target:
                    self.solve_target = None
                self.solve_destination = None
                self.solution = None
                self.solve_stage = "target"
                self.solve_message = f"Block {block.block_id} removed. Click another block or finish removing."
            return

        if self.solve_rule_mode:
            gx, gy = self.screen_to_grid(event.pos)
            block = self.get_block_at(gx, gy)
            if block is None:
                self.solve_message = "Click directly on a block to apply the selected rule."
                return
            block_id = block.block_id
            if self.solve_rule_mode == "freeze":
                if block_id in self.frozen_block_ids:
                    self.frozen_block_ids.remove(block_id)
                    self.solve_message = f"Block {block_id} is no longer frozen."
                else:
                    self.frozen_block_ids.add(block_id)
                    self.return_block_positions.pop(block_id, None)
                    self.solve_message = f"Block {block_id} is frozen in place."
            else:
                if block_id in self.return_block_positions:
                    self.return_block_positions.pop(block_id)
                    self.solve_message = f"Block {block_id} no longer has a return rule."
                else:
                    self.return_block_positions[block_id] = (block.x, block.y)
                    self.frozen_block_ids.discard(block_id)
                    self.solve_message = f"Block {block_id} must finish at ({block.x}, {block.y})."
            self.solution = None
            self.solve_destination = None
            self.solve_stage = "target"
            return

        # The board is the input: first click chooses a block, second chooses
        # the destination anchor (the block's top-left cell).
        gx, gy = self.screen_to_grid(event.pos)
        if not (0 <= gx < self.board.width and 0 <= gy < self.board.height):
            return

        if self.solve_stage == "target":
            block = self.get_block_at(gx, gy)
            if block is not None:
                if block.block_id in self.frozen_block_ids:
                    self.solve_message = f"Block {block.block_id} is frozen. Choose another target."
                    return
                self.solve_target = block
                self.solve_destination = None
                self.solution = None
                self.solve_stage = "destination"
                self.solve_message = f"Block {block.block_id} selected. Click its destination."
            else:
                self.solve_message = "Click directly on a block."
            return

        if self.solve_stage == "destination":
            self.solve_destination = (gx, gy)
            self.solution = None
            self.solve_message = f"Destination selected: ({gx}, {gy}). Find the route."

    def handle_event(self, event):
        if event.type == pygame.VIDEORESIZE:
            self.renderer.resize_for_board()
            self.screen = self.renderer.screen
            self.panel_x = self.renderer.panel_x
            return
        if event.type == pygame.MOUSEWHEEL and self.screen_mode == "solve":
            if hasattr(self, "route_view_rect") and self.route_view_rect.collidepoint(pygame.mouse.get_pos()):
                self.solve_scroll = max(0, self.solve_scroll - event.y * 60)
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.screen_mode in ("edit", "edit_setup", "solve"):
                if not self.solver_running:
                    self.screen_mode = "home"
                    self.executing = False
                return

        if self.screen_mode == "home":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for action, rect in self.home_buttons.items():
                    if rect.collidepoint(event.pos):
                        if action == "load":
                            if load_level_dialog(self.board):
                                self.refresh_after_load()
                        elif action == "save":
                            save_level_dialog(self.board)
                        elif action == "edit":
                            self.edit_setup_width = self.board.width
                            self.edit_setup_height = self.board.height
                            self.screen_mode = "edit_setup"
                        elif action == "solve":
                            self.reset_solution()
                            self.screen_mode = "solve"
                        return

                # Allow moving blocks directly on the main screen, without
                # entering Edit mode. The same one-cell movement rules apply.
                gx, gy = self.screen_to_grid(event.pos)
                block = self.get_block_at(gx, gy)
                if block is not None:
                    self.home_dragging_block = True
                    self.home_drag_block = block
                    self.home_drag_offset = (gx - block.x, gy - block.y)
                    return

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.home_dragging_block = False
                self.home_drag_block = None

            elif event.type == pygame.MOUSEMOTION and self.home_dragging_block and self.home_drag_block:
                gx, gy = self.screen_to_grid(event.pos)
                target_x = gx - self.home_drag_offset[0]
                target_y = gy - self.home_drag_offset[1]
                block = self.home_drag_block

                while block.x != target_x:
                    step = 1 if target_x > block.x else -1
                    next_x = block.x + step
                    if self.board.can_place(block, next_x, block.y):
                        block.move_to(next_x, block.y)
                    else:
                        break

                while block.y != target_y:
                    step = 1 if target_y > block.y else -1
                    next_y = block.y + step
                    if self.board.can_place(block, block.x, next_y):
                        block.move_to(block.x, next_y)
                    else:
                        break
            return

        if self.screen_mode == "solve":
            self.handle_solve_event(event)
            return

        if self.screen_mode == "edit_setup":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.edit_width_minus.collidepoint(event.pos):
                    self.edit_setup_width = max(2, self.edit_setup_width - 1)
                elif self.edit_width_plus.collidepoint(event.pos):
                    self.edit_setup_width = min(30, self.edit_setup_width + 1)
                elif self.edit_height_minus.collidepoint(event.pos):
                    self.edit_setup_height = max(2, self.edit_setup_height - 1)
                elif self.edit_height_plus.collidepoint(event.pos):
                    self.edit_setup_height = min(30, self.edit_setup_height + 1)
                elif self.apply_board_size_rect.collidepoint(event.pos):
                    self.apply_board_dimensions()
                elif self.setup_back_rect.collidepoint(event.pos):
                    self.screen_mode = "home"
            return

        if self.screen_mode == "edit":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.back_button_rect.collidepoint(event.pos):
                    self.screen_mode = "home"
                    return
            self.handle_editor_event(event)

