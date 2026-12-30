#include <apple2.h>
#include <peekpoke.h>
#include "platform.h"
#include "strings.h"

/* ProDOS looked at the memory when it started. We need it, so there are at least 64K. */
#define MACHINE_ID      0xBF98
#define MEMORY_BITS     0x30
#define HAS_128K        0x30

static char name[36];

const char *system_name(void) {
    const char *model;
    unsigned char type = get_ostype();
    char *end;

    switch (type) {
        case APPLE_II:
            model = "II";
            break;
        case APPLE_IIPLUS:
            model = "II+";
            break;
        case APPLE_IIIEM:
            model = "III, as an Apple II+";
            break;
        case APPLE_IIE:
            model = "IIe";
            break;
        case APPLE_IIEENH:
            model = "IIe enhanced";
            break;
        case APPLE_IIECARD:
            model = "IIe Card";
            break;
        case APPLE_IIC:
        case APPLE_IIC35:
        case APPLE_IICEXP:
        case APPLE_IICREV:
            model = "IIc";
            break;
        case APPLE_IICPLUS:
            model = "IIc Plus";
            break;
        default:
            model = type & APPLE_IIGS ? "IIgs" : "II";
    }
    end = put(put(put(name, "Apple "), model), ", ");
    /* A IIgs has more than ProDOS 8 knows of, so show the version of its ROM instead */
    if (type & APPLE_IIGS)
        put_number(put(end, "ROM "), type & 0x0F);
    else
        put(end, (PEEK(MACHINE_ID) & MEMORY_BITS) == HAS_128K ? "128K RAM" : "64K RAM");
    return name;
}
