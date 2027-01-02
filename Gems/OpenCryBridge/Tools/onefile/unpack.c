/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * OpenCryBridge for Open 3D Engine, as one text file.
 *
 * Save this text as OpenCryBridge.onefile.c. Build it, and run it with the folder that gets the Gems.
 *
 * Linux:
 *     cc OpenCryBridge.onefile.c -o unpack
 *     ./unpack ~/o3de/Gems
 *
 * Windows, in the "x64 Native Tools Command Prompt" of Visual Studio:
 *     cl /nologo /Feunpack.exe OpenCryBridge.onefile.c
 *     unpack C:/o3de/Gems
 *
 * It creates the Gems OpenCryBridge, OpenCryBridgeUi and OpenCryCommunity. Then read OpenCryBridge/README.md.
 */
#define _CRT_SECURE_NO_WARNINGS
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#define MAKE_FOLDER(path) _mkdir(path)
#define NEXT "  cl -nologo -Feocb.exe Tools\\*.c\n  ocb setup --engine <o3de> --project <your project>\n"
#else
#define MAKE_FOLDER(path) mkdir(path, 0777)
#define NEXT "  cc Tools/*.c -lm -o ocb\n  ./ocb setup --engine <o3de> --project <your project>\n"
#endif

/* For each file: a 0, its name, and its lines. Two 0 end the list. */
static const char* const text[] = {
    /* the files go here */
    0, 0
};

int main(int count, char** arguments)
{
    static const char* const gems[] = { "OpenCryBridge", "OpenCryBridgeUi", "OpenCryCommunity" };
    const char* const* line = text;
    const char* folder = arguments[1];
    char path[4096];
    int files = 0, i;
    if (count != 2 || strlen(folder) > 3000)
    {
        fprintf(stderr, "Name the folder that gets the Gems, such as the folder Gems of O3DE.\n");
        return 1;
    }
    for (i = 0; i < 3; ++i)
    {
        struct stat status;
        sprintf(path, "%s/%s", folder, gems[i]);
        if (stat(path, &status) == 0)
        {
            fprintf(stderr, "%s already exists. Nothing was changed.\n", path);
            return 1;
        }
    }
    while (line[1])
    {
        char* slash = path;
        FILE* file;
        int failed;
        sprintf(path, "%s/%s", folder, line[1]);
        while ((slash = strchr(slash + 1, '/')) != NULL)
        {
            *slash = 0;
            MAKE_FOLDER(path);
            *slash = '/';
        }
        file = fopen(path, "wb");
        for (line += 2; *line; ++line)
        {
            if (file) fputs(*line, file);
        }
        failed = !file || ferror(file);
        if (!file || fclose(file) != 0 || failed)
        {
            fprintf(stderr, "%s cannot be written.\n", path);
            return 1;
        }
        ++files;
    }
    printf("Wrote %d files. Next:\n  cd %s/OpenCryBridge\n" NEXT, files, folder);
    return 0;
}
