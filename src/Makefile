CC ?= cc
CFLAGS ?= -Os -Wall -Wextra
ppp-disconnect: ppp-disconnect.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -o $@ $< $(LDFLAGS)
clean:
	rm -f ppp-disconnect
.PHONY: clean
