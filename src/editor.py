
import pygame


class Editor:
    def __init__(self, board, renderer):
        self.board = board
        self.renderer = renderer

        self.selected_block = None
        self.dragging = False
        self.drag_offset = (0, 0)

        self.placing_shape = None
        self.placing_color = "green"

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

    def handle_event(self, event):

        if event.type == pygame.MOUSEBUTTONDOWN:

            x, y = self.screen_to_grid(event.pos)

            if event.button == 1:

                block = self.get_block_at(x, y)

                if block:
                    self.selected_block = block
                    self.dragging = True

                    self.drag_offset = (
                        x - block.x,
                        y - block.y
                    )

                elif self.placing_shape and self.board.is_inside(x, y):

                    from blocks import Block

                    block = Block(
                        len(self.board.blocks) + 1,
                        self.placing_color,
                        self.placing_shape,
                        (x, y)
                    )

                    self.board.add_block(block)

            elif event.button == 3:

                block = self.get_block_at(x, y)

                if block:
                    self.board.blocks.remove(block)

                    if block == self.selected_block:
                        self.selected_block = None

        elif event.type == pygame.MOUSEBUTTONUP:

            if event.button == 1:
                self.dragging = False

        elif event.type == pygame.MOUSEMOTION:

            if self.dragging and self.selected_block:

                x, y = self.screen_to_grid(event.pos)

                new_x = x - self.drag_offset[0]
                new_y = y - self.drag_offset[1]

                if self.board.can_place(
                    self.selected_block,
                    new_x,
                    new_y
                ):
                    self.selected_block.move_to(new_x, new_y)

    def set_placing_shape(self, shape, color="green"):
        self.placing_shape = shape
        self.placing_color = color
