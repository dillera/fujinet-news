/* What tools/pack.py made smaller */
#ifndef UNPACK_H
#define UNPACK_H

#define unpacked_size(packed) ((packed)[0] + ((unsigned)(packed)[1] << 8))

void unpack(const unsigned char *packed, unsigned char *room);

#endif
