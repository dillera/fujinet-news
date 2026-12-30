#include "propfont.h"
#include "fonts.h"
#include "news.h"
#include "screen.h"
#include "unpack.h"

#define ROM_CHARSET     ((void *)0xE000)
#define HEIGHT_BITS     0x7F

/* The FujiNet remembers a font by its number here, so new ones go at the end */
const char *const font_names[FONTS] = {
    "Helvetica", "Helvetica Small", "Helvetica Bold",
#if SERIF_FONTS
    "Times", "Schoolbook",
#endif
#if ROM_FONT
    "Atari",
#endif
#if FIXED_FONTS
    "Cherry Mono", "Departure Mono", "Courier"
#endif
};

/* 0: made from the characters in the Atari's ROM. The others have none we can read.
   With FIXED_FONTS, from Times on they are packed. */
#define FIRST_PACKED    3
static const unsigned char *const fonts[FONTS] = {
    font_body, font_small, font_bold,
#if SERIF_FONTS
    font_times, font_schoolbook,
#endif
#if ROM_FONT
    0,
#endif
#if FIXED_FONTS
    font_cherry, font_departure, font_courier
#endif
};
static const unsigned char spacings[FONTS] = {
    12, 11, 12,
#if SERIF_FONTS
    12, 12,
#endif
#if ROM_FONT
    10,
#endif
#if FIXED_FONTS
    12, 13, 13
#endif
};

const unsigned char *body_font;
unsigned char body_height, body_spacing;
#if FIXED_FONTS
unsigned char body_fixed;
#endif

void set_body_font(unsigned char number) {
#if ROM_FONT || FIXED_FONTS
    unsigned char *room;
#endif

    body_font = fonts[number];
#if ROM_FONT
    if (!body_font) {
        room = (unsigned char *)news_lend(PF_CHARSET_SIZE);
        pf_from_charset(room, ROM_CHARSET);
        body_font = room;
    } else
#endif
#if FIXED_FONTS
    if (number >= FIRST_PACKED) {
        room = (unsigned char *)news_lend(unpacked_size(body_font));
        unpack(body_font, room);
        body_font = room;
    } else
#endif
        news_lend(0);
    body_height = body_font[0] & HEIGHT_BITS;
    body_spacing = spacings[number];
#if FIXED_FONTS
    body_fixed = number >= FIRST_FIXED;
#endif
}
