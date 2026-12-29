// Native, one-shot Arch probe. check.c rejects CPU devices and checks every word.
extern int verify(char *);
extern int printf(const char *, ...);

int main(void) {
    char gpu[257] = {0};
    int failure = verify(gpu);
    if (failure) {
        printf("Compute failed at check.c:%d (%s)\n", failure, gpu);
        return 1;
    }
    printf("Compute PASS: 65536/65536 words (%s)\n", gpu);
    return 0;
}
