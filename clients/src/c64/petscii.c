#include "propfont.h"
#include "platform.h"

/* What comes after Z, and after z, as cc65 and propfont have it */
static const unsigned char others[] = { 0x5B, 0xBF, 0x5D, 0x5E, 0xA4, 0xAD };
static const unsigned char more[] = { 0xB3, 0xDD, 0xAB, 0xB1 };

unsigned char petscii(unsigned char ascii) {
    if (ascii < 'A')
        return ascii;
    if (ascii <= 'Z')
        return ascii + 0x80;
    if (ascii < 'a')
        return others[ascii - 'Z' - 1];
    if (ascii <= 'z')
        return ascii - 0x20;
    return more[ascii - 'z' - 1];
}

#define LOWERCASE_ROM   ((void *)0xD800)
#define ROWS            8
#define ROM_FIRST       0xA4            /* of the font that propfont makes */
#define ROM_COUNT       187
#define FIRST           ' '
#define COUNT           95
#define SIZE            (4 + COUNT * (ROWS + 1))

/* propfont makes a font in PETSCII order, so put the characters that we need in ours */
void make_rom_font(unsigned char *room) {
    unsigned char *made = room + SIZE;
    unsigned char i, row, from;
    unsigned char *to;
    const unsigned char *at;

    pf_from_charset(made, LOWERCASE_ROM);
    room[0] = ROWS;
    room[1] = FIRST;
    room[2] = COUNT;
    room[3] = made[3];
    for (i = 0; i != COUNT; ++i) {
        from = petscii(FIRST + i) - ROM_FIRST;
        to = room + 4 + i;
        at = made + 4 + from;
        for (row = 0; row != ROWS + 1; ++row) {     /* the widths, and then the rows */
            *to = *at;
            to += COUNT;
            at += ROM_COUNT;
        }
    }
}
