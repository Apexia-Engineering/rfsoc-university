/* SPDX-FileCopyrightText: 2026 Apexia LLC
 * SPDX-License-Identifier: MIT
 *
 * Linked into the driver under test with --wrap=write. Every write() of the driver passes here, so a
 * test can look at the registers at the very moment when the program switches its interrupt on.
 */
#include <unistd.h>

void (*door)(void);

ssize_t __real_write(int fd, const void *data, size_t size);
ssize_t __wrap_write(int fd, const void *data, size_t size);

ssize_t __wrap_write(int fd, const void *data, size_t size)
{
	if (door)
		door();
	return __real_write(fd, data, size);
}
