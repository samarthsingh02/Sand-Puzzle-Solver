
import pygame
import ctypes
import sys


class Renderer:
    def __init__(self, board, cell_size=65):
        pygame.init()
        self.board = board
        self.margin = 40
        self.sidebar_width = 420
        self.cell_size = cell_size
        self.background = (235, 235, 235)
        self.grid_color = (190, 190, 190)
        self.wall_color = (65, 65, 65)
        self.colors = {
            "green": (35, 180, 85), "blue": (40, 110, 220),
            "red": (220, 65, 75), "yellow": (240, 190, 35),
            "purple": (145, 75, 205), "pink": (220, 90, 180)
        }

        info = pygame.display.Info()
        initial_w = min(1280, max(900, info.current_w - 120))
        initial_h = min(900, max(650, info.current_h - 120))
        self.screen = pygame.display.set_mode((initial_w, initial_h), pygame.RESIZABLE)
        pygame.display.set_caption("Sand Puzzle Solver")

        # Maximize the normal Windows window while retaining its title bar.
        if sys.platform.startswith("win"):
            try:
                hwnd = pygame.display.get_wm_info().get("window")
                if hwnd:
                    ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
                    pygame.event.pump()
                    self.screen = pygame.display.get_surface()
            except Exception:
                pass
        self.resize_for_board()

    def resize_for_board(self):
        self.screen = pygame.display.get_surface() or self.screen
        self.width, self.height = self.screen.get_size()
        self.sidebar_width = max(400, int(self.width * 0.36))
        available_w = max(160, self.width - self.sidebar_width - 3 * self.margin)
        available_h = max(160, self.height - 2 * self.margin)
        self.cell_size = max(16, min(92, available_w // self.board.width,
                                     available_h // self.board.height))
        self.panel_x = self.margin + self.board.width * self.cell_size + 20

    def draw_grid(self):
        for x in range(self.board.width + 1):
            px = self.margin + x * self.cell_size

            pygame.draw.line(
                self.screen,
                self.grid_color,
                (px, self.margin),
                (px, self.margin + self.board.height * self.cell_size)
            )

        for y in range(self.board.height + 1):
            py = self.margin + y * self.cell_size

            pygame.draw.line(
                self.screen,
                self.grid_color,
                (self.margin, py),
                (self.margin + self.board.width * self.cell_size, py)
            )

    def draw_walls(self):
        for x, y in self.board.walls:
            rect = pygame.Rect(
                self.margin + x * self.cell_size,
                self.margin + y * self.cell_size,
                self.cell_size,
                self.cell_size
            )

            pygame.draw.rect(
                self.screen,
                self.wall_color,
                rect
            )

    def draw_blocks(self):
        border_color = (45, 45, 45)
        border_width = 3

        for block in self.board.blocks:
            if isinstance(block.color, (tuple, list)):
                color = tuple(block.color)
            else:
                color = self.colors.get(
                    block.color,
                    (120, 120, 120)
                )

            cells = set(block.get_cells())

            # Draw filled cells
            for x, y in cells:
                rect = pygame.Rect(
                    self.margin + x * self.cell_size + 2,
                    self.margin + y * self.cell_size + 2,
                    self.cell_size - 4,
                    self.cell_size - 4
                )

                pygame.draw.rect(
                    self.screen,
                    color,
                    rect,
                    border_radius=8
                )

            # Draw only the outer boundary of the block
            for x, y in cells:
                left = self.margin + x * self.cell_size + 2
                top = self.margin + y * self.cell_size + 2
                right = left + self.cell_size - 4
                bottom = top + self.cell_size - 4

                # Top edge
                if (x, y - 1) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (left, top), (right, top), border_width
                    )

                # Bottom edge
                if (x, y + 1) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (left, bottom), (right, bottom), border_width
                    )

                # Left edge
                if (x - 1, y) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (left, top), (left, bottom), border_width
                    )

                # Right edge
                if (x + 1, y) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (right, top), (right, bottom), border_width
                    )

    def draw(self):
        self.screen.fill(self.background)

        self.draw_grid()
        self.draw_walls()
        self.draw_blocks()
