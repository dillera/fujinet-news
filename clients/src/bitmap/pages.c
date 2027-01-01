#include "propfont.h"
#include "config.h"
#include "fonts.h"
#include "input.h"
#include "pages.h"
#include "reader.h"
#include "screen.h"
#include "../version.h"

#define LEFT            (MARGIN + 6)

/* The box that calls out FujiNet.online, in bytes */
#define CALL_COLUMN     (134 / PIXELS)
#define CALL_BYTES      (98 / PIXELS)

/* The makefiles define GIT_VERSION: the commit, with a * if there were changes since */

struct row {
    const char *name, *text;
};

static void rows(const struct row *row, unsigned char count, unsigned char y, int x) {
    for (; count; --count) {
        text(LEFT, y, font_bold, row->name);
        text(x, y, font_body, row->text);
        y += 18;
        ++row;
    }
}

static void start(const char *name) {
    show_as_page();
    clear_content();
    header(name, 0);
}

static void finish(void) {
    status("Press a key to continue", 0);
    get_input();
}

static const struct row help[] = { HELP_ROWS };

void show_help(void) {
    start("Help");
    rows(help, sizeof help / sizeof help[0], 24, HELP_X);
    finish();
}

#if FIXED_FONTS
#define FONT_FAMILIES   "Adobe's, from the X Window System"
#define FONT_NOTE       "Cherry by camille, Departure Mono by Helena Zhang"
#elif SERIF_FONTS
#define FONT_FAMILIES   "Adobe Helvetica, Times, Schoolbook"
#else
#define FONT_FAMILIES   "Adobe Helvetica"
#endif
#ifndef FONT_NOTE
#define FONT_NOTE       "from the X Window System"
#endif

static const struct row info[] = {
    { "Version",  VERSION ",  commit " GIT_VERSION },
    { "Text",     "propfont " PF_VERSION " by Noah Burney" },
    { "Fonts",    FONT_FAMILIES },
    { "Original", "Mad Pascal client by bocianu" }
};

/* One more row makes them closer together */
#ifdef SYSTEM
#ifndef INFO_TOP
#define INFO_TOP        14
#endif
#define INFO_GAP        14
#define TEXT_Y          (INFO_TOP + 2 * INFO_GAP)
#else
#define INFO_TOP        18
#define INFO_GAP        18
#define TEXT_Y          (INFO_TOP + INFO_GAP)
#endif
#define NOTE_GAP        12
#define FONTS_Y         (TEXT_Y + NOTE_GAP + INFO_GAP)
#define ORIGINAL_Y      (FONTS_Y + NOTE_GAP + INFO_GAP)
#define INFO_X          76

void show_info(void) {
    start("Info");
    rows(info, 1, INFO_TOP, INFO_X);
#ifdef SYSTEM
    text(LEFT, INFO_TOP + INFO_GAP, font_bold, "System");
    text(INFO_X, INFO_TOP + INFO_GAP, font_body, SYSTEM);
#endif
    rows(info + 1, 1, TEXT_Y, INFO_X);
    text(INFO_X, TEXT_Y + NOTE_GAP, font_small, "github.com/nwah/propfont,  MIT License");
    rows(info + 2, 1, FONTS_Y, INFO_X);
    text(INFO_X, FONTS_Y + NOTE_GAP, font_small, FONT_NOTE);
    rows(info + 3, 1, ORIGINAL_Y, INFO_X);
#ifdef ORIGINAL_NOTE
    text(INFO_X, ORIGINAL_Y + NOTE_GAP, font_small, ORIGINAL_NOTE);
#endif

    fill(0, 122, LINE_BYTES, 1, 1);
    draw_logo(16, INFO_LOGO_TOP);
    text(CALL_COLUMN * PIXELS, INFO_LOGO_TOP + 3, font_body, "All made possible by");
    box(CALL_COLUMN, CALL_TOP, CALL_BYTES, 16, "FujiNet.online", 1);
    finish();
}

/* The settings: a box for each value, and below them an article to try it on */
#define BOX_COLUMN      9
#ifndef BOX_HEIGHT
#define BOX_HEIGHT      14
#endif
#define LABEL_TEXT      ((BOX_HEIGHT - 10) / 2)
#ifdef SCREENS
#define ROWS            3
#define BOX_BYTES       19
#define FONT_ROW        14
#define COLORS_ROW      29
#define SCREEN_ROW      44
#define RULE            60
#define SAMPLE_TOP      63
#else
#define ROWS            2
#define BOX_BYTES       16
#ifndef FONT_ROW
#define FONT_ROW        16
#define COLORS_ROW      32
#define RULE            50
#define SAMPLE_TOP      54
#endif
#endif

static const char sample[] =
    "Your news will look like this. The quick brown fox jumps over the lazy dog, while 64K "
    "of memory was \"more than enough\" in 1983." NEWLINE
    "Pack my box with five dozen liquor jugs! How quickly daft jumping zebras vex: 0123456789, "
    "(50%) & $2,000." NEWLINE
    "Sphinx of black quartz, judge my vow. A good typeface is easy to read for a whole page, "
    "so pick the one that you like best.";

static void draw_settings(unsigned char row) {
    box(BOX_COLUMN, FONT_ROW, BOX_BYTES, BOX_HEIGHT, font_names[font], row == 0);
    box(BOX_COLUMN, COLORS_ROW, BOX_BYTES, BOX_HEIGHT, theme_names[theme], row == 1);
#ifdef SCREENS
    box(BOX_COLUMN, SCREEN_ROW, BOX_BYTES, BOX_HEIGHT, screen_names[screen_kind], row == 2);
#endif
}

static void draw_sample(void) {
    fill(0, SAMPLE_TOP, LINE_BYTES, CONTENT_BOTTOM - SAMPLE_TOP, 0);
    text(MARGIN, SAMPLE_TOP, font_bold, "News Readers Get a Choice of Fonts");
    styled(SAMPLE_TOP, 12, STYLE_TITLE);
    draw_body(sample, SAMPLE_TOP + 16);
}

void show_settings(void) {
    unsigned char row = 0;
    signed char step;

    start("Settings");
    status("UP, DOWN: choose    LEFT, RIGHT: change", BACK_KEY " done");
    text(LEFT, FONT_ROW + LABEL_TEXT, font_bold, "Font");
    text(LEFT, COLORS_ROW + LABEL_TEXT, font_bold, THEME_LABEL);
#ifdef SCREENS
    text(LEFT, SCREEN_ROW + LABEL_TEXT, font_bold, "Screen");
#endif
    fill(0, RULE, LINE_BYTES, 1, 1);
    draw_settings(row);
    draw_sample();
    /* No continue in the switch: cmoc 0.1.97 leaves it out, and goes on with the next case */
    for (;;) {
        step = 0;
        switch (get_input()) {
            case I_QUIT:
            case I_ENTER:
                status("Saving...", 0);
                show_changes();
                save_config();
                return;
            case I_UP:
                row = row == 0 ? ROWS - 1 : row - 1;
                draw_settings(row);
                break;
            case I_DOWN:
                row = row == ROWS - 1 ? 0 : row + 1;
                draw_settings(row);
                break;
            case I_THEME:
                change_theme(1);
                show_as_page();
                draw_settings(row);
                break;
            case I_LEFT:
                step = -1;
                break;
            case I_RIGHT:
            case I_SPACE:
                step = 1;
                break;
        }
        if (step != 0) {
            if (row == 0) {
                change_font(step);
                draw_settings(row);
                draw_sample();
#ifdef SCREENS
            } else if (row == 2) {
                change_screen(step);
                draw_settings(row);
#endif
            } else {
                change_theme(step);
                show_as_page();
                draw_settings(row);
            }
        }
    }
}
