/* The fonts that articles can have */
#ifndef FONTS_H
#define FONTS_H

#include "platform.h"

/* platform.h defines FEW_FONTS if there is no room for Times and Schoolbook, and MONO_FONTS if
   there are the ones with a fixed width */
#ifdef FEW_FONTS
#define SERIF_FONTS     0
#else
#define SERIF_FONTS     2
#endif
#ifdef MONO_FONTS
#define FIXED_FONTS     3
#else
#define FIXED_FONTS     0
#endif
#define FIRST_FIXED     (3 + SERIF_FONTS + ROM_FONT)
#define FONTS           (FIRST_FIXED + FIXED_FONTS)

extern const char *const font_names[FONTS];

/* The one in use, and its height and distance between lines */
extern const unsigned char *body_font;
extern unsigned char body_height, body_spacing;

/* 1 if its width is fixed, for set_fixed: propfont wraps those faster, but no others */
#if FIXED_FONTS
extern unsigned char body_fixed;
#define set_fixed(fixed) pf_set_fixed(fixed)
#else
#define set_fixed(fixed)
#endif

/* Not while there is news in memory: some of the fonts take some of its place */
void set_body_font(unsigned char number);

#endif
