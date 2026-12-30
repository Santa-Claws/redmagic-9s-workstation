#include "common.h"
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <string.h>

static GLuint program;
static GLuint compile(GLenum type, const char *src) {
    GLuint id = glCreateShader(type);
    glShaderSource(id, 1, &src, NULL);
    glCompileShader(id);
    GLint ok;
    glGetShaderiv(id, GL_COMPILE_STATUS, &ok);
    CHECK(ok);
    return id;
}

void render(uint32_t *pixels, int x, int y) {
    static const GLfloat triangle[] = {-1, -1, 3, -1, -1, 3};
    if (!program) {
        EGLDisplay d =
            eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
        CHECK(d != EGL_NO_DISPLAY && eglInitialize(d, NULL, NULL));
        EGLint attrs[] = {EGL_SURFACE_TYPE,
                          EGL_PBUFFER_BIT,
                          EGL_RENDERABLE_TYPE,
                          EGL_OPENGL_ES2_BIT,
                          EGL_RED_SIZE,
                          8,
                          EGL_GREEN_SIZE,
                          8,
                          EGL_BLUE_SIZE,
                          8,
                          EGL_NONE};
        EGLConfig cfg;
        EGLint count;
        CHECK(eglChooseConfig(d, attrs, &cfg, 1, &count) && count == 1);
        EGLint size[] = {EGL_WIDTH, W, EGL_HEIGHT, H, EGL_NONE};
        EGLSurface surface = eglCreatePbufferSurface(d, cfg, size);
        EGLint ctx[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
        EGLContext c = eglCreateContext(d, cfg, EGL_NO_CONTEXT, ctx);
        CHECK(c != EGL_NO_CONTEXT && surface != EGL_NO_SURFACE &&
              eglMakeCurrent(d, surface, surface, c));
        const char *name = (const char *)glGetString(GL_RENDERER);
        CHECK(name && (strstr(name, "FD750") || strstr(name, "Adreno")));
        static const char src[] =
#include "scene.inc"
            ;
        program = glCreateProgram();
        glAttachShader(
            program,
            compile(GL_VERTEX_SHADER, "attribute vec2 p; void main(){gl_Position=vec4(p,0.,1.);}"));
        glAttachShader(program, compile(GL_FRAGMENT_SHADER, src));
        glBindAttribLocation(program, 0, "p");
        glLinkProgram(program);
        GLint ok;
        glGetProgramiv(program, GL_LINK_STATUS, &ok);
        CHECK(ok);
        glUseProgram(program);
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, triangle);
        glEnableVertexAttribArray(0);
        glViewport(0, 0, W, H);
    }
    float elevation = 1.f - (float)y / H;
    glUniform2f(glGetUniformLocation(program, "sun"), (x + .5f) / W, elevation);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    static uint8_t rgba[SIZE];
    glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, rgba);
    CHECK(glGetError() == GL_NO_ERROR);
    for (int j = 0; j < H; j++)
        for (int i = 0; i < W; i++) {
            uint8_t *p = rgba + 4 * ((H - j - 1) * W + i);
            pixels[j * W + i] = 0xff000000u | (p[0] << 16) | (p[1] << 8) | p[2];
        }
}
