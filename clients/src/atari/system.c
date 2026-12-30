#include <peekpoke.h>
#include "platform.h"
#include "strings.h"

/* The version of the OS in ROM says which machine it was made for. That is only a guess at the one
   this is: some were sold with another's, and it can be replaced. But only the 130XE had 128K. */
#define KEY_CLICK       0xFCD8          /* $A2 on the 400 and 800 */
#define OLD_OS          0xA2
#define PRODUCT         0xFFF1          /* 1: the 1200XL */
#define REVISION        0xFFF7

#define BANK_K          16

/* in banks.s */
unsigned char extra_banks(void);

static char name[32];

void find_system(void) {
    const char *model;
    unsigned memory = 64;

    if (PEEK(KEY_CLICK) == OLD_OS) {
        model = "400/800";
        memory = 48;                    /* the most it can have, and what we need */
    } else {
        memory += extra_banks() * BANK_K;
        if (PEEK(PRODUCT) == 1) {
            model = "1200XL";
        } else if (memory == 128) {
            model = "130XE";
        } else {
            switch (PEEK(REVISION)) {
                case 1:
                    model = "600XL";
                    break;
                case 2:
                    model = "800XL";
                    break;
                case 3:
                    model = memory == 64 ? "65XE" : "130XE";    /* that with an expansion */
                    break;
                case 4:
                    model = "XEGS";
                    break;
                default:
                    model = "XL/XE";
            }
        }
    }
    put(put_number(put(put(put(name, "Atari "), model), ", "), memory), "K RAM");
}

const char *system_name(void) {
    return name;
}
