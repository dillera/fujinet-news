#include <coco.h>
#include "gime.h"
#include "propfont.h"
#include "invert.h"
#include "screen.h"

/* The GIME has a mode with 320x192 in two colors, in lines of 40 bytes, but the one of 1986 can't
   show it: after a line whose address ends in $D8 to $DF it goes back 256 bytes, and one in 32
   does. (See https://github.com/Frozenbeefpie/gime-measurements, section 8.) So the screen has
   lines of 80 bytes and four colors, like BASIC's HSCREEN 1. propfont draws in lines of 40 bytes,
   in two colors, in the shadow. show_changes copies what is new from there, and adds the other
   two colors. Or the screen is like HSCREEN 2, with lines of 160 bytes, and gets 16 colors. */

/* Banks of 8K take the place of BASIC's ROMs, or rather of their copies in RAM. Nobody needs
   them while interrupts are off. HDB-DOS, which talks to the FujiNet, is at $C000 and stays.
   The last 512 bytes of the bank at $E000 can't be used: the shadow just fits. */
#define NEWS            ((char *)0x8000)
#define NEWS_SIZE       0x2000
#define SCREEN          ((unsigned char *)0x8000)   /* in place of the news, for a moment */

#define GIME_MODES      0x4C    /* not a CoCo 2's screen; banks on; $FE00 stays as it is */
#define COCO_2_MODES    0xCC
#define GRAPHICS        0x80
#define SIZE_320X192X4  0x15    /* 192 lines of 80 bytes, 4 pixels in a byte */
#define SIZE_320X192X16 0x1E    /* 192 lines of 160 bytes, 2 pixels in a byte */
#define BANK_SIZE       0x2000

const char *const theme_names[THEMES] = { "Blue", "Night", "Paper", "Green", "Amber" };

const char *const screen_names[SCREENS] = { "HSCREEN 1: 4 colors", "HSCREEN 2: 16 colors" };

/* In colors.asm. They are for an RGB monitor, but can be read on a TV too. The paper's color is
   also that of text on the colors PICKED and SOFT. */
#define FEW             4       /* colors in the first kind of screen */
#define THEME_SIZE      (FEW + COLORS - 3)      /* and then the other's, from the fourth on */
extern const unsigned char themes[];

/* With 16 colors, a line's style says what color its ink and paper have. There are also the
   styles in screen.h. */
#define STYLE_HEADLINE  3
#define STYLE_BAND      4
#define STYLE_PICKED    5
#define STYLE_SOFT      6
#define STYLES          7
#define INK_16          15
static const unsigned char inks[STYLES] = { INK_16, 9, 10, 8, 8, PICKED, SOFT };
static const unsigned char papers[STYLES] = { 0, 0, 0, 0, 7, 0, 0 };

/* Where the text screen was: with 4 colors, the two tables for spread, and with 16, what each
   style makes of four pixels */
#define TABLES          ((unsigned char *)0x0400)
#define TABLES_16       ((unsigned *)0x0400)

/* The logo's colors, in opening_data.asm */
#define LOGO_COLUMN     12      /* on the screen, and its bytes */
#define LOGO_BYTES      10
#define LOGO_ROWS       30
extern const unsigned char logo_colors[LOGO_ROWS][LOGO_BYTES];
#define LOGO_LINES      6       /* the color of its lines, and those of its diamonds */
#define DIAMOND_ROWS    5
static const unsigned char diamonds[LOGO_ROWS / DIAMOND_ROWS] = { 3, 4, 5, 12, 13, 14 };

static unsigned char number_now;
static unsigned char kind, kind_now;                /* which screen: the one to have, and to see */
static unsigned char on;
static unsigned char highlighted;

/* The color of a part of each line, in the shadow's bytes: where it starts and ends */
#define TINT_SHIFT      6
#define TINT_START      0x3F
#define TINT_END        0x3F
#define IS_NEW          0x80

/* For each line. They are where nobody needs the memory: in BASIC's buffers for the cassette and
   for a line, and after the first 64 bytes of propfont's direct page, which are for its styles. */
#define tint_start      ((unsigned char *)0x0200)   /* and the color in the left two bits */
#define tint_end        ((unsigned char *)0x0300)   /* and IS_NEW if it is to be copied */
#define styles          ((unsigned char *)0x0640)
static unsigned char logo_top;                      /* or 0 */
static unsigned char was_fast;

/* In spread.asm */
void spread(const unsigned char *from, unsigned char *to);
void spread_16(const unsigned char *from, unsigned char *to, const unsigned *style,
               unsigned char count);
void color_logo(unsigned char *at, const unsigned char *mask, const unsigned char *pairs,
                unsigned char count);
void tint(unsigned char *at, unsigned char words, unsigned char mask);
void and_bytes(unsigned char *at, const unsigned char *mask, unsigned char count);

void next_frame(void) {
    asm {
        lda     $FF02           clears the flag
@wait   lda     $FF03
        bpl     @wait
    }
}

/* Count in the time of a frame: 1148 is 0.89 MHz and 2297 is 1.79 MHz, or a fifth more at 50 Hz */
static void find_speed(void) {
    unsigned count;

    next_frame();
    asm {
        ldx     #0
        lda     $FF02
@count  leax    1,x
        lda     $FF03
        bpl     @count
        stx     :count
    }
    was_fast = count > 1800;
}

void run_fast(void) {
    asm { sta $FFD9 }
}

void run_as_before(void) {
    if (!was_fast)
        asm { sta $FFD8 }
}

char *news_memory(unsigned *size) {
    asm { orcc #$50 }           /* interrupts off, for good */
    *(unsigned char *)0x71 = 0; /* the reset button starts BASIC afresh */
    BANK_8000 = NEWS_BANK;
    BANK_E000 = SHADOW_BANK;
    *size = NEWS_SIZE;
    return NEWS;
}

void changed(unsigned char top, unsigned char lines) {
    unsigned char *end = tint_end + top;

    if (lines > PF_SCREEN_HEIGHT - top)
        lines = PF_SCREEN_HEIGHT - top;
    for (; lines; --lines) {
        *end |= IS_NEW;
        ++end;
    }
}

void tinted(unsigned char column, unsigned char top, unsigned char bytes, unsigned char lines,
            unsigned char color) {
    unsigned char *start = tint_start + top, *end = tint_end + top;
    unsigned char old;

    if (lines == 1)             /* a line between two parts of a page */
        color = SOFT;
    for (; lines; --lines) {
        old = *start & TINT_START;
        /* What has no color only takes away one that was there, as two boxes can be in a line */
        if (color != 0 || (old >= column && old < column + bytes)) {
            *start = column | (color << TINT_SHIFT);
            *end = (*end & IS_NEW) | (column + bytes);
        }
        ++start;
        ++end;
    }
}

void logo_shown(unsigned char top) {
    logo_top = top;
}

void styled(unsigned char top, unsigned char lines, unsigned char style) {
    memset(styles + top, style, lines);
}

/* Four bits, each of them twice */
static const unsigned char twice[16] = {
    0x00, 0x03, 0x0C, 0x0F, 0x30, 0x33, 0x3C, 0x3F, 0xC0, 0xC3, 0xCC, 0xCF, 0xF0, 0xF3, 0xFC, 0xFF
};

static void make_tables(void) {
    unsigned char *table = TABLES;
    unsigned *table_16 = TABLES_16;
    unsigned char style, i, bit;
    unsigned pixels;

    if (kind_now == 0) {
        i = 0x80;
        do {
            table[0] = twice[i >> 4];
            table[256] = twice[i & 15];
            ++table;
        } while (++i != 0x80);
    } else {
        for (style = 0; style != STYLES; ++style) {
            for (i = 0; i != 16; ++i) {
                pixels = 0;
                for (bit = 8; bit; bit >>= 1)
                    pixels = (pixels << 4) | (i & bit ? inks[style] : papers[style]);
                *table_16 = pixels;
                ++table_16;
            }
        }
    }
}

/* The logo is in ink: 15, which has all bits, so any color can be made of it */
static void color_logo_line(unsigned char *line, unsigned char row) {
    unsigned char pairs[16], colors[4], i;

    colors[0] = colors[3] = INK_16;
    colors[1] = diamonds[row / DIAMOND_ROWS];
    colors[2] = LOGO_LINES;
    for (i = 0; i != 16; ++i)
        pairs[i] = colors[i >> 2] << 4 | colors[i & 3];
    color_logo(line + LOGO_COLUMN * 2, logo_colors[row], pairs, LOGO_BYTES);
}

static void draw_line_16(const unsigned char *from, unsigned char *line, unsigned char y) {
    unsigned char start = tint_start[y], color = start >> TINT_SHIFT, bytes, row;

    start &= TINT_START;
    bytes = (tint_end[y] & TINT_END) - start;
    if (color == 0 || bytes != LINE_BYTES)
        spread_16(from, line, TABLES_16 + styles[y] * 16, LINE_BYTES);
    if (color)
        spread_16(from + start, line + start * 4,
                  TABLES_16 + (color == PICKED ? STYLE_PICKED : STYLE_SOFT) * 16, bytes);
    if (logo_top) {
        row = y - logo_top - 1;
        if (row < LOGO_ROWS)
            color_logo_line(line, row);
    }
}

/* The line is spread with only paper and ink: give it its colors */
static void color_line(unsigned char *line, unsigned char y) {
    unsigned char start = tint_start[y], color = start >> TINT_SHIFT, row;

    if (color) {
        start &= TINT_START;
        tint(line + start * 2, (tint_end[y] & TINT_END) - start, color == PICKED ? 0x55 : 0xAA);
    }
    if (logo_top) {
        row = y - logo_top - 1;
        if (row < LOGO_ROWS)
            and_bytes(line + LOGO_COLUMN, logo_colors[row], LOGO_BYTES);
    }
}

void show_changes(void) {
    const unsigned char *from = SHADOW;
    unsigned char *to = SCREEN;
    unsigned char y, bank = SCREEN_BANK, line_size = kind_now ? 160 : 80;

    run_fast();
    BANK_8000 = SCREEN_BANK;
    BANK_A000 = SCREEN_BANK + 1;
    for (y = 0; y != PF_SCREEN_HEIGHT; ++y) {
        if (tint_end[y] & IS_NEW) {
            tint_end[y] &= TINT_END;
            if (kind_now) {
                draw_line_16(from, to, y);
            } else {
                spread(from, to);
                color_line(to, y);
            }
        }
        from += LINE_BYTES;
        to += line_size;
        if (to >= SCREEN + BANK_SIZE) {
            to -= BANK_SIZE;
            ++bank;
            BANK_8000 = bank;
            BANK_A000 = bank + 1;
        }
    }
    BANK_8000 = NEWS_BANK;
    BANK_A000 = COLOR_BASIC;
    run_as_before();
}

void draw_text(int x, unsigned char y, const char *string) {
    pf_draw(x, y, string);
    changed(y, TALLEST_TEXT);
}

const unsigned char *theme_colors(void) {
    return themes + number_now * THEME_SIZE;
}

void screen_colors(unsigned char *colors) {
    const unsigned char *theme = theme_colors();

    memcpy(colors, theme, FEW);
    memcpy(colors + 3, theme + (kind_now ? FEW : 3), COLORS - 3);
}

static void show_colors(void) {
    unsigned char colors[COLORS];

    screen_colors(colors);
    set_colors(colors);
}

void hide(unsigned char color) {
    unsigned char colors[COLORS];

    memset(colors, color, COLORS);
    next_frame();
    set_colors(colors);
}

/* It should be hidden, as the old one's memory is also the new one's */
void change_kind(void) {
    kind_now = kind;
    make_tables();
    changed(0, PF_SCREEN_HEIGHT);
    show_changes();
    next_frame();
    VIDEO_SIZE = kind_now ? SIZE_320X192X16 : SIZE_320X192X4;
    VIDEO_START = START_OF(SCREEN_BANK);
}

void set_screen(unsigned char number) {
    kind = number;
    if (on) {
        hide(*theme_colors());
        change_kind();
        show_colors();
    }
}

void set_colors(const unsigned char *colors) {
    unsigned char i;

    BORDER = colors[0];
    for (i = 0; i != COLORS; ++i)
        PALETTE[i] = colors[i];
}

/* It begins with 4 colors, as the opening needs. That goes on to the kind of screen to have. */
void screen_on(void) {
    find_speed();
    hide(*theme_colors());      /* the text screen is going to have other things in it */
    make_tables();
    memset(tint_start, 0, PF_SCREEN_HEIGHT);
    memset(tint_end, 0, PF_SCREEN_HEIGHT);
    pf_init(SHADOW);
    styled(0, PF_SCREEN_HEIGHT, STYLE_PAGE);
    pf_set_mode(PAGE_MODE);
    show_as_page();
    header("", 0);
    clear_content();
    status("", 0);
    show_changes();

    INIT0 = GIME_MODES;
    VIDEO_MODE = GRAPHICS;
    VIDEO_SIZE = SIZE_320X192X4;
    VERTICAL_SCROLL = 0;
    HORIZONTAL = 0;
    VIDEO_START = START_OF(SCREEN_BANK);
    show_colors();
    on = 1;
}

/* Does not return: BASIC starts again */
void screen_off(void) {
    BANK_8000 = EXTENDED_BASIC;
    BANK_E000 = SUPER_BASIC;
    INIT0 = COCO_2_MODES;
    coldStart();
}

void set_theme(unsigned char number) {
    number_now = number;
    if (on)
        show_colors();
}

/* All but its first and last line, to keep it apart from the bars */
static void swap_item(unsigned char number, unsigned char color) {
    unsigned char top = CONTENT_TOP + number * ITEM_HEIGHT + 1;

    if (number == NO_ITEM)
        return;
    invert_lines(top, ITEM_HEIGHT - 2);
    tinted(0, top, LINE_BYTES, ITEM_HEIGHT - 2, color);
}

void show_as_list(unsigned char selected) {
    unsigned char i, top = CONTENT_TOP;

    if (selected == highlighted)
        return;
    if (highlighted == NO_ITEM) {
        for (i = 0; i != ITEMS; ++i) {
            styled(top, ITEM_HEIGHT, i & 1 ? STYLE_BAND : STYLE_HEADLINE);
            top += ITEM_HEIGHT;
        }
        if (kind_now)
            changed(CONTENT_TOP, CONTENT_BOTTOM - CONTENT_TOP);
    }
    swap_item(highlighted, 0);
    swap_item(selected, PICKED);
    highlighted = selected;
}

void show_as_page(void) {
    highlighted = NO_ITEM;
}
