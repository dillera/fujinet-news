#include <peekpoke.h>
#include "platform.h"
#include "strings.h"

#define KERNAL_KIND     0xFF80
#define SX64            0x43
#define VIC_CONTROL     0xD011
#define LINE_HIGH       0x80
#define VIC_LINE        0xD012
#define PAL_LINES       0x20            /* NTSC has up to $106, PAL $137 */
#define C128_SPEED      0xD030          /* a C64 has nothing here */

/* The RAM expansion */
#define REU_COMMAND     0xDF01
#define REU_OURS        0xDF02
#define REU_THEIRS      0xDF04
#define REU_BANK        0xDF06
#define REU_LENGTH      0xDF07
#define REU_CONTROL     0xDF0A
#define STORE           0x90
#define FETCH           0x91

static char name[40];
static unsigned char byte;

static unsigned char is_pal(void) {
    unsigned char now, last = 0;

    while (PEEK(VIC_CONTROL) & LINE_HIGH)
        ;
    while (!(PEEK(VIC_CONTROL) & LINE_HIGH))
        ;
    do {
        now = PEEK(VIC_LINE);
        if (now > last && PEEK(VIC_CONTROL) & LINE_HIGH)
            last = now;
    } while (PEEK(VIC_CONTROL) & LINE_HIGH);
    return last > PAL_LINES;
}

static void reu(unsigned char bank, unsigned char command) {
    POKEW(REU_OURS, (unsigned)&byte);
    POKEW(REU_THEIRS, 0);
    POKE(REU_BANK, bank);
    POKEW(REU_LENGTH, 1);
    POKE(REU_CONTROL, 0);
    POKE(REU_COMMAND, command);
}

static void put_byte(unsigned char bank, unsigned char value) {
    byte = value;
    reu(bank, STORE);
}

static unsigned char get_byte(unsigned char bank) {
    byte = 0;
    reu(bank, FETCH);
    return byte;
}

static unsigned char has_reu(void) {
    unsigned char found;

    POKEW(REU_OURS, 0x55AA);
    found = PEEKW(REU_OURS) == 0x55AA;
    POKEW(REU_OURS, 0xAA55);
    return found && PEEKW(REU_OURS) == 0xAA55;
}

/* Banks of 64K, 0 for 256 of them. It leaves what is in them as it was. */
static unsigned char reu_banks(void) {
    unsigned char first = get_byte(0), bank = 1, other, good;

    do {
        other = get_byte(bank);
        put_byte(bank, 0x5A);
        put_byte(0, 0xA5);
        good = get_byte(bank) == 0x5A && get_byte(0) == 0xA5;
        put_byte(bank, other);
        put_byte(0, first);
        if (!good)
            break;
        bank <<= 1;
    } while (bank);
    return bank;
}

const char *system_name(void) {
    char *end;
    unsigned char banks;

    end = put(name, PEEK(C128_SPEED) != 0xFF ? "C128 as a C64" :
                    PEEK(KERNAL_KIND) == SX64 ? "SX-64" : "Commodore 64");
    end = put(put(end, is_pal() ? ", PAL" : ", NTSC"), ", 64K RAM");
    if (has_reu()) {
        banks = reu_banks();
        end = put(end, " + ");
        if (banks == 0 || banks >= 16)
            put(put_number(end, banks ? banks / 16 : 16), "M");
        else
            put(put_number(end, banks * 64), "K");
    }
    return name;
}
