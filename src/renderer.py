
import pygame
import random


class Renderer:
    def __init__(self, board, cell_size=65):
        pygame.init()

        self.board = board
        self.margin = 40
        self.sidebar_width = 280

        # Get monitor dimensions
        display_info = pygame.display.Info()
        screen_width = display_info.current_w
        screen_height = display_info.current_h

        # Available space for the board
        available_width = (
                int(screen_width * 0.90)
                - 2 * self.margin
                - self.sidebar_width
        )

        available_height = (
                int(screen_height * 0.85)
                - 2 * self.margin
        )

        # Automatically scale cells to fit the board
        self.cell_size = max(
            18,
            min(
                cell_size,
                available_width // board.width,
                available_height // board.height
            )
        )

        # Calculate window dimensions
        self.width = (
                board.width * self.cell_size
                + 2 * self.margin
                + self.sidebar_width
        )

        # Keep enough vertical space for the editor controls
        self.height = max(
            795,
            board.height * self.cell_size + 2 * self.margin
        )

        self.background = (235, 235, 235)
        self.grid_color = (190, 190, 190)
        self.wall_color = (65, 65, 65)

        self.colors = {
            "green": (35, 180, 85),
            "blue": (40, 110, 220),
            "red": (220, 65, 75),
            "yellow": (240, 190, 35),
            "purple": (145, 75, 205),
            "pink": (220, 90, 180)
        }

        self.screen = pygame.display.set_mode(
            (self.width, self.height)
        )

        pygame.display.set_caption("Sand Puzzle Solver")

    def draw_grid(self):
        cell_size = self.cell_size
        margin = self.margin
        playable = self.board.playable_cells

        for x, y in playable:
            rect = pygame.Rect(
                margin + x * cell_size,
                margin + y * cell_size,
                cell_size,
                cell_size
            )
            pygame.draw.rect(self.screen, (248, 248, 248), rect)
            pygame.draw.rect(self.screen, self.grid_color, rect, 1)

        # Strong outline wherever the playable board meets a removed cell
        # or the outside edge of the board.
        boundary_color = (105, 105, 105)
        boundary_width = 3

        for x, y in playable:
            left = margin + x * cell_size
            top = margin + y * cell_size
            right = left + cell_size
            bottom = top + cell_size

            if (x, y - 1) not in playable:
                pygame.draw.line(
                    self.screen, boundary_color,
                    (left, top), (right, top), boundary_width
                )
            if (x, y + 1) not in playable:
                pygame.draw.line(
                    self.screen, boundary_color,
                    (left, bottom), (right, bottom), boundary_width
                )
            if (x - 1, y) not in playable:
                pygame.draw.line(
                    self.screen, boundary_color,
                    (left, top), (left, bottom), boundary_width
                )
            if (x + 1, y) not in playable:
                pygame.draw.line(
                    self.screen, boundary_color,
                    (right, top), (right, bottom), boundary_width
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

            pygame.draw.rect(
                self.screen,
                (35, 35, 35),
                rect,
                2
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
        self.draw_containers()

    def draw_containers(self):
        border_color = (35, 35, 35)
        border_width = 3

        for container in self.board.containers:
            cells = container.get_cells()

            # Fill all cells belonging to this container.
            for x, y in cells:
                rect = pygame.Rect(
                    self.margin + x * self.cell_size + 3,
                    self.margin + y * self.cell_size + 3,
                    self.cell_size - 6,
                    self.cell_size - 6
                )
                pygame.draw.rect(
                    self.screen, container.color,
                    rect, border_radius=5
                )

                # Stable grain texture; use a local RNG so drawing does not
                # alter random state elsewhere in the program.
                rng = random.Random(
                    container.container_id * 1000 + y * self.board.width + x
                )
                for _ in range(max(5, self.cell_size // 2)):
                    gx = rng.randint(rect.left + 2, rect.right - 2)
                    gy = rng.randint(rect.top + 2, rect.bottom - 2)
                    pygame.draw.circle(
                        self.screen, (35, 35, 35), (gx, gy), 1
                    )

            # Draw only the outside boundary of the complete shape.
            for x, y in cells:
                left = self.margin + x * self.cell_size + 3
                top = self.margin + y * self.cell_size + 3
                right = left + self.cell_size - 6
                bottom = top + self.cell_size - 6

                if (x, y - 1) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (left, top), (right, top), border_width
                    )
                if (x, y + 1) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (left, bottom), (right, bottom), border_width
                    )
                if (x - 1, y) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (left, top), (left, bottom), border_width
                    )
                if (x + 1, y) not in cells:
                    pygame.draw.line(
                        self.screen, border_color,
                        (right, top), (right, bottom), border_width
                    )
