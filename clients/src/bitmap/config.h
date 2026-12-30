/* The color theme and the font, which the FujiNet remembers in an app key */
#ifndef CONFIG_H
#define CONFIG_H

/* These say what is in use, and change it by one, up or down */
#include "platform.h"

extern unsigned char theme, font;
#ifdef SCREENS
extern unsigned char screen_kind;
void change_screen(signed char step);
#endif
void change_theme(signed char step);
void change_font(signed char step);

void load_config(void);
/* Write them if they changed. This can take a while. */
void save_config(void);

#endif
