
import pygame

from board import Board
from blocks import Block, SHAPES
from renderer import Renderer


def main():
    board = Board(width=7, height=11)

    board.add_block(
        Block(1, "green", SHAPES["square"], (0, 0))
    )

    board.add_block(
        Block(2, "blue", SHAPES["L_shape"], (2, 2))
    )

    board.add_block(
        Block(3, "red", SHAPES["horizontal"], (4, 5))
    )

    board.add_wall(5, 8)
    board.add_wall(5, 9)

    renderer = Renderer(board)

    clock = pygame.time.Clock()
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        renderer.draw()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
