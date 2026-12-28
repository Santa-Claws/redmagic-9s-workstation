"""Create a low-level two-note WAV without playing it or changing system volume."""
import math
import struct
import wave

rate = 48000
samples = bytearray()
for frequency in (523.25, 783.99):
    for i in range(rate // 2):
        ramp = min(1, i / 1200, (rate // 2 - 1 - i) / 1200)
        samples.extend(struct.pack('<h', round(1900 * ramp * math.sin(2*math.pi*frequency*i/rate))))
    samples.extend(bytes(rate // 2))
with wave.open('notes.wav', 'wb') as output:
    output.setparams((1, 2, rate, 0, 'NONE', ''))
    output.writeframes(samples)
