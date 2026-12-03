from array import array
import math
import os
import random
import pgzrun
import pygame
from pgzero.keyboard import keys

# Constantes del juego
FONT_COLOUR = (255, 255, 255)
WIDTH = 1550
HEIGHT = 800
CENTRE_X = WIDTH / 2
CENTRE_Y = HEIGHT / 2
CENTRE = (CENTRE_X, CENTRE_Y)
FINAL_LEVEL = 50
START_SPEED = 10
SPEED_INCREASE_PER_LEVEL = 0.05
CLICK_RADIUS = 10
PIZZA_SPAWN_GAP = 8
PIZZA_LINE_TOP = 110
RAINBOW_TIMEOUT_MS = 10_000
COLORES_PIZZA = ("pizza_roja", "pizza_verde", "pizza_azul", "pizza_morada")
os.environ["SDL_VIDEO_CENTERED"] = "1"

# Variables de estado
game_over = False
game_complete = False
current_level = 1
pizzas = []
pizzas_objetivo = []
animations = []
background = None
pizza_speed = 0
rainbow_deadline = None
movement_direction = "vertical"
volume = 0.5
audio_initialized = False
audio_sounds = {}
background_music = None
background_channel = None

# Defs
def draw():
    global pizzas, current_level, game_over, game_complete, background
    screen.clear()
    if background is None:
        background = pygame.transform.smoothscale(
            images.load("pizzeria de eliot"), (WIDTH, HEIGHT)
        )
    screen.blit(background, (0, 0))

    if game_over:
        display_message("que lento!", "Press R to restart.")
    elif game_complete:
        display_message("logreste preparar todas las pizzas!", "Press R to play again.")
    else:
        for pizza in pizzas:
            pizza.draw()
        screen.draw.text(
            f"Nivel: {current_level}  |  Velocidad: {pizza_speed:.1f} px/s  |  "
            f"Volumen: {int(volume * 100)}%",
            topleft=(20, 20),
            fontsize=28,
            color=FONT_COLOUR,
        )
        screen.draw.text(
            "Flechas arriba/abajo: volumen",
            topleft=(20, 55),
            fontsize=20,
            color=FONT_COLOUR,
        )
        if rainbow_deadline is not None:
            seconds_left = max(
                0,
                (rainbow_deadline - pygame.time.get_ticks() + 999) // 1000,
            )
            screen.draw.text(
                f"Siguiente nivel en: {seconds_left}s",
                topleft=(20, 85),
                fontsize=20,
                color=FONT_COLOUR,
            )


def update():
    global pizzas, rainbow_deadline
    initialize_audio()
    if game_over or game_complete:
        return
    if (
        rainbow_deadline is not None
        and pygame.time.get_ticks() >= rainbow_deadline
    ):
        advance_level()
    if not game_over and not game_complete and len(pizzas) == 0:
        pizzas = make_pizzas(current_level)


def create_tone(notes):
    sample_rate, _, channels = pygame.mixer.get_init()
    samples = array("h")
    for frequency, duration in notes:
        sample_count = int(sample_rate * duration)
        for index in range(sample_count):
            envelope = min(
                1,
                index / (sample_rate * 0.02),
                (sample_count - index) / (sample_rate * 0.04),
            )
            sample = int(
                math.sin(2 * math.pi * frequency * index / sample_rate)
                * envelope
                * 32767
            )
            for _ in range(channels):
                samples.append(sample)
    return pygame.mixer.Sound(buffer=samples.tobytes())


def initialize_audio():
    global audio_initialized, audio_sounds, background_music, background_channel
    if audio_initialized:
        return
    if pygame.mixer.get_init() is None:
        pygame.mixer.init()

    audio_sounds = {
        "click": create_tone([(880, 0.07)]),
        "lose": create_tone([(440, 0.18), (330, 0.22), (220, 0.35)]),
        "win": create_tone([(523, 0.16), (659, 0.16), (784, 0.16), (1047, 0.4)]),
    }
    background_music = create_tone(
        [
            (523, 0.24),
            (659, 0.24),
            (784, 0.24),
            (659, 0.24),
            (587, 0.24),
            (698, 0.24),
            (880, 0.24),
            (698, 0.24),
        ]
    )
    for sound in audio_sounds.values():
        sound.set_volume(volume)
    background_channel = background_music.play(loops=-1)
    background_channel.set_volume(volume * 0.2)
    audio_initialized = True


def play_sound(name):
    sound = audio_sounds.get(name)
    if sound is not None:
        sound.play()


def on_key_down(key):
    global volume
    if key == keys.R and (game_over or game_complete):
        reset_game()
    elif key == keys.UP:
        volume = min(1.0, round(volume + 0.1, 1))
    elif key == keys.DOWN:
        volume = max(0.0, round(volume - 0.1, 1))
    else:
        return

    for sound in audio_sounds.values():
        sound.set_volume(volume)
    if background_channel is not None:
        background_channel.set_volume(volume * 0.2)


def make_pizzas(number_of_extra_pizzas):
    new_pizzas = create_pizzas(number_of_extra_pizzas + 1)
    routes = layout_pizzas(new_pizzas)
    animate_pizzas(new_pizzas, routes)
    return new_pizzas


def create_pizzas(number_of_pizzas):
    global pizzas_objetivo
    colores = list(COLORES_PIZZA)
    random.shuffle(colores)
    rainbow_count = min(
        number_of_pizzas - 1, 2 + (current_level - 1) // 5
    )
    new_pizzas = [
        Actor(colores[index % len(colores)])
        for index in range(number_of_pizzas - rainbow_count)
    ]
    pizzas_objetivo = [
        Actor("pizza_arcoiris") for _ in range(rainbow_count)
    ]
    new_pizzas.extend(pizzas_objetivo)
    random.shuffle(new_pizzas)
    return new_pizzas


def layout_pizzas(pizzas_to_layout, choose_direction=True):
    global movement_direction
    cell_width = max(pizza.width for pizza in pizzas_to_layout) + PIZZA_SPAWN_GAP
    cell_height = max(pizza.height for pizza in pizzas_to_layout) + PIZZA_SPAWN_GAP
    routes = []
    if choose_direction:
        if random.choice(("vertical", "horizontal")) == "vertical":
            movement_direction = "vertical"
        else:
            movement_direction = random.choice(("left", "right"))

    if movement_direction == "vertical":
        columns = WIDTH // cell_width
        if columns == 0:
            raise ValueError("Las pizzas no caben en el ancho de la pantalla.")
        rows = (len(pizzas_to_layout) + columns - 1) // columns
        if PIZZA_LINE_TOP + rows * cell_height > HEIGHT:
            raise ValueError("No hay espacio para alinear todas las pizzas.")

        for index, pizza in enumerate(pizzas_to_layout):
            pizza.anchor = ("center", "center")
            row, column = divmod(index, columns)
            row_pizza_count = min(
                columns, len(pizzas_to_layout) - row * columns
            )
            row_width = row_pizza_count * cell_width
            pizza.x = (
                (WIDTH - row_width) / 2
                + cell_width / 2
                + column * cell_width
            )
            pizza.y = PIZZA_LINE_TOP + cell_height / 2 + row * cell_height
            routes.append((pizza.x, pizza.y + HEIGHT + cell_height))
    else:
        rows = min(
            len(pizzas_to_layout),
            (HEIGHT - PIZZA_LINE_TOP) // cell_height,
        )
        if rows == 0:
            raise ValueError("Las pizzas no caben en la altura de la pantalla.")
        columns = (len(pizzas_to_layout) + rows - 1) // rows
        if columns * cell_width > WIDTH:
            raise ValueError("No hay espacio para alinear todas las pizzas.")

        for index, pizza in enumerate(pizzas_to_layout):
            pizza.anchor = ("center", "center")
            column, row = divmod(index, rows)
            if movement_direction == "right":
                pizza.x = cell_width / 2 + column * cell_width
                destination_x = pizza.x + WIDTH + cell_width
            else:
                pizza.x = WIDTH - (cell_width / 2 + column * cell_width)
                destination_x = pizza.x - WIDTH - cell_width
            pizza.y = PIZZA_LINE_TOP + cell_height / 2 + row * cell_height
            routes.append((destination_x, pizza.y))
    return routes


def animate_pizzas(pizzas_to_animate, routes, on_finished=None):
    global pizza_speed
    speed_multiplier = 1 + SPEED_INCREASE_PER_LEVEL * (current_level - 1)
    duration = START_SPEED / speed_multiplier
    speeds = []
    for index, (pizza, (destination_x, destination_y)) in enumerate(
        zip(pizzas_to_animate, routes)
    ):
        distance = math.hypot(
            destination_x - pizza.x, destination_y - pizza.y
        )
        speeds.append(distance / duration)
        completion_handler = (
            on_finished if on_finished is not None else handle_game_over
        )
        animation = animate(
            pizza,
            duration=duration,
            on_finished=completion_handler if index == 0 else None,
            x=destination_x,
            y=destination_y,
        )
        animations.append(animation)
    pizza_speed = sum(speeds) / len(speeds)


def animate_remaining_pizzas(pizzas_to_animate, on_finished):
    routes = []
    for pizza in pizzas_to_animate:
        if movement_direction == "vertical":
            destination_x = pizza.x
            destination_y = pizza.y + HEIGHT + pizza.height + PIZZA_SPAWN_GAP
        elif movement_direction == "right":
            destination_x = pizza.x + WIDTH + pizza.width + PIZZA_SPAWN_GAP
            destination_y = pizza.y
        else:
            destination_x = pizza.x - WIDTH - pizza.width - PIZZA_SPAWN_GAP
            destination_y = pizza.y
        routes.append((destination_x, destination_y))
    animate_pizzas(pizzas_to_animate, routes, on_finished)


def restart_collection_wave():
    global animations
    if rainbow_deadline is None:
        return
    if pygame.time.get_ticks() >= rainbow_deadline:
        advance_level()
        return
    stop_animations(animations)
    animations = []
    routes = layout_pizzas(pizzas, choose_direction=False)
    animate_pizzas(pizzas, routes, restart_collection_wave)


def handle_game_over():
    global game_over, rainbow_deadline
    if game_over:
        return
    game_over = True
    rainbow_deadline = None
    stop_animations(animations)
    play_sound("lose")


def on_mouse_down(pos):
    global pizzas, current_level, game_over, game_complete
    if game_over or game_complete:
        return
    for pizza in pizzas:
        dx = max(pizza.left - pos[0], 0, pos[0] - pizza.right)
        dy = max(pizza.top - pos[1], 0, pos[1] - pizza.bottom)
        if dx * dx + dy * dy <= CLICK_RADIUS * CLICK_RADIUS:
            play_sound("click")
            if any(pizza is objetivo for objetivo in pizzas_objetivo):
                pizza_click(pizza)
            else:
                handle_game_over()
            break


def pizza_click(pizza):
    global pizzas, pizzas_objetivo, rainbow_deadline, animations
    stop_animations(animations)
    animations = []
    pizzas = [current for current in pizzas if current is not pizza]
    pizzas_objetivo = [
        objetivo for objetivo in pizzas_objetivo if objetivo is not pizza
    ]
    if not pizzas_objetivo:
        advance_level()
    else:
        rainbow_deadline = pygame.time.get_ticks() + RAINBOW_TIMEOUT_MS
        animate_remaining_pizzas(pizzas, restart_collection_wave)


def advance_level():
    global current_level, pizzas, pizzas_objetivo, animations
    global game_complete, pizza_speed, rainbow_deadline
    stop_animations(animations)
    pizzas = []
    pizzas_objetivo = []
    animations = []
    pizza_speed = 0
    rainbow_deadline = None
    if current_level == FINAL_LEVEL:
        game_complete = True
        play_sound("win")
    else:
        current_level += 1


def reset_game():
    global current_level, game_over, game_complete, pizzas, pizzas_objetivo
    global animations, pizza_speed
    global rainbow_deadline

    stop_animations(animations)
    current_level = 49
    game_over = False
    game_complete = False
    pizzas = []
    pizzas_objetivo = []
    animations = []
    pizza_speed = 0
    rainbow_deadline = None
    initialize_audio()
    pizzas = make_pizzas(current_level)


def stop_animations(animations_to_stop):
    for animation in animations_to_stop:
        if animation.running:
            animation.stop()


def display_message(heading_text, sub_heading_text):
    screen.draw.text(heading_text, fontsize=60, center=CENTRE, color=FONT_COLOUR)
    screen.draw.text(
        sub_heading_text,
        fontsize=30,
        center=(CENTRE_X, CENTRE_Y + 30),
        color=FONT_COLOUR,
    )



pgzrun.go()

#eliot necesita que prepares las pizzas que le piden los clientes.