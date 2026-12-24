CC ?= cc
CFLAGS ?= -Os -Wall -Wextra
all: ppp-disconnect ike-archive

ppp-disconnect: ppp-disconnect.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -o $@ $< $(LDFLAGS)
ike-archive: archive.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -o $@ $< $(LDFLAGS) -lcrypto

clean:
	rm -f ppp-disconnect ike-archive
.PHONY: all clean
