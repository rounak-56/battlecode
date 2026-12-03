#pragma once

#if defined(_WIN32)
#include <io.h>
#include <stdio.h>

#define STDIN_FILENO (_fileno(stdin))
#define STDOUT_FILENO (_fileno(stdout))
#define STDERR_FILENO (_fileno(stderr))
#define dup _dup
#define dup2 _dup2
#define close _close
#define write(fd, buffer, size) _write((fd), (buffer), static_cast<unsigned int>(size))
#else
#include_next <unistd.h>
#endif
