#pragma once
#include <wayland-server.h>

// A single xdg_toplevel for the pinned Weston client only.
void shell_init(struct wl_display *display, struct wl_resource **surface);
void shell_configure(void);
void shell_frame(struct wl_client *, struct wl_resource *, uint32_t);
void shell_presented(void);
int shell_ready(void);
