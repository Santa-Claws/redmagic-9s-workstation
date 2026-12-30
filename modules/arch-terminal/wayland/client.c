// A touch moves the target and changes its colour. All drawing happens here.
#define _GNU_SOURCE
#include "common.h"
#include <string.h>
#include <sys/mman.h>
#include <wayland-client.h>

static struct wl_compositor *compositor;
static struct wl_shm *shm;
static struct wl_surface *surface;
static struct wl_pointer *pointer;
static struct wl_buffer *buffer;
static uint32_t *pixels;
static int x = W / 2, y = H / 2, busy;
static unsigned taps;
static int pressed;
#ifdef USE_GLES
void render(uint32_t *, int, int);
#endif
static void paint(void) {
    CHECK(!busy);
#ifdef USE_GLES
    render(pixels,taps?x:320,taps?y:94);
#else
    const uint32_t colors[] = {0x64efd0, 0xffad62, 0xb59aff, 0x70c9ff};
    uint32_t accent = colors[taps % 4];
    for (int j = 0; j < H; j++)
        for (int i = 0; i < W; i++) {
            int dx = i - x, dy = j - y, r2 = dx * dx + dy * dy;
            uint32_t color = 0x091726;
            if (i % 24 == 0 || j % 24 == 0)
                color = 0x112739;
            if (i % 24 == 0 && j % 24 == 0)
                color = 0x366277;
            if (abs(dx) < 1 || abs(dy) < 1)
                color = 0x345769;
            if (r2 < 112 * 112 && r2 >= 111 * 111)
                color = 0x22505b;
            if (r2 < 75 * 75 && r2 >= 74 * 74)
                color = 0x376678;
            if (r2 < 44 * 44 && r2 >= 42 * 42)
                color = accent;
            if (r2 < 30 * 30)
                color = 0x10293c;
            if (r2 < 18 * 18)
                color = accent;
            if (r2 < 8 * 8)
                color = 0xf4ffff;
            if ((abs(dx) <= 1 && abs(dy) > 32 && abs(dy) < 52) ||
                (abs(dy) <= 1 && abs(dx) > 32 && abs(dx) < 52))
                color = accent;
            pixels[j * W + i] = 0xff000000 | color;
        }
#endif
    busy = 1;
    wl_surface_attach(surface, buffer, 0, 0);
    wl_surface_damage(surface, 0, 0, W, H);
    wl_surface_commit(surface);
}
static void released(void *d, struct wl_buffer *b) { busy = 0; }
static const struct wl_buffer_listener buffer_cb = {.release = released};
static void motion(void *d, struct wl_pointer *p, uint32_t ms, wl_fixed_t a, wl_fixed_t b) {
    x = wl_fixed_to_int(a);
    y = wl_fixed_to_int(b);
    // The server sends the final position before releasing the button.
    if (pressed)
        paint();
}
static void enter(void *d, struct wl_pointer *p, uint32_t serial, struct wl_surface *s,
                  wl_fixed_t a, wl_fixed_t b) {
    motion(d, p, 0, a, b);
}
static void button(void *d, struct wl_pointer *p, uint32_t serial, uint32_t ms, uint32_t key,
                   uint32_t state) {
    if (key != LEFT)
        return;
    pressed = state == WL_POINTER_BUTTON_STATE_PRESSED;
    if (pressed) {
        taps++;
        paint();
    }
}
static const struct wl_pointer_listener pointer_cb = {
    .enter = enter, .motion = motion, .button = button};
static void capabilities(void *d, struct wl_seat *s, uint32_t caps) {
    CHECK(caps & WL_SEAT_CAPABILITY_POINTER);
    pointer = wl_seat_get_pointer(s);
    wl_pointer_add_listener(pointer, &pointer_cb, NULL);
}
static const struct wl_seat_listener seat_cb = {.capabilities = capabilities};
static void global(void *d, struct wl_registry *reg, uint32_t id, const char *name,
                   uint32_t version) {
    if (!strcmp(name, "wl_compositor"))
        compositor = wl_registry_bind(reg, id, &wl_compositor_interface, 1);
    if (!strcmp(name, "wl_shm"))
        shm = wl_registry_bind(reg, id, &wl_shm_interface, 1);
    if (!strcmp(name, "wl_seat")) {
        struct wl_seat *s = wl_registry_bind(reg, id, &wl_seat_interface, 1);
        wl_seat_add_listener(s, &seat_cb, NULL);
    }
}
static const struct wl_registry_listener registry_cb = {.global = global};
int main(void) {
    struct wl_display *display = wl_display_connect_to_fd(3);
    CHECK(display);
    struct wl_registry *reg = wl_display_get_registry(display);
    wl_registry_add_listener(reg, &registry_cb, NULL);
    CHECK(wl_display_roundtrip(display) >= 0 && compositor && shm);
    CHECK(wl_display_roundtrip(display) >= 0 && pointer);
    surface = wl_compositor_create_surface(compositor);
    int fd = memfd_create("tiro-wl", MFD_CLOEXEC);
    CHECK(fd >= 0 && ftruncate(fd, SIZE) == 0);
    pixels = mmap(NULL, SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    CHECK(pixels != MAP_FAILED);
    struct wl_shm_pool *pool = wl_shm_create_pool(shm, fd, SIZE);
    close(fd);
    buffer = wl_shm_pool_create_buffer(pool, 0, W, H, STRIDE, WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);
    wl_buffer_add_listener(buffer, &buffer_cb, NULL);
    paint();
    while (wl_display_dispatch(display) >= 0) {
    }
    wl_display_disconnect(display);
    munmap(pixels, SIZE);
    return 0;
}
