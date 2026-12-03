#pragma once

#if defined(_WIN32)
#include <errno.h>
#include <io.h>

#ifndef F_GETFD
#define F_GETFD 1
#endif

inline int deadlock_compat_fcntl(int fd, int command) {
    if (command != F_GETFD) {
        errno = EINVAL;
        return -1;
    }
    if (_get_osfhandle(fd) == -1) {
        errno = EBADF;
        return -1;
    }
    return 0;
}

#define fcntl deadlock_compat_fcntl
#else
#include_next <fcntl.h>
#endif
