// Native, one-shot Arch probe. check.c rejects CPU devices and checks every word.
extern int verify(char *);
extern int printf(const char *, ...);

extern int read_pixels(void), offscreen(void);
int main(int argc, char **argv) {
    if (argc == 2)
        return read_pixels();
    char gpu[257] = {0};
    int failure = verify(gpu);
    if (failure) {
        printf("Compute failed at check.c:%d (%s)\n", failure, gpu);
        return 1;
    }
    printf("Compute PASS: 65536/65536 words (%s)\n", gpu);
    failure = offscreen();
    if (failure)
        printf("Offscreen failed at offscreen.c:%d\n", failure);
    return failure != 0;
}
