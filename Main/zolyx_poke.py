"""A keyboard-controlled territory game."""

import tkinter as tk
from collections import deque
from dataclasses import dataclass
from random import Random
from sqlite3 import Error as ScoreError
from time import monotonic
from uuid import uuid4

from PIL import Image, ImageTk

if __package__:
    from .zolyx_audio import Audio
    from .zolyx_scores import HighScores
    from .zolyx_visuals import GHOST_FRAME_MS, fill_textures, ghost_frames, spark_frames
else:
    from zolyx_audio import Audio
    from zolyx_scores import HighScores
    from zolyx_visuals import GHOST_FRAME_MS, fill_textures, ghost_frames, spark_frames


COLS, ROWS = 48, 28
TARGET = 75
CLEAR_POINTS = 1000
STARTING_LIVES = 3
MAX_START_LEVEL = 2 ** 63 - 1  # Level numbers are stored as SQLite integers.
PLAYABLE_CELLS = (COLS - 2) * (ROWS - 2)
START = (COLS // 2, 0)
ARROWS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}
GHOST_COLORS = (
    "#ff779d", "#74e1fc", "#d1a5ff", "#ffba76",
    "#8ce9a8", "#fff18c", "#c5e1ff", "#f7a4e0",
)
STARTING_GHOSTS = 3
GHOST_LIMIT = len(GHOST_COLORS)
FIRST_OBSTACLE_LEVEL = 2 * (GHOST_LIMIT - STARTING_GHOSTS)
OBSTACLE_SITES = tuple(
    (x, y) for y in range(4, ROWS - 3, 2) for x in range(4, COLS - 3, 2)
)
VICTORY = "BANEN ER KLARET"
GAME_OVER = "SPILLET ER SLUT"


@dataclass
class Ghost:
    position: tuple[int, int]
    dx: int
    dy: int


@dataclass
class Spark:
    item: int
    x: float
    y: float
    dx: float
    dy: float
    born: float
    life: float
    golden: bool


class Game:
    def __init__(self, random=None, *, level=1, lives=STARTING_LIVES):
        random = Random() if random is None else random
        self.level = level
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
        self.lives = lives
        self.result = ""
        ghost_count = min(GHOST_LIMIT, STARTING_GHOSTS + level // 2)
        obstacle_count = 0
        speed_steps = min((level - 1) // 2, (FIRST_OBSTACLE_LEVEL - 1) // 2)
        if level >= FIRST_OBSTACLE_LEVEL:
            obstacle_count = min(len(OBSTACLE_SITES), 4 + 2 * (level - FIRST_OBSTACLE_LEVEL))
            speed_steps += max(0, level - FIRST_OBSTACLE_LEVEL - 2)
        # Reduce the time between moves while keeping each cell transition playable.
        self.ghost_step_ms = 40 + 60 / (1 + 0.10 * speed_steps)
        self.obstacles = set(random.sample(OBSTACLE_SITES, obstacle_count))
        self.fillable_cells = PLAYABLE_CELLS - obstacle_count
        positions = random.sample(
            [(x, y) for y in range(5, ROWS - 2) for x in range(2, COLS - 2)
             if (x, y) not in self.obstacles],
            ghost_count,
        )
        self.ghosts = [
            Ghost(position, random.choice((-1, 1)), random.choice((-1, 1)))
            for position in positions
        ]

    @property
    def percent(self):
        return self.coverage(len(self.claimed) - self.border_size)

    def coverage(self, cells):
        return 100 * cells // self.fillable_cells

    @property
    def score(self):
        extra_percent = self.percent - TARGET
        if extra_percent < 0:
            return 0
        return CLEAR_POINTS + 10 * extra_percent ** 2

    def move_player(self, direction):
        dx, dy = direction
        x, y = self.player
        destination = (x + dx, y + dy)
        if not (0 <= destination[0] < COLS and 0 <= destination[1] < ROWS):
            return

        self.player = destination
        if (destination in self.obstacles or destination in self.trail
                or any(ghost.position == destination for ghost in self.ghosts)):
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
        walls = self.claimed | self.obstacles
        # A region stays open if a ghost can reach it without crossing a wall.
        reachable = {ghost.position for ghost in self.ghosts}
        queue = deque(reachable)
        while queue:
            x, y = queue.popleft()
            for dx, dy in ARROWS.values():
                neighbor = (x + dx, y + dy)
                if neighbor not in walls and neighbor not in reachable:
                    reachable.add(neighbor)
                    queue.append(neighbor)

        self.claimed.update(
            (x, y) for y in range(1, ROWS - 1) for x in range(1, COLS - 1)
            if (x, y) not in reachable and (x, y) not in self.obstacles
        )
        if self.percent >= TARGET and not self.result:
            self.result = VICTORY
            self.lives += 1

    def move_ghosts(self):
        walls = self.claimed | self.obstacles
        for ghost in self.ghosts:
            x, y = ghost.position
            if (x + ghost.dx, y) in walls:
                ghost.dx *= -1
            if (x, y + ghost.dy) in walls:
                ghost.dy *= -1

            horizontal = (x + ghost.dx, y)
            vertical = (x, y + ghost.dy)
            diagonal = (x + ghost.dx, y + ghost.dy)
            can_move_x = horizontal not in walls
            can_move_y = vertical not in walls

            if can_move_x and can_move_y and diagonal not in walls:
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
            self.result = GAME_OVER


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
FRAME_MS = 16
FILL_MS = 360
VICTORY_FILL_MS = 4500

FILL_SWEEPS = (
    lambda cell: (cell[0], cell[1]),
    lambda cell: (cell[1], -cell[0]),
    lambda cell: (cell[0] + cell[1], cell[0]),
)

def format_points(points):
    return f"{points:,}".replace(",", ".")


class Arcade:
    def __init__(self, root):
        self.root = root
        self.audio = Audio(FILL_MS, VICTORY_FILL_MS)
        self.audio_muted = False
        self.score_store = HighScores()
        self.highscores = []
        self.score_message = ""
        root.bind("<Destroy>", self.close_audio)
        root.title("Zolyx Poke")
        root.resizable(False, False)
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg=BACKGROUND, highlightthickness=0)
        self.canvas.pack()
        self.audio_button = tk.Button(
            self.canvas, text="LYD TIL [M]", command=self.toggle_audio,
            font=(FONT, -13, "bold"), width=12, takefocus=False, cursor="hand2",
            bg=FIELD, fg=WHITE, activebackground=CLAIMED, activeforeground=WHITE,
            relief="flat", borderwidth=0, highlightthickness=0,
        )
        self.canvas.create_window(WIDTH * 3 // 4, 73, window=self.audio_button)
        self.fill_textures = fill_textures(FIELD_WIDTH, FIELD_HEIGHT, CELL)
        self.fill_pixels = Image.new("RGBA", (FIELD_WIDTH, FIELD_HEIGHT))
        self.fill_image = ImageTk.PhotoImage(self.fill_pixels, master=root)
        self.fill_layer = self.canvas.create_image(LEFT, TOP, image=self.fill_image, anchor="nw")
        self.spark_images = {
            golden: [ImageTk.PhotoImage(frame, master=root) for frame in spark_frames(golden)]
            for golden in (False, True)
        }
        self.spark_random = Random()
        self.draw_board()
        self.trail_item = self.canvas.create_line(0, 0, 0, 0, fill=TRAIL, width=10,
                                                  joinstyle="round", state="hidden")
        self.ghost_images = [
            {direction: [ImageTk.PhotoImage(frame, master=root) for frame in frames]
             for direction, frames in ghost_frames(color).items()}
            for color in GHOST_COLORS
        ]
        self.ghost_items = [
            self.canvas.create_image(0, 0, image=images[1][0], tags="ghost")
            for images in self.ghost_images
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
        self.run_id = uuid4().hex
        self.total_score = 0
        self.initials = ""
        self.initials_input = None
        self.start_level_input = ""
        self.show_highscores = False
        self.load_level(1, STARTING_LIVES)

    def load_level(self, level, lives):
        self.audio.reset()
        self.game = Game(level=level, lives=lives)
        self.keys.clear()
        self.started = False
        self.paused = False
        self.pending_direction = None
        self.recovering = 0
        self.player_origin = self.game.player
        self.player_elapsed = TICK_MS
        self.trail_points = []
        self.ghost_origins = [ghost.position for ghost in self.game.ghosts]
        self.ghost_elapsed = 0
        self.ghost_animation_ms = 0
        self.last_frame = monotonic()
        self.fill_pixels.paste((0, 0, 0, 0), (0, 0, FIELD_WIDTH, FIELD_HEIGHT))
        self.fill_image.paste(self.fill_pixels)
        self.canvas.delete("fill_spark")
        self.sparks = []
        self.spark_emissions = deque()
        self.fill_cells = []
        self.fill_bands = (0, 0, 0, 0)
        self.fill_elapsed = None
        self.fill_duration = FILL_MS
        self.fill_is_victory = False
        self.sweep_index = 0
        self.displayed_percent = 0
        for index, item in enumerate(self.ghost_items):
            self.canvas.itemconfigure(item, state="normal" if index < len(self.game.ghosts) else "hidden")
        self.draw_obstacles()

    @property
    def active(self):
        return (self.started and not self.paused and not self.show_highscores
                and not self.game.result and not self.fill_cells)

    def toggle_highscores(self, key):
        self.show_highscores = not self.show_highscores
        self.keys[:] = [key]
        self.pending_direction = None
        self.audio.pause(self.paused or self.show_highscores)
        if self.show_highscores:
            try:
                self.highscores = self.score_store.read()
            except (OSError, ScoreError):
                self.score_message = "Highscorelisten kunne ikke læses."
        self.draw_frame()

    def record_score(self):
        self.total_score += self.game.score
        try:
            self.highscores = self.score_store.record(
                self.run_id, self.total_score, self.game.level, self.initials,
            )
            if not self.initials and any(entry.run_id == self.run_id for entry in self.highscores):
                self.initials_input = ""
            self.score_message = ""
        except (OSError, ScoreError):
            self.score_message = "Highscorelisten kunne ikke gemmes."

    def enter_initials(self, event):
        if event.keysym == "BackSpace":
            self.initials_input = self.initials_input[:-1]
        elif event.keysym == "Return" and len(self.initials_input) == 3:
            try:
                self.highscores = self.score_store.record(
                    self.run_id, self.total_score, self.game.level, self.initials_input,
                )
            except (OSError, ScoreError):
                self.score_message = "Initialerne kunne ikke gemmes. Prøv Enter igen."
            else:
                self.initials = self.initials_input
                self.initials_input = None
                self.score_message = ""
        elif len(self.initials_input) < 3:
            letter = event.char.upper()
            if len(letter) == 1 and letter.isalpha():
                self.initials_input += letter
        self.draw_frame()

    def choose_start_level(self, event):
        if event.keysym in ("Return", "KP_Enter"):
            level = int(self.start_level_input or "1")
            if 1 <= level <= MAX_START_LEVEL:
                self.start_level_input = None
                if level != self.game.level:
                    self.load_level(level, STARTING_LIVES)
        elif event.keysym == "BackSpace":
            self.start_level_input = self.start_level_input[:-1]
        elif event.char.isascii() and event.char.isdigit() and len(self.start_level_input) < 20:
            self.start_level_input += event.char
        self.draw_frame()

    def toggle_audio(self):
        self.audio_muted = not self.audio_muted
        self.audio.set_muted(self.audio_muted)
        self.audio_button.configure(text="LYD FRA [M]" if self.audio_muted else "LYD TIL [M]")

    def key_down(self, event):
        key = event.keysym
        if key in self.keys:
            return
        self.keys.append(key)
        if key == "Escape":
            self.root.destroy()
        elif self.initials_input is not None and not self.fill_cells:
            self.enter_initials(event)
        elif key.lower() == "m":
            self.toggle_audio()
        elif key.lower() == "h":
            self.toggle_highscores(key)
        elif key.lower() == "r":
            self.reset()
        elif self.show_highscores:
            return
        elif self.start_level_input is not None:
            self.choose_start_level(event)
        elif key == "Return" and self.game.result and not self.fill_cells:
            if self.game.result == VICTORY:
                self.load_level(self.game.level + 1, self.game.lives)
            else:
                self.reset()
        elif key.lower() == "p" and self.started and (not self.game.result or self.fill_cells):
            self.paused = not self.paused
            self.audio.pause(self.paused)
        elif key in ARROWS and not self.paused:
            if not self.started:
                self.ghost_elapsed = 0
                self.audio.play("music")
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
            self.audio.pause(True)

    def close_audio(self, event):
        if event.widget is self.root:
            self.audio.close()

    def recover_player(self):
        self.recovering = 13
        self.player_origin = self.game.player
        self.player_elapsed = TICK_MS
        self.trail_points.clear()
        self.ghost_origins = [ghost.position for ghost in self.game.ghosts]

    def tick(self):
        self.draw_motion()
        game = self.game
        if self.active:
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
                if game.lives < previous_lives:
                    self.recover_player()
                elif game.player != previous_player:
                    self.player_origin = previous_player
                    self.player_elapsed = 0
                    if game.trail or new_cells:
                        self.trail_points.append(self.cell_center(*previous_player))
                    if game.trail:
                        self.audio.play("draw")
                if new_cells:
                    self.queue_fill(new_cells)
                    if game.result == VICTORY:
                        self.record_score()

        self.draw_frame()
        self.root.after(TICK_MS, self.tick)

    def animate(self):
        self.draw_motion()
        self.root.after(FRAME_MS, self.animate)

    def draw_motion(self):
        now = monotonic()
        elapsed = (now - self.last_frame) * 1000
        self.last_frame = now
        if not self.paused and not self.show_highscores:
            # Start the sound and fill once the player reaches the endpoint.
            self.player_elapsed = min(TICK_MS, self.player_elapsed + elapsed)
            step = self.game.ghost_step_ms
            self.ghost_elapsed += elapsed
            if self.active and not self.recovering and self.ghost_elapsed >= step:
                self.ghost_elapsed %= step
                self.ghost_origins = [ghost.position for ghost in self.game.ghosts]
                previous_lives = self.game.lives
                self.game.move_ghosts()
                if self.game.lives < previous_lives:
                    self.recover_player()
            else:
                self.ghost_elapsed = min(step, self.ghost_elapsed)
            if self.fill_cells and self.player_elapsed == TICK_MS:
                self.reveal_fill(elapsed)
            progress = self.ghost_elapsed / step
            if self.started:
                self.ghost_animation_ms += elapsed
            frame = int(self.ghost_animation_ms / GHOST_FRAME_MS)
            for index, (item, ghost, (old_x, old_y)) in enumerate(
                zip(self.ghost_items, self.game.ghosts, self.ghost_origins)
            ):
                x, y = ghost.position
                px = LEFT + CELL // 2 + round((old_x + (x - old_x) * progress) * CELL)
                py = TOP + CELL // 2 + round((old_y + (y - old_y) * progress) * CELL)
                frames = self.ghost_images[index][ghost.dx]
                self.canvas.itemconfigure(item, image=frames[(frame + index * 2) % len(frames)])
                self.canvas.coords(item, px, py)
            self.draw_player()

    def queue_fill(self, cells):
        self.fill_is_victory = self.game.percent >= TARGET
        if self.fill_is_victory:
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
        self.fill_bands = (0, 0, 0, 0)
        self.fill_elapsed = None
        self.fill_glow_ms = 480 if self.fill_is_victory else 108
        self.fill_sweep_ms = self.fill_duration - self.fill_glow_ms
        self.queue_sparks()

    def queue_sparks(self):
        total = len(self.fill_cells)
        count = min(total, 110 if self.fill_is_victory else 62)
        emissions = []
        for i in range(count):
            index = (2 * i + 1) * total // (2 * count)
            born = self.fill_sweep_ms * (index + 1) / total
            cell = self.fill_cells[index]
            emissions.append((born, cell, False))
            if self.fill_is_victory:
                emissions.append((born, cell, True))
        if self.fill_is_victory and total:
            burst_time = max(self.fill_duration * 0.72, self.fill_sweep_ms / total)
            edge = max(1, int(total * burst_time / self.fill_sweep_ms))
            front = self.fill_cells[max(0, edge - max(1, total // 14)):edge]
            for i in range(24):
                cell = self.spark_random.choice(front)
                born = min(self.fill_sweep_ms, burst_time + i * 5)
                emissions.append((born, cell, True))
        self.spark_emissions = deque(sorted(emissions))

    def draw_fill_sparks(self):
        now = self.fill_elapsed
        random = self.spark_random
        while self.spark_emissions and self.spark_emissions[0][0] <= now:
            born, cell, golden = self.spark_emissions.popleft()
            life = random.uniform(230, 415) if golden else random.uniform(70, 105)
            if now - born >= life:
                continue
            x, y = self.cell_center(*cell)
            x += random.uniform(-6, 6)
            y += random.uniform(-5, 5)
            dx = random.uniform(-0.044, 0.044)
            dy = random.uniform(-0.075, -0.024) if golden else random.uniform(-0.075, 0.025)
            item = self.canvas.create_image(x, y, tags="fill_spark")
            self.canvas.tag_raise(item, self.fill_layer)
            self.sparks.append(Spark(item, x, y, dx, dy, born, life, golden))

        active = []
        for spark in self.sparks:
            age = now - spark.born
            if age >= spark.life:
                self.canvas.delete(spark.item)
                continue
            x = spark.x + spark.dx * age
            y = spark.y + spark.dy * age
            if spark.golden:
                y += 0.00014 * age * age
            frames = self.spark_images[spark.golden]
            frame = frames[int(len(frames) * age / spark.life)]
            self.canvas.coords(spark.item, round(x), round(y))
            inside = (LEFT + 8 <= x <= LEFT + FIELD_WIDTH - 8
                      and TOP + 8 <= y <= TOP + FIELD_HEIGHT - 8)
            self.canvas.itemconfigure(spark.item, image=frame, state="normal" if inside else "hidden")
            active.append(spark)
        self.sparks = active

    def reveal_fill(self, elapsed):
        if self.fill_elapsed is None:
            self.fill_elapsed = 0
            self.audio.play("victory" if self.fill_is_victory else "fill")
            return
        self.fill_elapsed = min(self.fill_duration, self.fill_elapsed + elapsed)
        glow_ms = self.fill_glow_ms
        total = len(self.fill_cells)
        # A cell goes from a bright leading edge through two fades into the settled floor.
        bands = tuple(
            int(total * min(1, max(0, (self.fill_elapsed - wait) / self.fill_sweep_ms)))
            for wait in (glow_ms, glow_ms * 2 / 3, glow_ms / 3, 0)
        )
        if bands != self.fill_bands:
            start = 0
            for old_end, end, texture in zip(self.fill_bands, bands, self.fill_textures[self.fill_is_victory]):
                for col, row in self.fill_cells[max(start, old_end):end]:
                    x, y = col * CELL, row * CELL
                    tile = texture.crop((x, y, x + CELL, y + CELL))
                    self.fill_pixels.paste(tile, (x, y))
                start = end
            # Upload once per frame so large captures stay smooth.
            self.fill_image.paste(self.fill_pixels)
            self.fill_bands = bands
        self.draw_fill_sparks()
        visible = len(self.game.claimed) - self.game.border_size - (total - bands[-1])
        self.displayed_percent = self.game.coverage(visible)
        if self.fill_elapsed == self.fill_duration:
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

    def draw_obstacles(self):
        canvas = self.canvas
        canvas.delete("obstacle")
        for cell in self.game.obstacles:
            x, y = self.cell_center(*cell)
            canvas.create_rectangle(x - 7, y - 7, x + 7, y + 7, fill="#392436",
                                    outline="#ffae83", width=1, tags="obstacle")
            for offset in (-4, 4):
                canvas.create_line(x - 4, y + offset, x + 4, y - offset,
                                   fill="#ffae83", width=1, tags="obstacle")
        canvas.tag_lower("obstacle", self.trail_item)

    def draw_frame(self):
        canvas, game = self.canvas, self.game
        canvas.delete("frame")
        self.label(LEFT, 32, "ZOLYX POKE", 30, bold=True)
        self.label(WIDTH // 2, 32, f"BANE  {game.level}", 21, WHITE, "center", True)
        if game.lives > STARTING_LIVES:
            lives = f"◆ × {game.lives}"
        else:
            lives = "◆" * game.lives + "◇" * (STARTING_LIVES - game.lives)
        self.label(WIDTH - LEFT, 32, f"LIV  {lives}", 21, TRAIL, "e")
        self.label(LEFT, 73, f"FELT  {self.displayed_percent:02d} %", 18, bold=True)
        self.label(WIDTH // 2, 73, f"POINT  {format_points(self.total_score)}", 18, TRAIL, "center")
        self.label(WIDTH - LEFT, 73, f"MÅL  {TARGET} %", 16, MUTED, "e")
        canvas.create_rectangle(LEFT, 93, WIDTH - LEFT, 99, fill=GRID, width=0, tags="frame")
        progress_width = FIELD_WIDTH * min(self.displayed_percent, TARGET) / TARGET
        if progress_width:
            canvas.create_rectangle(LEFT, 93, LEFT + progress_width, 99, fill=TRAIL, width=0, tags="frame")

        footer = TOP + FIELD_HEIGHT + 29
        self.label(LEFT, footer, "PILETASTER  Bevæg og tegn", 15, MUTED)
        self.label(WIDTH - LEFT, footer, "P  Pause    H  Highscore    R  Nyt spil", 15, MUTED, "e")
        if self.show_highscores:
            self.draw_highscores()
        elif self.start_level_input is not None:
            number = self.start_level_input or "1"
            hint = "Skriv banenummer og tryk Enter"
            if not 1 <= int(number) <= MAX_START_LEVEL:
                hint = "Ret banenummeret med Backspace"
            self.overlay("VÆLG STARTBANE", f"BANE  {number}", hint)
        elif self.initials_input is not None and not self.fill_cells:
            slots = " ".join(self.initials_input.ljust(3, "_"))
            self.overlay("NY HIGHSCORE", slots, self.score_message or "Skriv tre initialer og tryk Enter")
        elif game.result and not self.fill_cells:
            if game.result == VICTORY:
                bonus = format_points(game.score - CLEAR_POINTS)
                points = f"+{format_points(game.score)} POINT ({format_points(CLEAR_POINTS)} + {bonus} BONUS)   +1 LIV"
                self.overlay(game.result, points, "Tryk Enter for næste bane")
            else:
                self.overlay(game.result, f"{format_points(self.total_score)} POINT I ALT",
                             "Tryk Enter for at spille igen")
        elif self.paused:
            self.overlay("PAUSE", "Tryk P for at fortsætte")
        elif not self.started:
            self.overlay("FYLD 75 % AF BANEN", "Luk stregen på kanten eller et udfyldt felt",
                         "Tryk på en piletast for at starte")
        elif self.recovering:
            self.label(WIDTH // 2, TOP + 34, "LIV MISTET", 19, TRAIL, "center", True)

    def draw_highscores(self):
        x, y = WIDTH // 2, TOP + FIELD_HEIGHT // 2
        self.canvas.create_rectangle(x - 252, y - 180, x + 252, y + 180, fill=BACKGROUND,
                                     outline=CLAIMED_EDGE, width=2, tags="frame")
        self.label(x, y - 150, "HIGHSCORE", 28, TRAIL, "center", True)
        self.label(x - 165, y - 113, "NR.", 15, MUTED)
        self.label(x - 100, y - 113, "INITIALER", 15, MUTED)
        self.label(x + 45, y - 113, "POINT", 15, MUTED, "e")
        self.label(x + 165, y - 113, "KLARET BANE", 15, MUTED, "e")
        for rank, entry in enumerate(self.highscores, 1):
            row = y - 112 + rank * 22
            self.label(x - 165, row, str(rank), 16)
            self.label(x - 100, row, entry.initials or "—", 16)
            self.label(x + 45, row, format_points(entry.points), 16, anchor="e")
            self.label(x + 165, row, str(entry.level), 16, anchor="e")
        if not self.highscores and not self.score_message:
            self.label(x, y, "Klar en bane for at sætte en score.", 16, WHITE, "center")
        if self.score_message:
            self.label(x, y + 137, self.score_message, 15, TRAIL, "center")
        self.label(x, y + 161, "Tryk H for at vende tilbage", 15, MUTED, "center")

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
