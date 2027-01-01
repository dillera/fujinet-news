/* The FujiNet on the serial bus. Its firmware changed after version 1.6.1: since then all commands
   are packets on channel 15, which is what fujinet-lib 5 sends. Before, a URL was opened as a file,
   and the commands were text. Neither of them understands the other. */
#include <cbm.h>
#include "fujinet-network.h"
#include "platform.h"

#define NETWORK         16
#define COMMANDS        15
#define DATA            2

/* Asks for the state of the network device. Packets are answered with a 0 or a 1 first, and
   anything else with text. */
static unsigned char hello[] = { 0x01, 0x53 };
#define LEAST_TEXT      0x20

/* In text, capitals being PETSCII's small letters: to have that state for the data channel as four
   bytes, and to go back to an answer in text. Packets have other lengths, so those are ignored. */
#define GET_STATUS      "STATUSB,2"
#define TEXT_STATUS     "STATUS,0"
#define HAS_MODE        0x01            /* before a URL: then come the mode and translation */
#define NAME_START      3
#define END_OF_FILE     136
#define NO_ERROR        1

#define CHUNK           256

/* in screen.c */
void show_progress(unsigned got, unsigned of);

/* in fujinet-lib: cbm_open for a name with any bytes in it */
unsigned char fuji_cbm_open(unsigned char file, unsigned char device, unsigned char channel,
                            unsigned char length, unsigned char *name);

static struct {
    unsigned avail;
    unsigned char connected, error;
} state;

unsigned char old_firmware;
const char *no_fujinet = "There is no FujiNet";
static unsigned char name[NAME_START + 128];

unsigned char find_fujinet(void) {
    unsigned char answer[6];
    int length = 0;

    if (cbm_open(COMMANDS, NETWORK, COMMANDS, TEXT_STATUS) == 0 &&
        cbm_write(COMMANDS, hello, sizeof hello) == sizeof hello)
        length = cbm_read(COMMANDS, answer, sizeof answer);
    cbm_close(COMMANDS);
    if (length <= 0)
        return 0;
    old_firmware = answer[0] >= LEAST_TEXT;
    /* For some months in 2026 it had packets, but the answers didn't start with the 0 or 1 */
    if (!old_firmware && length == sizeof state) {
        no_fujinet = "The FujiNet's firmware needs an update";
        return 0;
    }
    return 1;
}

unsigned char open_news(const char *url) {
    unsigned char length = NAME_START;

    /* The firmware turns PETSCII into ASCII */
    while (*url)
        name[length++] = petscii(*url++);
    name[length] = 0;
    if (!old_firmware)
        return network_open((char *)name + NAME_START, OPEN_MODE_HTTP_GET, OPEN_TRANS_NONE);

    /* This one doesn't know the N: in front */
    name[2] = HAS_MODE;
    name[3] = OPEN_MODE_HTTP_GET;
    name[4] = OPEN_TRANS_NONE;
    cbm_open(COMMANDS, NETWORK, COMMANDS, "");
    return fuji_cbm_open(DATA, NETWORK, DATA, length - 2, name + 2) == 0 ?
           FN_ERR_OK : FN_ERR_IO_ERROR;
}

static unsigned char get_state(void) {
    return cbm_write(COMMANDS, GET_STATUS, sizeof GET_STATUS - 1) == sizeof GET_STATUS - 1 &&
           cbm_read(COMMANDS, &state, sizeof state) == sizeof state;
}

/* Returns less than 0 if it went wrong, and 0 at the end. The FujiNet takes 2K at a time from the
   network, and then calls that the end even if it still has them. So only ask when there are none. */
static int read_file(unsigned char *to, unsigned size) {
    int length;

    while ((length = cbm_read(DATA, to, size)) == 0) {
        if (!get_state())
            return -FN_ERR_IO_ERROR;
        if (state.error != NO_ERROR && state.error != END_OF_FILE)
            return -FN_ERR_IO_ERROR;
        if (state.avail == 0 && (state.error == END_OF_FILE || !state.connected))
            break;
    }
    return length;
}

/* In small parts, to show how far it is */
int read_news(const char *url, unsigned char *to, unsigned size) {
    unsigned got = 0, all = 0, part;
    int length;

    (void)url;
    if (old_firmware && get_state())
        all = state.avail;
    while (got != size) {
        part = size - got > CHUNK ? CHUNK : size - got;
        if (old_firmware) {
            length = read_file(to + got, part);
        } else {
            length = network_read_nb((char *)name + NAME_START, to + got, part);
            if (length > 0 && all < got + nw_status.avail)
                all = got + nw_status.avail;
        }
        if (length < 0 && got == 0)
            return length;
        if (length <= 0)
            break;
        got += length;
        show_progress(got, all);
    }
    return got;
}

void close_news(const char *url) {
    (void)url;
    if (old_firmware) {
        cbm_close(DATA);
        cbm_close(COMMANDS);
    } else {
        network_close((char *)name + NAME_START);
    }
}
