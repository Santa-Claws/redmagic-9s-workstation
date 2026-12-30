// Host regression test. No Vulkan or GPU access required.
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include "transfer.h"

int main(void) {
    int sockets[2], data[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) == 0);
    assert(pipe(data) == 0);
    assert(write(data[1], "X", 1) == 1);
    close(data[1]);
    assert(transfer_fd(sockets[0], data[0]) == 0);
    close(data[0]);
    int fd = transfer_fd(sockets[1], -1);
    assert(fd >= 0 && fcntl(fd, F_GETFD) == FD_CLOEXEC);
    char c;
    assert(read(fd, &c, 1) == 1 && c == 'X');
    close(fd);
    // The tag alone is insufficient. A closed peer must also fail cleanly.
    assert(write(sockets[0], "D", 1) == 1);
    assert(transfer_fd(sockets[1], -1) == -1);
    close(sockets[0]);
    assert(transfer_fd(sockets[1], -1) == -1);
    assert(transfer_fd(sockets[1], sockets[1]) == -1);
    close(sockets[1]);
}
