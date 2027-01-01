#include <peekpoke.h>
#include <string.h>
#include "propfont.h"
#include "screen.h"

/* The VIC-II sees $C000-$FFFF. The bitmap is under the KERNAL. */
#define COLORS          ((unsigned char *)0xCC00)
#define BITMAP          ((unsigned char *)0xE000)
#define CELL            8
#define CELL_ROWS       25
#define CELLS           (CELL_ROWS * LINE_BYTES)

#define VIC_CONTROL     0xD011
#define BITMAP_ON       0x3B
#define BITMAP_OFF      0x2B
#define VIC_CONTROL2    0xD016
#define ONE_COLOR       0x08
#define VIC_MEMORY      0xD018
#define COLORS_BITMAP   0x38            /* $0C00 and $2000 from where it starts to see */
#define VIC_BORDER      0xD020
#define CIA_BANK        0xDD00
#define BANK_BITS       0x03            /* all 0 for the last 16K */

#define NEWS_SIZE       6144

/* in bank.s */
void catch_nmi(void);
void restart(void);

/* What a cell is for, which says what colors it gets */
enum { PAGE, PICKED, BAR, TITLE, SMALL, ITEM, ITEM2, SELECTED, LOGO, KINDS = LOGO + 4 };

struct theme {
    unsigned char border;
    unsigned char colors[KINDS];    /* ink * 16 + paper. PICKED is filled with ink. */
};

static const struct theme themes[THEMES] = {
    { 0x06, { 0x16, 0x76, 0x0E, 0x76, 0x36, 0x16, 0x1B, 0x61, 0x86, 0xA6, 0x76, 0x16 } },
    { 0x00, { 0xF0, 0xF0, 0x1B, 0x10, 0xC0, 0xF0, 0xC0, 0x0F, 0x20, 0x80, 0xA0, 0x70 } },
    { 0x0F, { 0x01, 0x61, 0x1B, 0x61, 0xB1, 0x01, 0x0F, 0x16, 0x21, 0x21, 0x81, 0x81 } },
    { 0x00, { 0xD0, 0xD0, 0x05, 0x10, 0x50, 0xD0, 0x50, 0x0D, 0x50, 0xD0, 0xD0, 0x50 } },
    { 0x00, { 0x70, 0x70, 0x08, 0x10, 0x80, 0x70, 0x80, 0x07, 0x90, 0x80, 0x70, 0x80 } }
};

const char *const theme_names[THEMES] = { "Blue", "Night", "Paper", "Green", "Amber" };

static const struct theme *theme = themes;
static unsigned char kinds[CELLS];
static unsigned char listed;            /* the content is a list */
static char news[NEWS_SIZE];

char *news_memory(unsigned *size) {
    *size = sizeof news;
    return news;
}

static void mark(unsigned char column, unsigned char row, unsigned char columns,
                 unsigned char rows, unsigned char kind) {
    unsigned at = row * LINE_BYTES + column;
    unsigned char color = theme->colors[kind];

    for (; rows; --rows) {
        memset(kinds + at, kind, columns);
        memset(COLORS + at, color, columns);
        at += LINE_BYTES;
    }
}

static unsigned char row_of(unsigned char line) {
    return (line + TOP_LINE) / CELL;
}

void screen_on(void) {
    POKE(VIC_CONTROL, BITMAP_OFF & 0xEF);
    catch_nmi();
    memset(BITMAP, 0, CELLS * CELL);
    mark(0, 0, LINE_BYTES, CELL_ROWS, PAGE);
    POKE(VIC_BORDER, theme->border);
    pf_init(BITMAP);
    POKE(CIA_BANK, PEEK(CIA_BANK) & ~BANK_BITS);
    POKE(VIC_MEMORY, COLORS_BITMAP);
    POKE(VIC_CONTROL2, ONE_COLOR);
    header("", 0);
    status("", 0);
    POKE(VIC_CONTROL, BITMAP_ON);
}

void screen_off(void) {
    restart();
}

/* Writing always goes to the RAM, so the KERNAL can stay */
void fill_lines(unsigned char column, unsigned char top, unsigned char bytes,
                unsigned char lines, unsigned char value) {
    unsigned char *to;
    unsigned char i;

    top += TOP_LINE;
    while (lines) {
        to = pf_line(top) + column * CELL;
        if (top % CELL == 0 && lines >= CELL) {
            memset(to, value, bytes * CELL);
            top += CELL;
            lines -= CELL;
        } else {
            for (i = bytes; i; --i) {
                *to = value;
                to += CELL;
            }
            ++top;
            --lines;
        }
    }
}

void set_theme(unsigned char number) {
    unsigned i;

    theme = &themes[number];
    POKE(VIC_BORDER, theme->border);
    for (i = 0; i != CELLS; ++i)
        COLORS[i] = theme->colors[kinds[i]];
}

static void mark_item(unsigned char number, unsigned char kind) {
    mark(0, row_of(CONTENT_TOP) + number * (ITEM_HEIGHT / CELL), LINE_BYTES, ITEM_HEIGHT / CELL,
         kind);
}

void show_as_list(unsigned char selected) {
    unsigned char i;

    listed = 1;
    for (i = 0; i != ITEMS; ++i)
        mark_item(i, i == selected ? SELECTED : i & 1 ? ITEM2 : ITEM);
}

/* The colors are part of what is drawn */
void show_as_page(void) {
    listed = 0;
}

void tinted(unsigned char column, unsigned char top, unsigned char bytes, unsigned char lines,
            unsigned char color) {
    if (lines < CELL)                   /* a rule */
        return;
    if (color == 0 && listed)
        show_as_list(NO_ITEM);
    else
        mark(column, row_of(top), bytes, (lines + CELL - 1) / CELL,
             color == TINT_PICKED ? PICKED : color == TINT_BAR ? BAR : PAGE);
}

void styled(unsigned char top, unsigned char lines, unsigned char style) {
    unsigned char row = row_of(top);

    if (style != STYLE_PAGE)            /* clearing it did that */
        mark(0, row, LINE_BYTES, row_of(top + lines - 1) - row + 1,
             style == STYLE_TITLE ? TITLE : SMALL);
}

#define LOGO_COLUMN     2
#define LOGO_COLUMNS    14

void logo_shown(unsigned char top) {
    unsigned char i;

    if (top)
        for (i = 0; i != 4; ++i)
            mark(LOGO_COLUMN, row_of(top) + i, LOGO_COLUMNS, 1, LOGO + i);
}

/* Fill the bar at the bottom as the news comes in */
void show_progress(unsigned got, unsigned of) {
    mark(0, row_of(STATUS_TOP), got >= of ? LINE_BYTES : got / (of / LINE_BYTES + 1), 2, SELECTED);
}
