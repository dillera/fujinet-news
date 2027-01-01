#include <cbm.h>
#include <peekpoke.h>
#include "input.h"

#define JIFFY           0xA2
#define STICK2          0xDC00
#define STICK_BITS      0x1F
#define FIRE            0x10

#define REPEAT_DELAY    16      /* jiffies before the joystick repeats */
#define LONG_PRESS      50      /* jiffies of fire that mean back */

/* PETSCII, in which our strings are not */
#define K_STOP          0x03
#define K_RETURN        0x0D
#define K_DOWN          0x11
#define K_DELETE        0x14
#define K_RIGHT         0x1D
#define K_SPACE         0x20
#define K_QUESTION      0x3F
#define K_C             0x43
#define K_H             0x48
#define K_I             0x49
#define K_Q             0x51
#define K_S             0x53
#define K_ARROW         0x5F    /* the key where others have ESC */
#define K_F1            0x85
#define K_SHIFT_RETURN  0x8D
#define K_UP            0x91
#define K_LEFT          0x9D
#define K_SHIFT_SPACE   0xA0
#define SHIFTED         0x80    /* letters have this more */

static unsigned char delay;

static unsigned char read_key(void) {
    unsigned char key = cbm_k_getin();

    if (key >= K_C + SHIFTED && key <= K_S + SHIFTED)
        key -= SHIFTED;
    switch (key) {
        case K_STOP:
        case K_ARROW:
        case K_DELETE:
        case K_Q:            return I_QUIT;
        case K_RETURN:
        case K_SHIFT_RETURN: return I_ENTER;
        case K_SPACE:
        case K_SHIFT_SPACE:  return I_SPACE;
        case K_UP:           return I_UP;
        case K_DOWN:         return I_DOWN;
        case K_LEFT:         return I_LEFT;
        case K_RIGHT:        return I_RIGHT;
        case K_H:
        case K_QUESTION:     return I_HELP;
        case K_S:            return I_SETTINGS;
        case K_I:            return I_INFO;
        case K_C:
        case K_F1:           return I_THEME;
    }
    return I_NONE;
}

static unsigned char read_stick(unsigned char stick) {
    if (stick & 1) return I_UP;
    if (stick & 2) return I_DOWN;
    if (stick & 4) return I_LEFT;
    if (stick & 8) return I_RIGHT;
    return I_NONE;
}

unsigned char get_input(void) {
    unsigned char fire = 0;     /* jiffies it has been down */
    unsigned char result, now, stick;

    for (;;) {
        now = PEEK(JIFFY);
        while (now == PEEK(JIFFY))
            ;
        result = read_key();
        if (result != I_NONE)
            return result;

        stick = ~PEEK(STICK2) & STICK_BITS;
        if (stick & FIRE) {
            if (fire != 255)
                ++fire;
        } else if (fire) {
            return fire > LONG_PRESS ? I_QUIT : I_ENTER;
        }

        result = read_stick(stick);
        if (result == I_NONE) {
            delay = 0;
        } else if (delay) {
            --delay;
        } else {
            delay = REPEAT_DELAY;
            return result;
        }
    }
}
