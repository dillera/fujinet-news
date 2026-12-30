#!/usr/bin/env python3
"""Pack fonts into about half their size: pack.py FILE... FOLDER

unpack.s and unpack.asm, in ../cc65/packed and ../cmoc/packed, take them apart again. A packed
file has the size of the font in two bytes, the low one first, and then parts that take turns as
in ZX0:

    literals:   length, bytes
    after them: 0 and a copy from as far back as the last one, or 1 and a copy from elsewhere
    after a copy: 0 and literals, or 1 and a copy from elsewhere

    a copy from as far back as before:  length
    a copy from elsewhere:              (distance - 1) / 256 + 1, a byte with the rest, length - 1

Lengths are bits: a 1 and the next bit of the number, for each after its first, and then a 0.
Bits come from bytes in between the others, the left one first.
"""
from concurrent.futures import ProcessPoolExecutor
import os
import sys

KEEP = 6        # of the ways to get to a byte, those that are tried further


def number_size(n):
    return 2 * n.bit_length() - 1


def parse(data):
    """The shortest list of parts: (literals, None) or (length, distance)"""
    end = len(data)
    # At each byte, after literals and after a copy: the last distance -> (bits, way there)
    after_literals = [{} for _ in range(end + 1)]
    after_copy = [{} for _ in range(end + 1)]

    def add(ways, distance, bits, way):
        if distance not in ways or bits < ways[distance][0]:
            ways[distance] = (bits, way)

    def prune(ways):
        if len(ways) > KEEP:
            best = sorted(ways.items(), key=lambda item: (item[1][0], item[0]))[:KEEP]
            ways.clear()
            ways.update(best)

    after_copy[0][0] = (-1, None)           # nothing says that literals are first
    for at in range(end):
        prune(after_literals[at])
        prune(after_copy[at])
        for distance, (bits, way) in after_copy[at].items():
            for length in range(1, end - at + 1):
                add(after_literals[at + length], distance,
                    bits + 1 + number_size(length) + 8 * length, (way, length, None))
        for distance, (bits, way) in after_literals[at].items():
            length = 0
            while distance and at + length < end \
                    and data[at + length] == data[at + length - distance]:
                length += 1
                add(after_copy[at + length], distance, bits + 1 + number_size(length),
                    (way, length, distance))
        ways = list(after_literals[at].values()) + (list(after_copy[at].values()) if at else [])
        if not ways:
            continue
        bits, way = min(ways, key=lambda item: item[0])
        for distance in range(1, at + 1):
            length = 0
            while at + length < end and data[at + length] == data[at + length - distance]:
                length += 1
                if length > 1:
                    add(after_copy[at + length], distance, bits + 1 + 8
                        + number_size((distance - 1) // 256 + 1) + number_size(length - 1),
                        (way, length, distance))
    way = min(list(after_literals[end].values()) + list(after_copy[end].values()),
              key=lambda item: item[0])[1]
    parts = []
    while way:
        way, length, distance = way
        parts.append((length, distance))
    return parts[::-1]


class Writer:
    def __init__(self, size):
        self.out = bytearray([size & 255, size >> 8])
        self.left = 0

    def bit(self, bit):
        if self.left == 0:
            self.place = len(self.out)
            self.out.append(0)
            self.left = 8
        self.left -= 1
        self.out[self.place] |= (1 if bit else 0) << self.left

    def number(self, n):
        for digit in bin(n)[3:]:
            self.bit(1)
            self.bit(digit == "1")
        self.bit(0)


def pack(data):
    writer = Writer(len(data))
    at = 0
    last = None
    after_copy = False
    for length, distance in parse(data):
        if distance is None:
            if at:
                writer.bit(0)
            writer.number(length)
            writer.out += data[at:at + length]
        elif distance == last and not after_copy:
            writer.bit(0)
            writer.number(length)
        else:
            writer.bit(1)
            writer.number((distance - 1) // 256 + 1)
            writer.out.append((distance - 1) & 255)
            writer.number(length - 1)
        after_copy = distance is not None
        last = distance or last
        at += length
    return bytes(writer.out)


def unpack(packed):
    size = packed[0] | packed[1] << 8
    place = 2
    bits = []
    out = bytearray()

    def byte():
        nonlocal place
        place += 1
        return packed[place - 1]

    def bit():
        if not bits:
            value = byte()
            bits.extend(value >> i & 1 for i in range(7, -1, -1))
        return bits.pop(0)

    def number():
        n = 1
        while bit():
            n = n * 2 + bit()
        return n

    def copy(length):
        for _ in range(length):
            out.append(out[-distance])

    distance = 0
    while True:
        for _ in range(number()):
            out.append(byte())
        if len(out) == size:
            return bytes(out)
        elsewhere = bit()
        if not elsewhere:
            copy(number())
        while len(out) != size and (elsewhere or bit()):
            elsewhere = 0
            distance = (number() - 1) * 256 + byte() + 1
            copy(number() + 1)
        if len(out) == size:
            return bytes(out)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    folder = sys.argv[-1]
    names = sys.argv[1:-1]
    fonts = []
    for name in names:
        with open(name, "rb") as file:
            fonts.append(file.read())
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(pack, fonts))
    for name, data, packed in zip(names, fonts, results):
        if unpack(packed) != data:
            sys.exit("pack.py: %s doesn't come out as it was" % name)
        with open(os.path.join(folder, os.path.basename(name) + "z"), "wb") as file:
            file.write(packed)
        print("%s: %d bytes, packed %d" % (os.path.basename(name), len(data), len(packed)))


if __name__ == "__main__":
    main()
