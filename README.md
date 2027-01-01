# FujiNet News Reader
This repo contains the server and client code for reading new via the FujiNet and a supported 8 bit computer.


## Server
`server-2027-python` is the one that the clients use from version 1.5 on: in Python, for Cloudflare Workers. See
[its README](server-2027-python/README.md). `server` has the one before it, in PHP.


## Clients

### Atari
Client using CC65, with proportional fonts. See [its README](clients/src/bitmap/README.md).
After the original client, written in Mad Pascal by bocianu.

### CBM
Clients using CC65

### Apple
Client using CC65, with proportional fonts. It shares most of its code with the Atari's.

### COCO
Clients using cmoc: one with proportional fonts for the CoCo 3, and the CoCo 1 and 2 with
32K or 64K, which shares its code with the Atari and Apple ones, and a text one. The disk has all of
them, and starts the right one.

### ADAM
Client using z80 magic

 
