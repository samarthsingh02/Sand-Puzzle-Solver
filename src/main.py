
import pygame

from board import Board
from renderer import Renderer
from editor import Editor


def main():
    board = Board(width=7, height=11)
    board.toggle_cell(0, 0)
    board.toggle_cell(0, 1)
    board.toggle_cell(6, 10)

    board.add_wall(3, 4)
    board.add_wall(3, 5)

    renderer = Renderer(board)
    editor = Editor(board, renderer)

    clock = pygame.time.Clock()
    running = True

    while running:
        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                running = False

            editor.handle_event(event)

        renderer.draw()
        editor.draw_ui()

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()