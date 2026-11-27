"""A keyboard-controlled territory game using only Python's standard library."""

import tkinter as tk
from collections import deque
from dataclasses import dataclass
from random import Random
from time import monotonic


COLS, ROWS = 48, 28
TARGET = 75
PLAYABLE_CELLS = (COLS - 2) * (ROWS - 2)
START = (COLS // 2, 0)
ARROWS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}
GHOST_COLORS = ("#ff779d", "#74e1fc", "#d1a5ff")


@dataclass
class Ghost:
    position: tuple[int, int]
    dx: int
    dy: int


class Game:
    def __init__(self, random=None):
        random = Random() if random is None else random
        self.claimed = {
            (x, y)
            for y in range(ROWS)
            for x in range(COLS)
            if x in (0, COLS - 1) or y in (0, ROWS - 1)
        }
        self.border_size = len(self.claimed)
        self.trail = set()
        self.player = START
        self.anchor = START
        self.lives = 3
        self.result = ""
        positions = random.sample(
            [(x, y) for y in range(5, ROWS - 2) for x in range(2, COLS - 2)], 3
        )
        self.ghosts = [
            Ghost(position, random.choice((-1, 1)), random.choice((-1, 1)))
            for position in positions
        ]

    @property
    def percent(self):
        return 100 * (len(self.claimed) - self.border_size) // PLAYABLE_CELLS

    def move_player(self, direction):
        dx, dy = direction
        x, y = self.player
        destination = (x + dx, y + dy)
        if not (0 <= destination[0] < COLS and 0 <= destination[1] < ROWS):
            return

        self.player = destination
        if destination in self.trail or any(ghost.position == destination for ghost in self.ghosts):
            self.lose_life()
        elif destination in self.claimed:
            if destination == self.anchor and len(self.trail) == 1:
                self.trail.clear()
            self.anchor = destination
            if self.trail:
                self.close_trail()
        else:
            self.trail.add(destination)

    def close_trail(self):
        self.claimed.update(self.trail)
        self.trail.clear()
        # A region stays open if a ghost can reach it without crossing a wall.
        reachable = {ghost.position for ghost in self.ghosts}
        queue = deque(reachable)
        while queue:
            x, y = queue.popleft()
            for dx, dy in ARROWS.values():
                neighbor = (x + dx, y + dy)
                if neighbor not in self.claimed and neighbor not in reachable:
                    reachable.add(neighbor)
                    queue.append(neighbor)

        self.claimed.update(
            (x, y) for y in range(1, ROWS - 1) for x in range(1, COLS - 1)
            if (x, y) not in reachable
        )
        if self.percent >= TARGET:
            self.result = "BANEN ER KLARET"

    def move_ghosts(self):
        for ghost in self.ghosts:
            x, y = ghost.position
            if (x + ghost.dx, y) in self.claimed:
                ghost.dx *= -1
            if (x, y + ghost.dy) in self.claimed:
                ghost.dy *= -1

            horizontal = (x + ghost.dx, y)
            vertical = (x, y + ghost.dy)
            diagonal = (x + ghost.dx, y + ghost.dy)
            can_move_x = horizontal not in self.claimed
            can_move_y = vertical not in self.claimed

            if can_move_x and can_move_y and diagonal not in self.claimed:
                ghost.position = diagonal
            elif can_move_x:
                ghost.position = horizontal
                if can_move_y:
                    ghost.dy *= -1
            elif can_move_y:
                ghost.position = vertical

        if any(ghost.position == self.player or ghost.position in self.trail for ghost in self.ghosts):
            self.lose_life()

    def lose_life(self):
        self.lives -= 1
        self.trail.clear()
        self.player = self.anchor
        if self.lives == 0:
            self.result = "SPILLET ER SLUT"


CELL = 16
LEFT, TOP = 24, 115
FIELD_WIDTH, FIELD_HEIGHT = COLS * CELL, ROWS * CELL
WIDTH, HEIGHT = FIELD_WIDTH + 2 * LEFT, TOP + FIELD_HEIGHT + 60
BACKGROUND = "#121422"
FIELD = "#1a1d31"
GRID = "#22263c"
CLAIMED = "#384e84"
CLAIMED_EDGE = "#556da7"
TRAIL = "#fbc86b"
WHITE = "#f3f1ff"
MUTED = "#b6b9d5"
FONT = "Courier New"
TICK_MS = 50
GHOST_STEP_MS = 2 * TICK_MS
FRAME_MS = 16
FILL_MS = 240
VICTORY_FILL_MS = 700
GRADIENT_COLORS = ((39, 132, 149), (65, 86, 156), (143, 70, 138))

FILL_SWEEPS = (
    lambda cell: (cell[0], cell[1]),
    lambda cell: (cell[1], -cell[0]),
    lambda cell: (cell[0] + cell[1], cell[0]),
)

GHOST_PIXELS = ("..##...", ".####..", "#####..", "#o##o#.", "######.", ".#####.", "...###.", ".....##")


class Arcade:
    def __init__(self, root):
        self.root = root
        root.title("Zolyx Poke")
        root.resizable(False, False)
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg=BACKGROUND, highlightthickness=0)
        self.canvas.pack()
        self.gradient = self.make_gradient()
        self.fill_image = tk.PhotoImage(master=root, width=FIELD_WIDTH, height=FIELD_HEIGHT)
        self.canvas.create_image(LEFT, TOP, image=self.fill_image, anchor="nw")
        self.draw_board()
        self.trail_item = self.canvas.create_line(0, 0, 0, 0, fill=TRAIL, width=10,
                                                  joinstyle="round", state="hidden")
        self.ghost_images = [self.make_ghost_image(color) for color in GHOST_COLORS]
        self.ghost_items = [
            self.canvas.create_image(0, 0, image=image, anchor="nw", tags="ghost")
            for image in self.ghost_images
        ]
        self.player_item = self.canvas.create_polygon(0, 0, 0, 0, 0, 0, 0, 0,
                                                       fill=WHITE, outline=BACKGROUND, width=2)
        self.keys = []
        self.reset()
        root.bind("<KeyPress>", self.key_down)
        root.bind("<KeyRelease>", self.key_up)
        root.bind("<FocusOut>", self.clear_keys)
        self.tick()
        self.animate()

    def reset(self):
        self.game = Game()
        self.keys.clear()
        self.started = False
        self.paused = False
        self.pending_direction = None
        self.recovering = 0
        self.player_origin = self.game.player
        self.player_elapsed = TICK_MS
        self.trail_points = []
        self.ghost_tick = 0
        self.ghost_origins = [ghost.position for ghost in self.game.ghosts]
        self.ghost_elapsed = GHOST_STEP_MS
        self.last_frame = monotonic()
        self.fill_image.blank()
        self.fill_cells = []
        self.fill_index = 0
        self.fill_elapsed = 0
        self.fill_duration = FILL_MS
        self.sweep_index = 0
        self.displayed_percent = 0

    def key_down(self, event):
        key = event.keysym
        if key in self.keys:
            return
        self.keys.append(key)
        if key == "Escape":
            self.root.destroy()
        elif key.lower() == "r" or (key == "Return" and self.game.result and not self.fill_cells):
            self.reset()
        elif key.lower() == "p" and self.started and (not self.game.result or self.fill_cells):
            self.paused = not self.paused
        elif key in ARROWS and not self.paused:
            self.started = True
            self.pending_direction = ARROWS[key]

    def key_up(self, event):
        if event.keysym in self.keys:
            self.keys.remove(event.keysym)

    def clear_keys(self, _event):
        self.keys.clear()
        self.pending_direction = None
        if self.started and (not self.game.result or self.fill_cells):
            self.paused = True

    def tick(self):
        self.draw_motion()
        game = self.game
        if self.started and not self.paused and not game.result and not self.fill_cells:
            if self.recovering:
                self.recovering -= 1
            else:
                previous_lives = game.lives
                previous_player = game.player
                direction = self.pending_direction
                self.pending_direction = None
                if direction is None:
                    direction = next((ARROWS[key] for key in reversed(self.keys) if key in ARROWS), None)
                new_cells = set()
                if direction is not None:
                    previous_claimed = game.claimed.copy() if game.trail else game.claimed
                    game.move_player(direction)
                    new_cells = game.claimed - previous_claimed
                self.ghost_tick += 1
                if game.lives == previous_lives and not new_cells and self.ghost_tick % 2 == 0:
                    self.ghost_origins = [ghost.position for ghost in game.ghosts]
                    game.move_ghosts()
                    self.ghost_elapsed = 0 if game.lives == previous_lives else GHOST_STEP_MS
                if game.lives < previous_lives:
                    self.recovering = 13
                    self.player_origin = game.player
                    self.player_elapsed = TICK_MS
                    self.trail_points.clear()
                elif game.player != previous_player:
                    self.player_origin = previous_player
                    self.player_elapsed = 0
                    if game.trail or new_cells:
                        self.trail_points.append(self.cell_center(*previous_player))
                if new_cells:
                    self.queue_fill(new_cells)

        self.draw_frame()
        self.root.after(TICK_MS, self.tick)

    def animate(self):
        self.draw_motion()
        self.root.after(FRAME_MS, self.animate)

    def draw_motion(self):
        now = monotonic()
        elapsed = (now - self.last_frame) * 1000
        self.last_frame = now
        if not self.paused:
            # Let the player reach the endpoint before spending time on the fill.
            fill_time = max(0, elapsed - (TICK_MS - self.player_elapsed))
            self.player_elapsed = min(TICK_MS, self.player_elapsed + elapsed)
            self.ghost_elapsed = min(GHOST_STEP_MS, self.ghost_elapsed + elapsed)
            if self.fill_cells and self.player_elapsed == TICK_MS:
                self.reveal_fill(fill_time)
            progress = self.ghost_elapsed / GHOST_STEP_MS
            for item, ghost, (old_x, old_y) in zip(self.ghost_items, self.game.ghosts, self.ghost_origins):
                x, y = ghost.position
                px = LEFT + 1 + round((old_x + (x - old_x) * progress) * CELL)
                py = TOP + round((old_y + (y - old_y) * progress) * CELL)
                self.canvas.coords(item, px, py)
            self.draw_player()

    def queue_fill(self, cells):
        if self.game.percent >= TARGET:
            x, y = self.game.player

            def wave(cell):
                col, row = cell
                return ((col - x) ** 2 + (row - y) ** 2, row, col)

            order = wave
            self.fill_duration = VICTORY_FILL_MS
        else:
            order = FILL_SWEEPS[self.sweep_index]
            self.sweep_index = (self.sweep_index + 1) % len(FILL_SWEEPS)
            self.fill_duration = FILL_MS
        self.fill_cells = sorted(cells, key=order)
        self.fill_index = 0
        self.fill_elapsed = 0

    def reveal_fill(self, elapsed):
        self.fill_elapsed += elapsed
        progress = min(1, self.fill_elapsed / self.fill_duration)
        total = len(self.fill_cells)
        end = int(progress * total)
        copy = self.fill_image.tk.call
        for col, row in self.fill_cells[self.fill_index:end]:
            x, y = col * CELL, row * CELL
            copy(self.fill_image, "copy", self.gradient, "-from", x, y, x + CELL, y + CELL, "-to", x, y)
        self.fill_index = end
        visible = len(self.game.claimed) - self.game.border_size - (total - end)
        self.displayed_percent = 100 * visible // PLAYABLE_CELLS
        if end == total:
            self.fill_cells.clear()
            self.draw_frame()

    def cell_center(self, x, y):
        return LEFT + x * CELL + CELL // 2, TOP + y * CELL + CELL // 2

    def draw_player(self):
        old_x, old_y = self.cell_center(*self.player_origin)
        x, y = self.cell_center(*self.game.player)
        progress = self.player_elapsed / TICK_MS
        px = round(old_x + (x - old_x) * progress)
        py = round(old_y + (y - old_y) * progress)
        self.canvas.coords(self.player_item, px, py - 7, px + 7, py, px, py + 7, px - 7, py)

        if progress == 1 and not self.game.trail:
            self.trail_points.clear()
        if self.trail_points:
            points = [coordinate for point in self.trail_points for coordinate in point]
            self.canvas.coords(self.trail_item, *points, px, py)
            self.canvas.itemconfigure(self.trail_item, state="normal")
        else:
            self.canvas.itemconfigure(self.trail_item, state="hidden")

    def label(self, x, y, text, size, color=WHITE, anchor="w", bold=False):
        weight = "bold" if bold else "normal"
        self.canvas.create_text(x, y, text=text, fill=color, anchor=anchor,
                                font=(FONT, -size, weight), tags="frame")

    def draw_board(self):
        canvas = self.canvas
        canvas.create_rectangle(LEFT, TOP, LEFT + FIELD_WIDTH, TOP + FIELD_HEIGHT,
                                fill=CLAIMED, width=0, tags="board")
        canvas.create_rectangle(LEFT + CELL, TOP + CELL, LEFT + FIELD_WIDTH - CELL, TOP + FIELD_HEIGHT - CELL,
                                fill=FIELD, width=0, tags="board")
        for x in range(LEFT + CELL * 4, LEFT + FIELD_WIDTH - CELL, CELL * 4):
            canvas.create_line(x, TOP + CELL, x, TOP + FIELD_HEIGHT - CELL, fill=GRID, tags="board")
        for y in range(TOP + CELL * 4, TOP + FIELD_HEIGHT - CELL, CELL * 4):
            canvas.create_line(LEFT + CELL, y, LEFT + FIELD_WIDTH - CELL, y, fill=GRID, tags="board")
        canvas.tag_lower("board")

    def make_gradient(self):
        # Sample one diagonal gradient in window coordinates, even for separate captures.
        resolution = 512
        colors = []
        for start, end in zip(GRADIENT_COLORS, GRADIENT_COLORS[1:]):
            for index in range(resolution):
                colors.append(bytes(round(a + (b - a) * index / resolution) for a, b in zip(start, end)))
        colors.append(bytes(GRADIENT_COLORS[-1]))
        columns = [round((LEFT + x) * resolution / (WIDTH - 1)) for x in range(FIELD_WIDTH)]
        rows = [round((TOP + y) * resolution / (HEIGHT - 1)) for y in range(FIELD_HEIGHT)]
        pixels = b"".join(colors[x + y] for y in rows for x in columns)
        header = f"P6\n{FIELD_WIDTH} {FIELD_HEIGHT}\n255\n".encode("ascii")
        return tk.PhotoImage(master=self.root, data=header + pixels, format="PPM")

    def draw_frame(self):
        canvas, game = self.canvas, self.game
        canvas.delete("frame")
        self.label(LEFT, 32, "ZOLYX POKE", 30, bold=True)
        self.label(WIDTH - LEFT, 32, f"LIV  {'◆' * game.lives}{'◇' * (3 - game.lives)}", 21, TRAIL, "e")
        self.label(LEFT, 73, f"FELT  {self.displayed_percent:02d} %", 18, bold=True)
        self.label(WIDTH - LEFT, 73, f"MÅL  {TARGET} %", 16, MUTED, "e")
        canvas.create_rectangle(LEFT, 93, WIDTH - LEFT, 99, fill=GRID, width=0, tags="frame")
        progress_width = FIELD_WIDTH * min(self.displayed_percent, TARGET) / TARGET
        if progress_width:
            canvas.create_rectangle(LEFT, 93, LEFT + progress_width, 99, fill=TRAIL, width=0, tags="frame")

        footer = TOP + FIELD_HEIGHT + 29
        self.label(LEFT, footer, "PILETASTER  Bevæg og tegn", 15, MUTED)
        self.label(WIDTH - LEFT, footer, "P  Pause    R  Nyt spil", 15, MUTED, "e")
        if game.result and not self.fill_cells:
            self.overlay(game.result, "Tryk Enter for at spille igen")
        elif self.paused:
            self.overlay("PAUSE", "Tryk P for at fortsætte")
        elif not self.started:
            self.overlay("FYLD 75 % AF BANEN", "Luk stregen på kanten eller et udfyldt felt",
                         "Tryk på en piletast for at starte")
        elif self.recovering:
            self.label(WIDTH // 2, TOP + 34, "LIV MISTET", 19, TRAIL, "center", True)

    def make_ghost_image(self, color):
        image = tk.PhotoImage(master=self.root, width=CELL, height=CELL)
        for row, pixels in enumerate(GHOST_PIXELS):
            for col, pixel in enumerate(pixels):
                if pixel != ".":
                    x, y = 2 * col, 2 * row
                    image.put(color if pixel == "#" else BACKGROUND, to=(x, y, x + 2, y + 2))
        return image

    def overlay(self, title, text, prompt=""):
        x, y = WIDTH // 2, TOP + FIELD_HEIGHT // 2
        self.canvas.create_rectangle(x - 252, y - 69, x + 252, y + 69, fill=BACKGROUND,
                                     outline=CLAIMED_EDGE, width=2, tags="frame")
        self.label(x, y - 31, title, 28, TRAIL, "center", True)
        self.label(x, y + 5, text, 16, WHITE, "center")
        if prompt:
            self.label(x, y + 36, prompt, 15, MUTED, "center")


def main():
    root = tk.Tk()
    Arcade(root)
    root.mainloop()


if __name__ == "__main__":
    main()
