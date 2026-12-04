"""Sprite frames and fill textures for the Tkinter game."""

from math import sin, tau

from PIL import Image, ImageColor, ImageDraw, ImageFilter


GHOST_FRAME_MS = 72


def ghost_frames(color):
    tint = ImageColor.getrgb(color)
    shadow = tuple(round(channel * 0.63) for channel in tint)
    highlight = tuple(round(channel + (255 - channel) * 0.52) for channel in tint)
    frames = []
    for frame in range(6):
        phase = frame * tau / 6
        bob = round(1.3 * sin(phase))
        tail = round(2.4 * sin(phase + tau / 4))
        sprite = Image.new("RGBA", (30, 30))
        draw = ImageDraw.Draw(sprite)
        draw.polygon(
            [(7, 19 + bob), (7, 12 + bob), (9, 12 + bob), (9, 9 + bob),
             (12, 9 + bob), (12, 7 + bob), (19, 7 + bob), (19, 9 + bob),
             (22, 9 + bob), (22, 12 + bob), (24, 12 + bob), (24, 19 + bob),
             (21, 21 + bob), (18 + tail, 23 + bob), (13 + tail, 22 + bob),
             (8 + tail, 25 + bob), (9 + tail, 21 + bob)],
            fill=shadow,
        )
        draw.polygon(
            [(8, 18 + bob), (8, 13 + bob), (10, 13 + bob), (10, 10 + bob),
             (13, 10 + bob), (13, 8 + bob), (18, 8 + bob), (18, 10 + bob),
             (21, 10 + bob), (21, 13 + bob), (23, 13 + bob), (23, 17 + bob),
             (20, 20 + bob), (15 + tail, 20 + bob), (10 + tail, 22 + bob)],
            fill=tint,
        )
        draw.line((12, 10 + bob, 15, 9 + bob, 18, 9 + bob), fill=highlight)
        for x in (11, 17):
            draw.rectangle((x, 13 + bob, x + 3, 17 + bob), fill="#fff6ec")
            draw.rectangle((x + 2, 14 + bob, x + 3, 17 + bob), fill="#1e1932")
        halo = Image.new("RGBA", sprite.size, tint)
        halo_mask = sprite.getchannel("A").filter(ImageFilter.GaussianBlur(2.7))
        halo.putalpha(halo_mask.point(lambda value: value // 2))
        frames.append(Image.alpha_composite(halo, sprite))
    return {
        1: frames,
        -1: [frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT) for frame in frames],
    }


def spark_frames(golden):
    size = 17 if golden else 11
    center = size // 2
    core = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(core)
    if golden:
        draw.polygon(
            [(center, center - 5), (center + 1, center - 1), (center + 4, center),
             (center + 1, center + 1), (center, center + 5), (center - 1, center + 1),
             (center - 4, center), (center - 1, center - 1)],
            fill="#ffc14b",
        )
        draw.rectangle((center - 1, center - 1, center + 1, center + 1), fill="#fff1b7")
    else:
        draw.ellipse((center - 1, center - 1, center + 1, center + 1), fill="#c6ffff")
    glow = Image.new("RGBA", core.size, "#ffb43d" if golden else "#79efff")
    glow.putalpha(core.getchannel("A").filter(ImageFilter.GaussianBlur(2.0 if golden else 1.4)))
    sprite = Image.alpha_composite(glow, core)
    alpha = sprite.getchannel("A")
    frames = []
    for opacity in (0.8, 1.0, 0.78, 0.54, 0.31, 0.13):
        frame = sprite.copy()
        frame.putalpha(alpha.point(lambda value: round(value * opacity)))
        frames.append(frame)
    return frames


def fill_textures(width, height, cell):
    """Make settled floor and two palettes for the bright edge of a fill."""
    colors = ((91, 174, 231), (40, 100, 178), (22, 45, 99))
    length = width + height - 1
    diagonal = Image.new("RGB", (length, 1))
    pixels = []
    for index in range(length):
        position = min(1.999, 2 * index / (length - 1))
        band = int(position)
        mix = position - band
        pixels.append(tuple(round(a + (b - a) * mix) for a, b in zip(colors[band], colors[band + 1])))
    diagonal.putdata(pixels)
    floor = Image.new("RGB", (width, height))
    for y in range(height):
        floor.paste(diagonal.crop((y, 0, y + width, 1)), (0, y))

    details = ImageDraw.Draw(floor, "RGBA")
    for y in range(0, height, cell):
        for x in range(0, width, cell):
            details.line((x, y + cell - 1, x + cell - 1, y + cell - 1), fill=(15, 25, 62, 42))
            details.line((x + cell - 1, y, x + cell - 1, y + cell - 1), fill=(15, 25, 62, 36))
            details.line((x + 1, y + 1, x + 6, y + 1), fill=(182, 232, 255, 31))
            if (x // cell + 2 * (y // cell)) % 5 == 0:
                details.point((x + 11, y + 5), fill=(210, 241, 255, 74))

    def wave_texture(color, amount):
        wave = Image.blend(floor, Image.new("RGB", floor.size, color), amount)
        shine = ImageDraw.Draw(wave, "RGBA")
        for y in range(0, height, cell):
            for x in range(0, width, cell):
                alpha = round(165 * amount)
                shine.line((x + 2, y + 11, x + 11, y + 2), fill=(*color, alpha))
                shine.point((x + 11, y + 2), fill=(255, 255, 248, alpha))
        return wave.convert("RGBA")

    settled = floor.convert("RGBA")
    wave_palettes = {
        False: ((132, 250, 255), (0.18, 0.38, 0.68)),
        True: ((255, 222, 146), (0.24, 0.48, 0.83)),
    }
    return {
        victory: (settled, *(wave_texture(color, amount) for amount in strengths))
        for victory, (color, strengths) in wave_palettes.items()
    }
