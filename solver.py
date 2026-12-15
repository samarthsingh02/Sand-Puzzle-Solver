"""Search engine for the Sand Puzzle Solver.

Supports BFS (reference algorithm) and A* (default). The board is never
modified by this class. Every move is one cell in one orthogonal direction.
"""

from collections import deque
from heapq import heappop, heappush
from itertools import count
from threading import Event
from time import monotonic


class Solver:
    DIRECTIONS = ((0, -1), (0, 1), (-1, 0), (1, 0))

    def __init__(self, board):
        self.board = board
        self.blocks = list(board.blocks)
        self.block_ids = [b.block_id for b in self.blocks]
        self.shapes = [tuple(b.shape) for b in self.blocks]

        # Encode each board cell as one bit. This makes collision checks
        # substantially cheaper than repeatedly building sets of coordinates.
        self.fixed_mask = 0
        fixed_cells = set(board.walls)
        for container in board.containers:
            fixed_cells.update(container.get_cells())

        for y in range(board.height):
            for x in range(board.width):
                if (x, y) not in board.playable_cells:
                    fixed_cells.add((x, y))

        for x, y in fixed_cells:
            if 0 <= x < board.width and 0 <= y < board.height:
                self.fixed_mask |= 1 << (y * board.width + x)

        self.position_masks = []
        self.valid_positions = []
        self._build_position_masks()

    def _build_position_masks(self):
        width, height = self.board.width, self.board.height
        for shape in self.shapes:
            masks = {}
            for y in range(height):
                for x in range(width):
                    mask = 0
                    valid = True
                    for dx, dy in shape:
                        cx, cy = x + dx, y + dy
                        if not (0 <= cx < width and 0 <= cy < height):
                            valid = False
                            break
                        if (cx, cy) not in self.board.playable_cells:
                            valid = False
                            break
                        bit = 1 << (cy * width + cx)
                        if self.fixed_mask & bit:
                            valid = False
                            break
                        mask |= bit
                    if valid:
                        masks[(x, y)] = mask
            self.position_masks.append(masks)
            self.valid_positions.append(set(masks))

    def _target_index(self, target_block):
        if isinstance(target_block, int):
            return next((i for i, b in enumerate(self.blocks)
                         if b.block_id == target_block), None)
        return next((i for i, b in enumerate(self.blocks)
                     if b is target_block), None)

    def _valid_move(self, state, block_index, new_position, occupied_mask):
        mask = self.position_masks[block_index].get(new_position)
        if mask is None:
            return False
        own_mask = self.position_masks[block_index][state[block_index]]
        other_occupied = occupied_mask ^ own_mask
        return (mask & other_occupied) == 0

    def _heuristic(self, state, target_index, destination):
        # Admissible lower bound: the target must move at least its Manhattan
        # distance. Other blocks may need to move too, but are not charged here.
        x, y = state[target_index]
        dx, dy = destination
        return abs(x - dx) + abs(y - dy)

    def solve(self, target_block, destination, max_states=200000,
              algorithm="astar", cancel_event=None, progress_callback=None):
        """Compatibility method: return a move list, or None if not solved."""
        result = self.solve_detailed(
            target_block, destination, max_states=max_states,
            algorithm=algorithm, cancel_event=cancel_event,
            progress_callback=progress_callback
        )
        return result["moves"] if result["status"] == "solved" else None

    def solve_detailed(self, target_block, destination, max_states=200000,
                       algorithm="astar", cancel_event=None,
                       progress_callback=None, progress_interval=1000):
        """Return a detailed result with status, route and search statistics.

        Status is one of: solved, no_solution, limit_reached, cancelled.
        max_states=None disables the state cap.
        """
        algorithm = algorithm.lower()
        if algorithm not in ("astar", "bfs"):
            raise ValueError("algorithm must be 'astar' or 'bfs'.")
        if max_states is not None and max_states < 1:
            raise ValueError("max_states must be positive or None.")

        target_index = self._target_index(target_block)
        if target_index is None:
            raise ValueError("Target block was not found.")
        destination = tuple(destination)
        if destination not in self.valid_positions[target_index]:
            raise ValueError("The target block cannot fit at that destination.")

        start_state = tuple((b.x, b.y) for b in self.blocks)
        started = monotonic()
        stats = {"algorithm": algorithm, "explored": 0, "discovered": 1,
                 "frontier": 1, "elapsed": 0.0, "states_per_second": 0.0}

        def finish(status, moves=None):
            elapsed = monotonic() - started
            stats["elapsed"] = elapsed
            stats["states_per_second"] = stats["explored"] / max(elapsed, 1e-9)
            stats["frontier"] = frontier_size()
            if progress_callback:
                progress_callback(dict(stats))
            return {"status": status, "moves": moves, "stats": dict(stats)}

        if start_state[target_index] == destination:
            return finish("solved", [])

        # Each state is a tuple of block anchors. Occupancy masks are derived
        # from that tuple and cached only for the currently expanded state.
        parents = {start_state: None}
        g_score = {start_state: 0}
        serial = count()

        if algorithm == "bfs":
            frontier = deque([start_state])
            frontier_size = lambda: len(frontier)
            pop_state = lambda: frontier.popleft()
            push_state = lambda state, priority: frontier.append(state)
        else:
            frontier = []
            heappush(frontier, (self._heuristic(start_state, target_index, destination),
                                0, next(serial), start_state))
            frontier_size = lambda: len(frontier)

            def pop_state():
                while frontier:
                    _, queued_cost, _, queued_state = heappop(frontier)
                    if queued_cost == g_score.get(queued_state):
                        return queued_state
                return None

            push_state = lambda state, priority: heappush(
                frontier, (priority, g_score[state], next(serial), state))

        goal_state = None
        while frontier:
            if cancel_event is not None and cancel_event.is_set():
                return finish("cancelled")

            state = pop_state()
            if state is None:  # All remaining heap entries were stale.
                break
            current_cost = g_score[state]
            stats["explored"] += 1

            if state[target_index] == destination:
                goal_state = state
                break

            occupied_mask = 0
            for i, position in enumerate(state):
                occupied_mask |= self.position_masks[i][position]

            for block_index, (x, y) in enumerate(state):
                for dx, dy in self.DIRECTIONS:
                    new_position = (x + dx, y + dy)
                    if not self._valid_move(state, block_index, new_position,
                                            occupied_mask):
                        continue

                    next_state_list = list(state)
                    next_state_list[block_index] = new_position
                    next_state = tuple(next_state_list)
                    tentative_cost = current_cost + 1

                    if tentative_cost >= g_score.get(next_state, float("inf")):
                        continue

                    move = (self.block_ids[block_index], (x, y), new_position)
                    g_score[next_state] = tentative_cost
                    parents[next_state] = (state, move)
                    heuristic = (self._heuristic(next_state, target_index, destination)
                                 if algorithm == "astar" else 0)
                    push_state(next_state, tentative_cost + heuristic)

            stats["discovered"] = len(g_score)
            stats["frontier"] = frontier_size()

            if max_states is not None and len(g_score) >= max_states:
                return finish("limit_reached")

            if progress_callback and stats["explored"] % progress_interval == 0:
                elapsed = monotonic() - started
                stats["elapsed"] = elapsed
                stats["states_per_second"] = stats["explored"] / max(elapsed, 1e-9)
                progress_callback(dict(stats))

        if goal_state is None:
            return finish("no_solution")

        moves = []
        current = goal_state
        while parents[current] is not None:
            previous, move = parents[current]
            moves.append(move)
            current = previous
        moves.reverse()
        return finish("solved", moves)
