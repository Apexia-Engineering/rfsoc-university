/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 *   sender udp|tcp HOST PORT [-n PACKETS] [-r MSPS] [-s FIRST_SEQ]
 *
 * Streams complex samples. Here they are a ramp, so that the receiver can check every one: I is
 * the low half of the sample number and Q the next 16 bits. On a board, replace next_samples()
 * with a pointer into the DMA buffer.
 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <netdb.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>

#include "packet.h"

#define BATCH 16u			/* packets for each system call */

static void next_samples(int16_t *iq, uint64_t first, unsigned count)
{
	for (unsigned i = 0; i < count; i++) {
		iq[2 * i] = (int16_t)(first + i);
		iq[2 * i + 1] = (int16_t)((first + i) >> 16);
	}
}

static uint64_t now(clockid_t which)
{
	struct timespec t;

	clock_gettime(which, &t);
	return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec;
}

/* TCP may take part of what it is given. Keep going until all of it is gone. */
static int send_all(int fd, struct iovec *v, int count)
{
	while (count) {
		ssize_t n = writev(fd, v, count);

		if (n < 0 && errno == EINTR)
			continue;
		if (n < 0)
			return -1;
		while (count && (size_t)n >= v->iov_len) {
			n -= (ssize_t)v->iov_len;
			v++;
			count--;
		}
		if (count) {
			v->iov_base = (char *)v->iov_base + n;
			v->iov_len -= (size_t)n;
		}
	}
	return 0;
}

static int connect_to(const char *host, const char *port, int tcp)
{
	struct addrinfo want = { .ai_family = AF_INET, .ai_socktype = tcp ? SOCK_STREAM : SOCK_DGRAM }, *a;
	int fd, r = getaddrinfo(host, port, &want, &a);

	if (r) {
		fprintf(stderr, "%s: %s\n", host, gai_strerror(r));
		exit(1);
	}
	fd = socket(a->ai_family, a->ai_socktype, 0);
	if (fd < 0 || connect(fd, a->ai_addr, a->ai_addrlen)) {
		perror(host);
		exit(1);
	}
	freeaddrinfo(a);
	return fd;
}

int main(int argc, char **argv)
{
	static struct cap_header head[BATCH];
	static int16_t iq[BATCH][2 * CAP_SAMPLES];
	struct iovec v[2 * BATCH];
	struct mmsghdr m[BATCH];
	uint64_t packets = 1000, sent = 0, begin, start_utc;
	uint32_t seq = 0;
	double msps = 0;
	int opt, tcp, fd;

	while ((opt = getopt(argc, argv, "n:r:s:")) != -1) {
		if (opt == 'n')
			packets = strtoull(optarg, NULL, 0);
		else if (opt == 'r')
			msps = atof(optarg);
		else if (opt == 's')
			seq = (uint32_t)strtoul(optarg, NULL, 0);
		else
			return 2;
	}
	if (argc - optind != 3) {
		fprintf(stderr, "usage: sender [-n packets] [-r MSPS] [-s first_seq] udp|tcp host port\n");
		return 2;
	}
	tcp = !strcmp(argv[optind], "tcp");
	fd = connect_to(argv[optind + 1], argv[optind + 2], tcp);
	start_utc = now(CLOCK_REALTIME);		/* once. After this, the sample count is the clock */
	begin = now(CLOCK_MONOTONIC);

	while (sent < packets) {
		unsigned n = packets - sent < BATCH ? (unsigned)(packets - sent) : BATCH;

		for (unsigned i = 0; i < n; i++) {
			uint64_t first = (sent + i) * CAP_SAMPLES;

			head[i] = (struct cap_header){ CAP_MAGIC, sizeof *head, 0, seq++, CAP_SAMPLES, first, start_utc };
			next_samples(iq[i], first, CAP_SAMPLES);
			v[2 * i] = (struct iovec){ &head[i], sizeof head[i] };
			v[2 * i + 1] = (struct iovec){ iq[i], sizeof iq[i] };
			m[i] = (struct mmsghdr){ .msg_hdr = { .msg_iov = &v[2 * i], .msg_iovlen = 2 } };
		}
		if (tcp) {
			if (send_all(fd, v, (int)(2 * n))) {
				perror("send");
				return 1;
			}
		} else {
			for (unsigned done = 0; done < n;) {
				int k = sendmmsg(fd, m + done, n - done, 0);

				if (k < 0 && errno != ECONNREFUSED && errno != ENOBUFS) {
					perror("send");
					return 1;
				}
				done += k < 0 ? 1 : (unsigned)k;	/* UDP: what is lost is lost */
			}
		}
		sent += n;
		if (msps > 0) {				/* keep to the sample rate, as an ADC would */
			uint64_t due = begin + (uint64_t)((double)(sent * CAP_SAMPLES) * 1e3 / msps);
			struct timespec t = { (time_t)(due / 1000000000u), (long)(due % 1000000000u) };

			while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL) == EINTR)
				;
		}
	}
	shutdown(fd, SHUT_WR);
	fprintf(stderr, "sent %llu packets, %llu samples in %.3f s\n", (unsigned long long)sent,
		(unsigned long long)(sent * CAP_SAMPLES), (double)(now(CLOCK_MONOTONIC) - begin) / 1e9);
	return 0;
}
