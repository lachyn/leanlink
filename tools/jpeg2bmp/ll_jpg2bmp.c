/* ll_jpg2bmp: decode a baseline/progressive JPEG of an exact size into a 24-bit BMP.
 *   ll_jpg2bmp IN.jpg OUT.bmp W H        decode, write OUT.bmp (via OUT.bmp.tmp, fsync, rename)
 *   ll_jpg2bmp --check IN.jpg W H        decode and validate only
 * The vendor's start screen converter (SDL_image) reads BMP but has no JPEG decoder. Decoder: stb_image (public domain / MIT). */
#define STBI_ONLY_JPEG
#define STBI_NO_LINEAR
#define STBI_NO_HDR
#define STBI_NO_STDIO
#define STBI_NO_FAILURE_STRINGS
#define STBI_ASSERT(x) ((void)0)
#define STBI_MAX_DIMENSIONS 2048
#define STB_IMAGE_IMPLEMENTATION
#include "stb_image.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define MAXIN 400000

static int fail(const char *m) {
	write(2, "ll_jpg2bmp: ", 12); write(2, m, strlen(m)); write(2, "\n", 1);
	return 1;
}
static void le32(unsigned char *p, unsigned v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }

int main(int argc, char **argv) {
	int check = argc > 1 && !strcmp(argv[1], "--check");
	int a = check ? 2 : 1;
	if (argc != (check ? 5 : 5)) return fail("usage: ll_jpg2bmp IN.jpg OUT.bmp W H | --check IN.jpg W H");
	const char *in = argv[a], *out = check ? 0 : argv[a + 1];
	int w = atoi(argv[argc - 2]), h = atoi(argv[argc - 1]);
	if (w < 1 || h < 1 || w > 2048 || h > 2048) return fail("bad size");

	FILE *f = fopen(in, "rb");
	if (!f) return fail("cannot open input");
	unsigned char *buf = malloc(MAXIN + 1);
	if (!buf) return fail("out of memory");
	size_t n = fread(buf, 1, MAXIN + 1, f);
	fclose(f);
	if (n > MAXIN) return fail("input too large");
	if (n < 4) return fail("not a JPEG");

	int iw, ih, comp;
	unsigned char *px = stbi_load_from_memory(buf, (int)n, &iw, &ih, &comp, 3);
	free(buf);
	if (!px) return fail("decode failed");
	if (iw != w || ih != h) { free(px); return fail("wrong picture size"); }
	if (check) { free(px); return 0; }

	size_t stride = ((size_t)w * 3 + 3) & ~3u, dsz = stride * h;
	unsigned char hd[54] = {0}, *row = calloc(1, stride);
	if (!row) return fail("out of memory");
	hd[0] = 'B'; hd[1] = 'M';
	le32(hd + 2, 54 + dsz); le32(hd + 10, 54); le32(hd + 14, 40);
	le32(hd + 18, w); le32(hd + 22, h); hd[26] = 1; hd[28] = 24;
	le32(hd + 34, dsz);
	char *tmp = malloc(strlen(out) + 5);
	if (!tmp) return fail("out of memory");
	strcpy(tmp, out); strcat(tmp, ".tmp");
	FILE *o = fopen(tmp, "wb");
	if (!o) return fail("cannot write output");
	int ok = fwrite(hd, 1, 54, o) == 54;
	for (int y = h - 1; y >= 0 && ok; y--) {
		const unsigned char *s = px + (size_t)y * w * 3;
		for (int x = 0; x < w; x++) { row[3 * x] = s[3 * x + 2]; row[3 * x + 1] = s[3 * x + 1]; row[3 * x + 2] = s[3 * x]; }
		ok = fwrite(row, 1, stride, o) == stride;
	}
	ok = ok && fflush(o) == 0 && fsync(fileno(o)) == 0;
	ok = (fclose(o) == 0) && ok;
	if (!ok || rename(tmp, out) != 0) { unlink(tmp); return fail("write failed"); }
	return 0;
}
