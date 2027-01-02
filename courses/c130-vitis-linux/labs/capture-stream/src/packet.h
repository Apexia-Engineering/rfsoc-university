/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * One packet of a capture stream: 32 bytes of header, then up to 360 complex samples of 16 + 16
 * bits. Everything is little-endian. The same packet goes over UDP, one for each datagram, and
 * over TCP, one after the other.
 *
 * 360 samples make 1440 bytes. With the header that is 1472, the most that fits into one
 * standard Ethernet frame behind the IPv4 and UDP headers.
 */
#ifndef PACKET_H
#define PACKET_H

#include <stdint.h>

#define CAP_MAGIC	0x31504143u	/* "CAP1" */
#define CAP_SAMPLES	360u
#define CAP_LOST	1u		/* flag: samples were lost before this packet, at the source */

struct cap_header {
	uint32_t magic;
	uint16_t header_bytes;		/* 32. A later version may be longer: skip what you do not know */
	uint16_t flags;
	uint32_t seq;			/* counts packets, and wraps after 2^32 */
	uint32_t samples;		/* complex samples in this packet */
	uint64_t first;			/* number of the first one, from the start of the stream. Never wraps */
	uint64_t start_ns;		/* UTC of sample 0, set once. Time of a sample = start_ns + first / rate */
};

_Static_assert(sizeof(struct cap_header) == 32, "the header is 32 bytes on every machine");

#endif
