/* The Commodore 64: see ../bitmap/screen.h */
#ifndef PLATFORM_H
#define PLATFORM_H

#include "ascii.h"

#define WIDTH           320
#define PIXELS          8
#define LINE_BYTES      40
#define INK             0xFF
#define PAPER           0

/* Each cell of 8x8 pixels has two colors. The screen has 200 lines, and ours start at the fifth:
   then the bars, the headlines and the boxes are all whole cells. */
#define TOP_LINE        4
#define COLORED
#define PAGE_MODE       PF_COPY
#define BOX_MODE        PF_INVERT
#define BAR_MODE        PF_COPY
#define BAR_PAPER       0

/* The bitmap is under the KERNAL, whose interrupts have to wait while propfont reads it */
void kernal_off(void);
void kernal_on(void);
#define draw_text(x, y, string) \
    (kernal_off(), pf_draw(x, (y) + TOP_LINE, string), kernal_on())
void fill_lines(unsigned char column, unsigned char top, unsigned char bytes,
                unsigned char lines, unsigned char value);
#define FILL_LINES      fill_lines

#define NEWLINE         "\x0D"
#define NEWLINE_CHAR    0x0D
#define PAGE_GAP        2

#define THEMES          5
#define THEME_LABEL     "Colors"
#define MONO_FONTS
#define ROM_FONT        1
#define ROM_FONT_NAME   "Commodore"
#define ROM_FONT_SIZE   (4 + 95 * 9 + PF_CHARSET_SIZE)      /* the second part is for making it */
void make_rom_font(unsigned char *room);
#define MAKE_ROM_FONT   make_rom_font

/* In network.c, as there are two kinds of firmware to talk to */
unsigned char find_fujinet(void);
unsigned char open_news(const char *url);
int read_news(const char *url, unsigned char *to, unsigned size);
void close_news(const char *url);
extern unsigned char old_firmware;
#define LOST_FUJINET()  (!find_fujinet())
extern const char *no_fujinet;
#define NO_FUJINET      no_fujinet
#define OPEN_NEWS       open_news
#define READ_NEWS       read_news
#define CLIENT_NAME     "c64"
#define CLOSE_NEWS      close_news
#define KEYS_WORK       (!old_firmware)
#define busy(on)

/* The serial bus carries less than 1K a second, so ask for articles in parts of this size */
#define PART_MOST       2400

#define ENTER_KEY       "RETURN"
#define BACK_KEY        "STOP"

/* The menu's cells, in bytes, and the text next to its logo. Tops are 4 more than a multiple of 8. */
#define CELL_WIDTH      12
#define CELLS_LEFT      2
#define TITLE_X         134
#define CELLS_TOP       108
#define CELL_HEIGHT     24
#define CELL_BOX        16
#define MENU_LOGO_TOP   28
#define INFO_LOGO_TOP   132
#define CALL_TOP        148
#define INFO_TOP        17
#define BOX_HEIGHT      16
#define FONT_ROW        20
#define COLORS_ROW      44
#define RULE            64
#define SAMPLE_TOP      68
/* The text below an article's title, which has other colors, starts at a new cell */
#define BODY_TOP(y)     ((((y) + TOP_LINE + 7) & 0xF8) - TOP_LINE)
#define BAR_TEXT(top)   ((top) ? (top) + 2 : 0)

#define HELP_X          156
#define HELP_ROWS \
    { "Cursor keys or joystick 2", "move, and turn pages" }, \
    { "RETURN or fire",         "open" }, \
    { "SPACE",                  "next headline or page" }, \
    { "STOP, or hold fire",     "go back" }, \
    { "C",                      "change the colors" }, \
    { "S",                      "settings, from the menu" }, \
    { "I",                      "about FujiNews, from the menu" }, \
    { "H",                      "this page, from the menu" }

/* In system.c */
const char *system_name(void);
#define SYSTEM          system_name()

#define ORIGINAL_NOTE   "First C64 client by Thomas Cherryhomes"

/* In petscii.c */
unsigned char petscii(unsigned char ascii);

#endif
