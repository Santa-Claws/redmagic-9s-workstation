// Private one-shot Unix socket. One message carries exactly one DMA-BUF.
#include <sys/socket.h>

static int transfer_fd(int socket, int fd) {
    union {
        struct cmsghdr align;
        unsigned char bytes[CMSG_SPACE(sizeof(int))];
    } control = {0};
    char tag = fd >= 0 ? 'D' : 0;
    struct iovec vec = {&tag, 1};
    struct msghdr msg = {.msg_iov = &vec, .msg_iovlen = 1,
                         .msg_control = control.bytes, .msg_controllen = sizeof(control.bytes)};
    if (fd >= 0) {
        struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
        c->cmsg_level = SOL_SOCKET;
        c->cmsg_type = SCM_RIGHTS;
        c->cmsg_len = CMSG_LEN(sizeof(int));
        __builtin_memcpy(CMSG_DATA(c), &fd, sizeof(fd));
        return sendmsg(socket, &msg, MSG_NOSIGNAL) == 1 ? 0 : -1;
    }
    if (recvmsg(socket, &msg, MSG_CMSG_CLOEXEC) != 1 || tag != 'D' ||
        (msg.msg_flags & (MSG_CTRUNC | MSG_TRUNC)))
        return -1;
    struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
    if (!c || c->cmsg_level != SOL_SOCKET || c->cmsg_type != SCM_RIGHTS ||
        c->cmsg_len != CMSG_LEN(sizeof(int)))
        return -1;
    __builtin_memcpy(&fd, CMSG_DATA(c), sizeof(fd));
    return fd;
}
