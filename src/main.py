
import pygame

from board import Board
from blocks import Block, SHAPES
from renderer import Renderer
from editor import Editor


def main():
    board = Board(width=7, height=11)

    board.add_block(
        Block(1, "green", SHAPES["square"], (0, 0))
    )

    renderer = Renderer(board)
    editor = Editor(board, renderer)

    editor.set_placing_shape(SHAPES["L_shape"], "blue")

    clock = pygame.time.Clock()
    running = True

    while running:
        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            editor.handle_event(event)

        renderer.draw()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
