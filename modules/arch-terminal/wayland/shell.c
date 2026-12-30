#include "shell.h"
#include "common.h"
#include "xdg-shell-server.h"
#include <time.h>

static struct wl_display *display;
static struct wl_resource **surface, *role, *window, *callback;
static uint32_t configuration;
static int configured, acknowledged;

static void dispose(struct wl_client *client, struct wl_resource *r) { wl_resource_destroy(r); }

static void label(struct wl_client *client, struct wl_resource *r, const char *ignored) {}
static const struct xdg_toplevel_interface top_ops = {
    .destroy = dispose, .set_title = label, .set_app_id = label};

static void toplevel(struct wl_client *c, struct wl_resource *r, uint32_t id) {
    CHECK(r == role && !window);
    window = wl_resource_create(c, &xdg_toplevel_interface, 1, id);
    CHECK(window);
    wl_resource_set_implementation(window, &top_ops, NULL, NULL);
}
static void ack(struct wl_client *c, struct wl_resource *r, uint32_t serial) {
    CHECK(r == role && configured && serial == configuration);
    acknowledged = 1;
}
static const struct xdg_surface_interface role_ops = {
    .destroy = dispose, .get_toplevel = toplevel, .ack_configure = ack};
static void assign(struct wl_client *c, struct wl_resource *r, uint32_t id, struct wl_resource *s) {
    CHECK(!role && s == *surface);
    role = wl_resource_create(c, &xdg_surface_interface, 1, id);
    CHECK(role);
    wl_resource_set_implementation(role, &role_ops, NULL, NULL);
}
static const struct xdg_wm_base_interface wm_ops = {.destroy = dispose, .get_xdg_surface = assign};
static void bind_wm(struct wl_client *c, void *data, uint32_t version, uint32_t id) {
    struct wl_resource *r = wl_resource_create(c, &xdg_wm_base_interface, 1, id);
    CHECK(r);
    wl_resource_set_implementation(r, &wm_ops, NULL, NULL);
}
void shell_init(struct wl_display *d, struct wl_resource **s) {
    display = d;
    surface = s;
    CHECK(wl_global_create(d, &xdg_wm_base_interface, 1, NULL, bind_wm));
}
void shell_configure(void) {
    CHECK(window && role && !configured);
    struct wl_array states;
    wl_array_init(&states);
    xdg_toplevel_send_configure(window, 0, 0, &states);
    configuration = wl_display_next_serial(display);
    configured = 1;
    xdg_surface_send_configure(role, configuration);
}
int shell_ready(void) { return acknowledged; }
void shell_frame(struct wl_client *c, struct wl_resource *s, uint32_t id) {
    CHECK(!callback && s == *surface);
    callback = wl_resource_create(c, &wl_callback_interface, 1, id);
    CHECK(callback);
}
void shell_presented(void) {
    if (!callback)
        return;
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    wl_callback_send_done(callback, (uint32_t)(ts.tv_sec * 1000 + ts.tv_nsec / 1000000));
    wl_resource_destroy(callback);
    callback = NULL;
}
