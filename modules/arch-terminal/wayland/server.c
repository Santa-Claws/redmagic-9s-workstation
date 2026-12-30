// Single trusted test client. No public display socket or general application support.
#define _GNU_SOURCE
#include "common.h"
#include "shell.h"
#include <arpa/inet.h>
#include <errno.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <wayland-server.h>

static struct wl_display *display;
static struct wl_resource *surface, *pointer, *pending;
static int entered, pressed, standard, waiting;
static uint32_t serial(void) { return wl_display_next_serial(display); }
static void attach(struct wl_client *c, struct wl_resource *s, struct wl_resource *b, int32_t x,
                   int32_t y) {
    CHECK(b && !pending && !x && !y);
    pending = b;
}
static void damage(struct wl_client *c, struct wl_resource *s, int32_t x, int32_t y, int32_t w,
                   int32_t h) {}
static void commit(struct wl_client *c, struct wl_resource *s) {
    if (standard && !pending) {
        shell_configure();
        return;
    }
    CHECK(pending && !waiting && (!standard || shell_ready()));
    struct wl_shm_buffer *b = wl_shm_buffer_get(pending);
    CHECK(b);
    int w = wl_shm_buffer_get_width(b), h = wl_shm_buffer_get_height(b);
    CHECK(w > 0 && h > 0 && w <= 1024 && h <= 1024 && wl_shm_buffer_get_stride(b) == w * 4 &&
          wl_shm_buffer_get_format(b) == WL_SHM_FORMAT_XRGB8888);
    wl_shm_buffer_begin_access(b);
    if (standard) {
        uint32_t header[] = {htonl(0x574c3032), htonl(w), htonl(h)};
        CHECK(fwrite(header, 1, sizeof(header), stdout) == sizeof(header));
        waiting = 1;
    } else {
        CHECK(w == W && h == H);
        CHECK(fwrite("WL01", 1, 4, stdout) == 4);
    }
    size_t size = (size_t)w * h * 4;
    CHECK(fwrite(wl_shm_buffer_get_data(b), 1, size, stdout) == size);
    CHECK(fflush(stdout) == 0);
    wl_shm_buffer_end_access(b);
    wl_buffer_send_release(pending);
    pending = NULL;
}
static const struct wl_surface_interface surface_ops = {
    .frame = shell_frame, .attach = attach, .damage = damage, .commit = commit};
static void create(struct wl_client *c, struct wl_resource *r, uint32_t id) {
    CHECK(!surface);
    surface = wl_resource_create(c, &wl_surface_interface, 1, id);
    CHECK(surface);
    wl_resource_set_implementation(surface, &surface_ops, NULL, NULL);
}
static const struct wl_compositor_interface compositor_ops = {.create_surface = create};
static void get_pointer(struct wl_client *c, struct wl_resource *r, uint32_t id) {
    CHECK(!pointer);
    pointer = wl_resource_create(c, &wl_pointer_interface, 1, id);
    CHECK(pointer);
}
static const struct wl_seat_interface seat_ops = {.get_pointer = get_pointer};
static void bind_global(struct wl_client *c, void *data, uint32_t version, uint32_t id) {
    int seat = data != NULL;
    struct wl_resource *r =
        wl_resource_create(c, seat ? &wl_seat_interface : &wl_compositor_interface, 1, id);
    CHECK(r);
    if (seat) {
        wl_resource_set_implementation(r, &seat_ops, NULL, NULL);
        wl_seat_send_capabilities(r, WL_SEAT_CAPABILITY_POINTER);
    } else
        wl_resource_set_implementation(r, &compositor_ops, NULL, NULL);
}
static int input(int fd, uint32_t mask, void *data) {
    static unsigned char bytes[4];
    static size_t have;
    ssize_t n = read(fd, bytes + have, 4 - have);
    if (n <= 0) {
        wl_display_terminate(display);
        return 0;
    }
    have += n;
    if (have != 4)
        return 0;
    have = 0;
    if (standard) {
        CHECK(waiting && !bytes[0] && !bytes[1] && !bytes[2] && !bytes[3]);
        waiting = 0;
        shell_presented();
        return 0;
    }
    // Two high bits encode press, motion or release. Coordinates are big-endian.
    unsigned action = bytes[0] >> 6;
    int x = ((bytes[0] & 63) << 8) | bytes[1], y = (bytes[2] << 8) | bytes[3];
    if (!surface || !pointer || x >= W || y >= H || !action || (action == 1) == pressed)
        return 0;
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    uint32_t ms = ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
    wl_fixed_t fx = wl_fixed_from_int(x), fy = wl_fixed_from_int(y);
    if (!entered) {
        wl_pointer_send_enter(pointer, serial(), surface, fx, fy);
        entered = 1;
    }
    wl_pointer_send_motion(pointer, ms, fx, fy);
    if (action != 2) {
        pressed = action == 1;
        wl_pointer_send_button(pointer, serial(), ms, LEFT,
                               pressed ? WL_POINTER_BUTTON_STATE_PRESSED
                                       : WL_POINTER_BUTTON_STATE_RELEASED);
    }
    return 0;
}
static void disconnected(struct wl_listener *l, void *data) { wl_display_terminate(display); }
int main(void) {
    CHECK(geteuid() != 0);
    standard = getenv("TIRO_WESTON") != NULL;
    int pair[2];
    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0);
    pid_t parent = getpid(), child = fork();
    CHECK(child >= 0);
    if (!child) {
        CHECK(prctl(PR_SET_PDEATHSIG, SIGKILL) == 0 && getppid() == parent);
        close(pair[0]);
        CHECK(dup2(pair[1], 3) == 3);
        if (pair[1] != 3)
            close(pair[1]);
        if (standard) {
            CHECK(setenv("WAYLAND_SOCKET", "3", 1) == 0);
            CHECK(dup2(2, 1) == 1);
            execl("./weston-simple-shm", "weston-simple-shm", NULL);
            _exit(127);
        }
        close(0);
        close(1);
        execl(getenv("TIRO_GLES") ? "./landscape" : "./client", "client", NULL);
        _exit(127);
    }
    close(pair[1]);
    display = wl_display_create();
    CHECK(display && wl_display_init_shm(display) == 0);
    CHECK(wl_global_create(display, &wl_compositor_interface, 1, NULL, bind_global));
    if (standard)
        shell_init(display, &surface);
    else
        CHECK(wl_global_create(display, &wl_seat_interface, 1, display, bind_global));
    struct wl_client *c = wl_client_create(display, pair[0]);
    CHECK(c);
    struct wl_listener end = {.notify = disconnected};
    wl_client_add_destroy_listener(c, &end);
    struct wl_event_source *in =
        wl_event_loop_add_fd(wl_display_get_event_loop(display), 0, WL_EVENT_READABLE, input, NULL);
    CHECK(in);
    wl_display_run(display);
    wl_event_source_remove(in);
    wl_display_destroy_clients(display);
    wl_display_destroy(display);
    int status;
    CHECK(waitpid(child, &status, 0) == child && (standard || status == 0));
    return 0;
}
