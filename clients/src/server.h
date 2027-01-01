/* The news server, for all clients: see server-2027-python. intv/Makefile and astrocade/build.sh read
   this too. */
#ifndef SERVER_H
#define SERVER_H

#include "version.h"

#define SERVER_HOST     "fujinews.concert-log-infra.workers.dev"
#define SERVER_PATH     "/news.php"

/* What a client tells the server about itself, for its statistics. The server has a list of the names:
   PLATFORMS in usage.py. */
#define CLIENT_IS(name) "m=" name "-" VERSION

#endif
