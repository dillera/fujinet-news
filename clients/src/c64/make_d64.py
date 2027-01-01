#!/usr/bin/env python3
"""Make a disk image for the C64: make_d64.py OUT.d64 TITLE NAME=FILE.prg..."""
import sys

SIDES = [(17, 21), (24, 19), (30, 18), (35, 17)]        # last track, and its sectors
DIRECTORY = 18
FILE_STEP = 10                  # sectors from one of a file's blocks to the next, as the 1541 does


def sectors(track):
    return next(count for last, count in SIDES if track <= last)


def offset(track, sector):
    return 256 * (sum(map(sectors, range(1, track))) + sector)


def padded(name):
    name = name.upper().encode('ascii')
    if len(name) > 16:
        raise SystemExit(f'{name} is too long')
    return name.ljust(16, b'\xA0')


def main(target, title, *files):
    image = bytearray(offset(36, 0))
    free = {track: set(range(sectors(track))) for track in range(1, 36)}
    free[DIRECTORY] -= {0, 1}
    # the tracks nearest to the directory first
    tracks = sorted(set(free) - {DIRECTORY}, key=lambda track: (abs(track - DIRECTORY), track))

    def take(sector):
        for track in tracks:
            count = sectors(track)
            for step in range(count):
                found = (sector + step) % count
                if found in free[track]:
                    free[track].remove(found)
                    return track, found
        raise SystemExit('the disk is full')

    entries = bytearray(256)
    entries[1] = 0xFF
    if len(files) > 8:
        raise SystemExit('only 8 files fit')
    for number, file in enumerate(files):
        name, path = file.split('=', 1)
        with open(path, 'rb') as source:
            data = source.read()
        blocks = [data[at:at + 254] for at in range(0, len(data), 254)]
        places = [take(0)]
        for _ in blocks[1:]:
            places.append(take(places[-1][1] + FILE_STEP))
        for index, block in enumerate(blocks):
            last = index == len(blocks) - 1
            link = (0, len(block) + 1) if last else places[index + 1]
            at = offset(*places[index])
            image[at:at + 2 + len(block)] = bytes(link) + block
        entry = bytes([0x82, *places[0]]) + padded(name)
        at = number * 32 + 2
        entries[at:at + len(entry)] = entry
        entries[at + 28:at + 30] = len(blocks).to_bytes(2, 'little')

    bam = bytearray(256)
    bam[0:4] = bytes([DIRECTORY, 1, 0x41, 0])
    for track in free:
        bits = sum(1 << sector for sector in free[track])
        bam[track * 4:track * 4 + 4] = bytes([len(free[track])]) + bits.to_bytes(3, 'little')
    bam[0x90:0xAB] = padded(title) + b'\xA0\xA0FN\xA02A' + b'\xA0' * 4
    image[offset(DIRECTORY, 0):offset(DIRECTORY, 1)] = bam
    image[offset(DIRECTORY, 1):offset(DIRECTORY, 2)] = entries
    with open(target, 'wb') as out:
        out.write(image)


if __name__ == '__main__':
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
