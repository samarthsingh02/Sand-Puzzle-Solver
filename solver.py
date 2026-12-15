
from collections import deque


class Solver:
    DIRECTIONS = [
        (0, -1),  # Up
        (0, 1),   # Down
        (-1, 0),  # Left
        (1, 0)    # Right
    ]

    def __init__(self, board):
        self.board = board

        self.blocks = list(board.blocks)

        # Fixed obstacles: walls, containers and removed board cells.
        self.fixed_cells = set(board.walls)

        for container in board.containers:
            self.fixed_cells.update(container.get_cells())

        all_cells = {
            (x, y)
            for y in range(board.height)
            for x in range(board.width)
        }

        self.fixed_cells.update(
            all_cells - board.playable_cells
        )

        # Store each block's shape as an immutable set.
        self.shapes = [
            frozenset(block.shape)
            for block in self.blocks
        ]

        # Precompute every possible valid anchor position for each block.
        self.valid_positions = []

        for shape in self.shapes:
            positions = set()

            for y in range(board.height):
                for x in range(board.width):
                    cells = {
                        (x + dx, y + dy)
                        for dx, dy in shape
                    }

                    if cells.isdisjoint(self.fixed_cells):
                        if cells.issubset(board.playable_cells):
                            positions.add((x, y))

            self.valid_positions.append(positions)

    def get_cells(self, block_index, position):
        x, y = position

        return {
            (x + dx, y + dy)
            for dx, dy in self.shapes[block_index]
        }

    def is_valid_move(self, state, block_index, new_position):
        if new_position not in self.valid_positions[block_index]:
            return False

        moving_cells = self.get_cells(
            block_index, new_position
        )

        # Check collision against every other block.
        for i, position in enumerate(state):
            if i == block_index:
                continue

            other_cells = self.get_cells(i, position)

            if not moving_cells.isdisjoint(other_cells):
                return False

        return True

    def solve(self, target_block, destination, max_states=200000):
        """
        Find a sequence of single-cell block movements.

        target_block:
            A Block object or its block_id.

        destination:
            Target anchor coordinate (x, y).

        Returns:
            A list of moves, or None if no solution is found
            within the search limit.
        """

        # Identify the target block.
        if isinstance(target_block, int):
            target_index = next(
                (
                    i for i, block in enumerate(self.blocks)
                    if block.block_id == target_block
                ),
                None
            )
        else:
            target_index = next(
                (
                    i for i, block in enumerate(self.blocks)
                    if block is target_block
                ),
                None
            )

        if target_index is None:
            raise ValueError("Target block was not found.")

        destination = tuple(destination)

        if destination not in self.valid_positions[target_index]:
            raise ValueError(
                "The target block cannot fit at that destination."
            )

        # Initial arrangement: anchor position of every block.
        start_state = tuple(
            (block.x, block.y)
            for block in self.blocks
        )

        if start_state[target_index] == destination:
            return []

        # BFS setup.
        queue = deque([start_state])

        visited = {start_state}

        # Stores the previous state and the move that reached it.
        parents = {
            start_state: None
        }

        goal_state = None

        while queue:
            state = queue.popleft()

            # Check whether the target has reached its destination.
            if state[target_index] == destination:
                goal_state = state
                break

            # Try moving each block in four directions.
            for block_index, position in enumerate(state):
                x, y = position

                for dx, dy in self.DIRECTIONS:
                    new_position = (x + dx, y + dy)

                    if not self.is_valid_move(
                        state,
                        block_index,
                        new_position
                    ):
                        continue

                    new_state = list(state)
                    new_state[block_index] = new_position
                    new_state = tuple(new_state)

                    if new_state in visited:
                        continue

                    visited.add(new_state)

                    move = (
                        self.blocks[block_index].block_id,
                        position,
                        new_position
                    )

                    parents[new_state] = (state, move)

                    queue.append(new_state)

                    if len(visited) >= max_states:
                        return None

        if goal_state is None:
            return None

        # Reconstruct the movement sequence.
        moves = []
        current = goal_state

        while parents[current] is not None:
            previous_state, move = parents[current]

            moves.append(move)
            current = previous_state

        moves.reverse()

        return moves
