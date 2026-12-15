import pygame

from board import Board
from renderer import Renderer
from editor import Editor


def main():
    board = Board(width=7, height=11)

    renderer = Renderer(board)
    editor = Editor(board, renderer)

    clock = pygame.time.Clock()
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                editor.handle_event(event)

        # Advances a calculated route when the user chooses Execute.
        editor.update()

        renderer.draw()
        editor.draw_ui()

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
