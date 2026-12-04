"""Original retro sounds and playback through the Windows XAudio2 mixer."""

import ctypes as ct
from array import array
from functools import partial
from math import exp, sin, tau
from random import Random


RATE = 24000
UINT = ct.c_uint32
POINTER = ct.c_void_p
HRESULT = ct.c_long


class WaveFormat(ct.Structure):
    _pack_ = 1
    _fields_ = [
        ("format_tag", ct.c_uint16), ("channels", ct.c_uint16),
        ("samples_per_second", UINT), ("bytes_per_second", UINT),
        ("block_align", ct.c_uint16), ("bits_per_sample", ct.c_uint16),
        ("extra_size", ct.c_uint16),
    ]


class AudioBuffer(ct.Structure):
    _pack_ = 1
    _fields_ = [
        ("flags", UINT), ("byte_count", UINT), ("data", POINTER),
        ("play_begin", UINT), ("play_length", UINT), ("loop_begin", UINT),
        ("loop_length", UINT), ("loop_count", UINT), ("context", POINTER),
    ]


def voice_method(instance, slot, result, *arguments):
    # XAudio2 exposes its methods through the interface's Win32 vtable.
    table = ct.cast(instance, ct.POINTER(ct.POINTER(POINTER))).contents
    method = ct.WINFUNCTYPE(result, POINTER, *arguments)(table[slot])
    return partial(method, instance)


def check(result):
    if result < 0:
        raise OSError(f"XAudio2 error 0x{result & 0xFFFFFFFF:08X}")


def draw_sound(seconds):
    noise = Random(31)
    slow_noise = 0.0
    samples = array("h")
    for i in range(round(RATE * seconds)):
        t = i / RATE
        p = t / seconds
        white_noise = noise.uniform(-1, 1)
        slow_noise += (0.25 - 0.20 * p) * (white_noise - slow_noise)
        envelope = min(1, t / 0.004) * (1 - p) ** 2
        phase = tau * t * (820 - 220 * p)
        sample = envelope * (0.10 * sin(phase) + 0.11 * slow_noise)
        samples.append(round(32767 * sample))
    return samples.tobytes()


def fill_sound(seconds):
    """A filtered rush that pulls down into a short, low resonance."""
    noise = Random(31)
    air = body = 0.0
    samples = array("h")
    count = round(RATE * seconds)
    for i in range(count):
        t = i / RATE
        p = i / (count - 1)
        white_noise = noise.uniform(-1, 1)
        air += (0.34 - 0.24 * p) * (white_noise - air)
        body += (0.042 - 0.026 * p) * (white_noise - body)
        sweep = tau * t * (365 - 112 * p)
        bass = tau * t * (158 - 50 * p)
        breath = 0.64 * (air - body) + 0.39 * body
        resonance = 0.09 * sin(sweep) + 0.15 * sin(bass) + 0.045 * sin(2 * bass)
        envelope = min(1, p / 0.08, (1 - p) / 0.16) * (0.32 + 0.68 * min(1, p / 0.72) ** 2)
        samples.append(round(32767 * envelope * (breath + resonance)))
    return samples.tobytes()


def victory_fill(seconds):
    """Rise through three bell tones into a bass hit and a wide-register chord."""
    noise = Random(53)
    rush = 0.0
    samples = array("h")
    chord_start = seconds * 0.72
    chord = ((110.0, 0.09), (220.0, 0.10), (261.63, 0.085),
             (329.63, 0.085), (440.0, 0.075), (659.25, 0.05))
    bells = ((seconds * 0.22, 329.63), (seconds * 0.39, 440.0), (seconds * 0.56, 659.25))
    for i in range(round(RATE * seconds)):
        t = i / RATE
        progress = t / seconds
        rush += (0.12 + 0.23 * progress) * (noise.uniform(-1, 1) - rush)
        bass_phase = tau * t * (55 + 42 * progress)
        pulse = 0.58 + 0.42 * sin(tau * (1.7 * t + 3.8 * t * progress))
        rise = (0.31 + 0.69 * progress) * (
            pulse * (0.17 * sin(bass_phase) + 0.055 * sin(2 * bass_phase)) + 0.47 * rush
        )
        accents = 0.0
        for onset, frequency in bells:
            age = t - onset
            if age > 0:
                phase = tau * frequency * age
                accents += min(1, age / 0.018) * exp(-6 * age) * (
                    0.095 * sin(phase) + 0.043 * sin(2.01 * phase)
                )

        chord_time = t - chord_start
        resolution = 0.0
        if chord_time > 0:
            attack = min(1, chord_time / 0.075)
            harmony = sum(level * sin(tau * note * chord_time) for note, level in chord)
            bass_hit = min(1, chord_time / 0.011) * exp(-5.4 * chord_time)
            impact_phase = tau * (56 * chord_time + 9 * (1 - exp(-9 * chord_time)))
            impact = bass_hit * (0.20 * sin(impact_phase) + 0.065 * sin(2 * impact_phase) + 0.22 * rush)
            resolution = attack * harmony + impact
            rise *= 1 - 0.68 * attack

        fade = min(1, t / 0.075, (seconds - t) / 0.27)
        samples.append(round(32767 * fade * (rise + accents + resolution)))
    return samples.tobytes()


def music_loop():
    # Eight bars at 96 beats per minute. Each bar starts on a new bass note.
    bars = (
        (45, (69, None, 72, 76, None, 74, 72, None)),
        (45, (67, None, 69, 72, None, 76, 74, None)),
        (41, (69, None, 72, 77, None, 76, 72, None)),
        (41, (67, None, 69, 72, None, 74, 72, None)),
        (48, (67, None, 72, 76, None, 79, 76, None)),
        (48, (74, None, 76, 72, None, 67, 69, None)),
        (43, (67, None, 71, 74, None, 76, 74, None)),
        (43, (71, None, 74, 72, None, 71, 67, None)),
    )
    step = round(RATE * 60 / 96 / 2)
    samples = [0.0] * (len(bars) * 8 * step)

    def pluck(start, note, duration, level):
        pitch = tau * 440 * 2 ** ((note - 69) / 12)
        for i in range(round(duration * RATE)):
            t = i / RATE
            phase = pitch * t
            envelope = min(1, t / 0.014, (duration - t) / 0.06) * exp(-4 * t)
            tone = sin(phase) + 0.18 * sin(2 * phase) + 0.09 * sin(3 * phase)
            samples[(start + i) % len(samples)] += level * envelope * tone

    for bar, (bass, melody) in enumerate(bars):
        start = bar * 8 * step
        pluck(start, bass, 0.72, 0.047)
        pluck(start + 4 * step, bass + 7, 0.58, 0.036)
        for beat, note in enumerate(melody):
            if note is not None:
                pluck(start + beat * step, note, 0.34, 0.042)
    return array("h", (round(32767 * sample) for sample in samples)).tobytes()


class Audio:
    def __init__(self, fill_ms, victory_fill_ms):
        self.engine = POINTER()
        self.output = POINTER()
        self.tracks = {}
        self.running = False
        self.com_initialized = False
        try:
            result = ct.windll.ole32.CoInitializeEx(None, 2)  # Apartment threaded
            if (result & 0xFFFFFFFF) != 0x80010106:  # COM may already use another apartment mode.
                check(result)
                self.com_initialized = True
            self.library = ct.WinDLL("xaudio2_9.dll")
            create = self.library.XAudio2Create
            create.argtypes = (ct.POINTER(POINTER), UINT, UINT)
            create.restype = HRESULT
            check(create(ct.byref(self.engine), 0, 1))  # Default processor

            create_output = voice_method(
                self.engine, 7, HRESULT, ct.POINTER(POINTER), UINT, UINT,
                UINT, POINTER, POINTER, ct.c_int,
            )
            check(create_output(ct.byref(self.output), 0, 0, 0, None, None, 7))  # Game media
            self.add_track("draw", draw_sound(0.038))
            self.add_track("fill", fill_sound(fill_ms / 1000))
            self.add_track("victory", victory_fill(victory_fill_ms / 1000))
            self.add_track("music", music_loop(), loop=True)
            self.running = True
        except (AttributeError, OSError):
            self.close()

    def add_track(self, name, pcm, loop=False):
        create_voice = voice_method(
            self.engine, 5, HRESULT, ct.POINTER(POINTER), ct.POINTER(WaveFormat),
            UINT, ct.c_float, POINTER, POINTER, POINTER,
        )
        voice = POINTER()
        wave_format = WaveFormat(1, 1, RATE, RATE * 2, 2, 16, 0)
        data = ct.create_string_buffer(pcm)
        loop_count = 255 if loop else 0  # XAUDIO2_LOOP_INFINITE
        buffer = AudioBuffer(0, len(pcm), ct.addressof(data), 0, 0, 0, 0, loop_count)
        check(create_voice(ct.byref(voice), ct.byref(wave_format), 0, 1.0, None, None, None))
        # Keep the samples alive until XAudio2 has destroyed the voice.
        self.tracks[name] = (voice, buffer, data)

    def play(self, name):
        if name in self.tracks:
            voice, buffer, _ = self.tracks[name]
            voice_method(voice, 20, HRESULT, UINT, UINT)(0, 0)  # Stop
            voice_method(voice, 22, HRESULT)()  # FlushSourceBuffers
            voice_method(voice, 21, HRESULT, ct.POINTER(AudioBuffer), POINTER)(ct.byref(buffer), None)
            voice_method(voice, 19, HRESULT, UINT, UINT)(0, 0)  # Start

    def set_muted(self, muted):
        volume = 0.0 if muted else 1.0
        for name, (voice, _, _) in self.tracks.items():
            if name != "victory":
                voice_method(voice, 12, HRESULT, ct.c_float, UINT)(volume, 0)  # SetVolume

    def pause(self, paused):
        if not self.engine or self.running != paused:
            return
        if paused:
            voice_method(self.engine, 9, None)()  # StopEngine
            self.running = False
        else:
            self.running = voice_method(self.engine, 8, HRESULT)() >= 0  # StartEngine

    def reset(self):
        for voice, _, _ in self.tracks.values():
            voice_method(voice, 20, HRESULT, UINT, UINT)(0, 0)  # Stop
            voice_method(voice, 22, HRESULT)()  # FlushSourceBuffers
        self.pause(False)

    def close(self):
        for voice, _, _ in self.tracks.values():
            voice_method(voice, 18, None)()  # DestroyVoice
        self.tracks.clear()
        if self.output:
            voice_method(self.output, 18, None)()  # DestroyVoice
            self.output = POINTER()
        if self.engine:
            voice_method(self.engine, 2, UINT)()  # Release
            self.engine = POINTER()
        if self.com_initialized:
            ct.windll.ole32.CoUninitialize()
            self.com_initialized = False
        self.running = False
