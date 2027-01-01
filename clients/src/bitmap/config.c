#include "fujinet-fuji.h"
#include "config.h"
#include "fonts.h"
#include "screen.h"

/* The same key as the Mad Pascal client had. That one only has the theme in it. */
#define CREATOR_ID      0xB0C1
#define APP_ID          0x02
#define CONFIG_KEY      0xC0
#ifdef SCREENS
#define KEY_SIZE        3
#else
#define KEY_SIZE        2
#endif

unsigned char theme, font;
static unsigned char saved_theme, saved_font;
#ifdef SCREENS
unsigned char screen_kind;
static unsigned char saved_screen;
#endif
static unsigned char key[MAX_APPKEY_LEN + 2];

void load_config(void) {
    uint16_t count = 0;

    fuji_set_appkey_details(CREATOR_ID, APP_ID, DEFAULT);
#ifdef KEYS_WORK
    if (KEYS_WORK)
#endif
    if (fuji_read_appkey(CONFIG_KEY, &count, key)) {
        if (count >= 1 && key[0] < THEMES)
            theme = saved_theme = key[0];
        if (count >= 2 && key[1] < FONTS)
            font = saved_font = key[1];
#ifdef SCREENS
        if (count >= 3 && key[2] < SCREENS)
            screen_kind = saved_screen = key[2];
#endif
    }
    set_theme(theme);
    set_body_font(font);
#ifdef SCREENS
    set_screen(screen_kind);
#endif
}

static unsigned char change(unsigned char value, signed char step, unsigned char count) {
    value += step;
    if (value == count)
        return 0;
    return value > count ? count - 1 : value;
}

void change_theme(signed char step) {
    theme = change(theme, step, THEMES);
    set_theme(theme);
}

void change_font(signed char step) {
    font = change(font, step, FONTS);
    set_body_font(font);
}

#ifdef SCREENS
void change_screen(signed char step) {
    screen_kind = change(screen_kind, step, SCREENS);
    set_screen(screen_kind);
}
#endif

void save_config(void) {
#ifdef SCREENS
    if (theme == saved_theme && font == saved_font && screen_kind == saved_screen)
        return;
    saved_screen = screen_kind;
    key[2] = screen_kind;
#else
    if (theme == saved_theme && font == saved_font)
        return;
#endif
    /* If this fails, don't make the user wait for it again */
    saved_theme = theme;
    saved_font = font;
#ifdef KEYS_WORK
    if (!KEYS_WORK)
        return;
#endif
    key[0] = theme;
    key[1] = font;
    fuji_set_appkey_details(CREATOR_ID, APP_ID, DEFAULT);
    fuji_write_appkey(CONFIG_KEY, KEY_SIZE, key);
}
