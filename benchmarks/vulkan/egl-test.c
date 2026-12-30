// One-shot GLES test, no window manager or desktop required.
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <stddef.h>
extern long write(int, const void *, unsigned long);
extern int printf(const char *, ...);
extern char *strstr(const char *, const char *);
#define TEST(x)                                                                                    \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            printf("EGL failed %s at line %d (0x%x)\n", #x, __LINE__, eglGetError());              \
            return 1;                                                                              \
        }                                                                                          \
    } while (0)
static GLuint shader(GLenum stage, const char *src) {
    GLuint s = glCreateShader(stage);
    glShaderSource(s, 1, &src, NULL);
    glCompileShader(s);
    GLint ok = 0;
    glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
    return ok ? s : 0;
}
static int has_import(const char *ext) {
    static const char token[] = "EGL_EXT_image_dma_buf_import";
    const char *p = ext;
    while (p && (p = strstr(p, token))) {
        char next = p[sizeof(token) - 1];
        if ((p == ext || p[-1] == ' ') && (!next || next == ' ')) return 1;
        p += sizeof(token) - 1;
    }
    return 0;
}
int main(void) {
    EGLDisplay d = eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
    TEST(d != EGL_NO_DISPLAY);
    EGLint major, minor;
    TEST(eglInitialize(d, &major, &minor));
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
                      EGL_ALPHA_SIZE,
                      8,
                      EGL_NONE};
    EGLConfig cfg;
    EGLint n;
    TEST(eglChooseConfig(d, attrs, &cfg, 1, &n) && n == 1);
    EGLint surface[] = {EGL_WIDTH, 480, EGL_HEIGHT, 200, EGL_NONE};
    EGLSurface s = eglCreatePbufferSurface(d, cfg, surface);
    TEST(s != EGL_NO_SURFACE);
    EGLint ctx[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
    EGLContext c = eglCreateContext(d, cfg, EGL_NO_CONTEXT, ctx);
    TEST(c != EGL_NO_CONTEXT && eglMakeCurrent(d, s, s, c));
    const char *name = (const char *)glGetString(GL_RENDERER);
    TEST(name);
    printf("EGL %d.%d / %s / %s\n", major, minor, name, glGetString(GL_VERSION));
    TEST(strstr(name, "Adreno") || strstr(name, "FD750"));
    const char *ext = eglQueryString(d, EGL_EXTENSIONS);
    printf("EGL DMA-BUF import %s\n",
           has_import(ext) ? "advertised" : "unavailable");
    GLuint v =
        shader(GL_VERTEX_SHADER, "attribute vec2 pos;void main(){gl_Position=vec4(pos,0.,1.);}");
    static const char source[] =
#include "preview.inc"
        ;
    GLuint f = shader(GL_FRAGMENT_SHADER, source);
    TEST(v && f);
    GLuint program = glCreateProgram();
    glAttachShader(program, v);
    glAttachShader(program, f);
    glBindAttribLocation(program, 0, "pos");
    glLinkProgram(program);
    GLint ok;
    glGetProgramiv(program, GL_LINK_STATUS, &ok);
    TEST(ok);
    const GLfloat triangle[] = {-1, -1, 3, -1, -1, 3};
    glUseProgram(program);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, triangle);
    glEnableVertexAttribArray(0);
    glViewport(0, 0, 64, 64);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    unsigned char pixels[64 * 64 * 4];
    glReadPixels(0, 0, 64, 64, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
    TEST(glGetError() == GL_NO_ERROR);
    int matched = 0;
    for (int i = 0; i < 4096; i++) {
        unsigned char *p = pixels + 4 * i;
        if (p[0] == (i % 64 >= 32 ? 255 : 0) && p[1] == (i >= 2048 ? 255 : 0) && p[2] == 255 &&
            p[3] == 255)
            matched++;
    }
    printf("GLES shader: %d/4096 pixels correct\n", matched);
    TEST(matched == 4096);
    glUniform1i(glGetUniformLocation(program, "preview"), 1);
    glViewport(0, 0, 480, 200);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    static unsigned char frame[480 * 200 * 4];
    glReadPixels(0, 0, 480, 200, GL_RGBA, GL_UNSIGNED_BYTE, frame);
    TEST(glGetError() == GL_NO_ERROR);
    // The probe script opens fd 3 on a private tmpfs file.
    TEST(write(3, frame, sizeof(frame)) == sizeof(frame));
    eglMakeCurrent(d, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroySurface(d, s);
    eglDestroyContext(d, c);
    eglTerminate(d);
    return matched != 4096;
}
