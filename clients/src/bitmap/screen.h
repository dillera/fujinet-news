/* The screen: a bar on top, a content area that is seven headlines or a page, and a bar at the
   bottom. It has 192 lines on every machine; platform.h says how wide they are. */
#ifndef SCREEN_H
#define SCREEN_H

/* Each machine's own:
     WIDTH, PIXELS          of a line, and in a byte
     LINE_BYTES             in a line
     INK, PAPER             bytes with text's pixels, and the background's
     PAGE_MODE, BOX_MODE    pf_set_mode for the page, and for a box that stands out
     BAR_MODE, BAR_PAPER    the same for the bars
     THEMES, THEME_LABEL    how many, and what to call them
     FEW_FONTS              defined if there is only room for Helvetica
     ROM_FONT               1 if there is a font in ROM to use, or 0. Then also ROM_FONT_NAME,
                            ROM_FONT_SIZE and MAKE_ROM_FONT(room)
     MONO_FONTS             defined if there are the fonts with a fixed width too
     SCREENS, screen_names  how many kinds of screen to choose from, if there is a choice
     NEWLINE, NEWLINE_CHAR  what propfont starts a new line at, which isn't always '\n'
     PAGE_GAP               lines between the bar and a page's text
     busy(on)               shows that it is waiting for the network
     ENTER_KEY, BACK_KEY    what those keys are called
     CELL_WIDTH, CELLS_LEFT, TITLE_X    where things go in the menu
     READ_NEWS              network_read, or what to call in its place
     CLIENT_NAME            what the server's statistics call it: see ../server.h
     LOST_FUJINET, NO_FUJINET, OPEN_NEWS, CLOSE_NEWS, KEYS_WORK
                            only if fujinet-lib isn't enough: see news.c, main.c and config.c
     PART_MOST              characters to ask for at a time, if that is less than memory has room for
     HELP_X, HELP_ROWS      the help page
     SHADOWED               defined if what is drawn only shows after show_changes()
     COLORED                defined if what is drawn has colors apart from its pixels. SHADOWED
                            has that too.
     draw_text, FILL_LINES  how to draw on the screen, if it takes more than propfont
     OPENING                what to do once, after the menu is first shown, if anything
     SYSTEM                 the machine it runs on and its memory, if the Info page shows it
     ORIGINAL_NOTE          more on where the program comes from, if there is any */
#include "platform.h"

/* Where things go, for machines whose platform.h doesn't say so */
#ifndef BAR_TEXT
#define BAR_TEXT(top)   ((top) + 1)     /* in the bar that starts there */
#endif
#ifndef CELLS_TOP
#define CELLS_TOP       104
#define CELL_HEIGHT     20
#define CELL_BOX        16
#endif
#ifndef MENU_LOGO_TOP
#define MENU_LOGO_TOP   24
#define INFO_LOGO_TOP   134
#define CALL_TOP        150
#endif
#ifndef BODY_TOP
#define BODY_TOP(y)     (y)
#endif

#define MARGIN          6       /* left and right of all text */
#define TEXT_WIDTH      (WIDTH - 2 * MARGIN)

#define BAR_HEIGHT      12
#define ITEMS           7
#define ITEM_HEIGHT     24
#define CONTENT_TOP     BAR_HEIGHT
#define CONTENT_BOTTOM  (CONTENT_TOP + ITEMS * ITEM_HEIGHT)
#define STATUS_TOP      CONTENT_BOTTOM

#define NO_ITEM         0xFF

/* in cc65/data.s and cmoc/fonts.asm, and the folders next to those */
extern const unsigned char font_body[], font_bold[], font_small[], font_times[],
                           font_schoolbook[], font_cherry[], font_departure[], font_courier[],
                           font_logo[];

/* In each machine's screen.c */
extern const char *const theme_names[THEMES];
void screen_on(void);
void screen_off(void);
void set_theme(unsigned char number);
#ifdef SCREENS
extern const char *const screen_names[SCREENS];
void set_screen(unsigned char number);
#endif
/* Show the content as items of a list, one of them highlighted, or as a page (NO_ITEM) */
void show_as_list(unsigned char selected);
void show_as_page(void);
/* Memory for the news, and its size. 0 if there isn't enough, after saying so. */
char *news_memory(unsigned *size);

/* Draw with propfont, and with SHADOWED, remember which lines are new. It is for whoever writes
   to the screen to say so with changed, and for whoever waits to call show_changes. */
#ifdef SHADOWED
#define TALLEST_TEXT    16
void changed(unsigned char top, unsigned char lines);
void show_changes(void);
void draw_text(int x, unsigned char y, const char *string);
#else
#define changed(top, lines)
#define show_changes()
#ifndef draw_text
#define draw_text(x, y, string) pf_draw(x, y, string)
#endif
#endif

#if defined(SHADOWED) || defined(COLORED)
/* Add colors: to what is ink in a part of the screen, and to the logo */
#define TINT_PICKED     1
#define TINT_BAR        2
void tinted(unsigned char column, unsigned char top, unsigned char bytes, unsigned char lines,
            unsigned char color);
void logo_shown(unsigned char top);                 /* 0: no more */
/* and, if there are enough of them, to all text in some lines, until the content is cleared */
#define STYLE_PAGE      0
#define STYLE_TITLE     1
#define STYLE_SMALL     2
void styled(unsigned char top, unsigned char lines, unsigned char style);
#else
#define tinted(column, top, bytes, lines, color)
#define logo_shown(top)
#define styled(top, lines, style)
#endif

/* In draw.c. Fill lines of the screen from byte column to column + bytes with ink or paper. */
void fill(unsigned char column, unsigned char top, unsigned char bytes, unsigned char lines,
          unsigned char ink);
void clear_content(void);
void text(int x, unsigned char y, const void *font, const char *string);
/* Text in the middle of a box, which stands out if it is selected */
void box(unsigned char column, unsigned char top, unsigned char bytes, unsigned char lines,
         const char *string, unsigned char selected);
/* The bars: a new text on the left, and one on the right (0: none) */
void header(const char *left, const char *right);
void status(const char *left, const char *right);
void draw_logo(int x, unsigned char top);

#endif
