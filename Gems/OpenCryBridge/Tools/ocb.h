/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* ocb, the tool of OpenCryBridge. Plain C99 without libraries. Paths are UTF-8 and use / on every system. */
#pragma once

#if defined(_MSC_VER)
#define _CRT_SECURE_NO_WARNINGS
#elif defined(__MINGW32__)
#define __USE_MINGW_ANSI_STDIO 1
#endif
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#ifdef __GNUC__
#ifdef __MINGW32__
#define OCB_PRINTF(text, values) __attribute__((format(gnu_printf, text, values)))
#else
#define OCB_PRINTF(text, values) __attribute__((format(printf, text, values)))
#endif
#define OCB_NORETURN __attribute__((noreturn))
#else
#define OCB_PRINTF(text, values)
#define OCB_NORETURN __declspec(noreturn)
#endif

#define COUNT(array) (sizeof(array) / sizeof((array)[0]))

/* ---------- system.c: memory, text, files and programs ---------- */

/* Call this first. On Windows it changes the arguments to UTF-8 with / in paths. */
void StartProgram(int* count, char*** arguments);

/* Prints the message and ends the program. */
OCB_NORETURN void Fail(const char* format, ...) OCB_PRINTF(1, 2);

/* The tool runs for a moment and ends, so nothing is ever freed. The memory is filled with zeros. */
void* Allocate(size_t size);

typedef struct Text
{
    char* data; /* ends with a 0 that size does not count */
    size_t size, capacity;
} Text;

void Add(Text* text, const char* format, ...) OCB_PRINTF(2, 3);
void AddBytes(Text* text, const void* data, size_t size);
/* Returns how many there were. */
size_t Replace(Text* text, const char* old, const char* with);
char* Format(const char* format, ...) OCB_PRINTF(1, 2);
bool StartsWith(const char* text, const char* start);
bool EndsWith(const char* text, const char* end);
/* "Folder/Door.scene" gives "Door". */
char* Stem(const char* path);
/* Skips the byte order mark that some Windows programs put in front of a text. */
const char* WithoutMark(const char* text);

typedef struct Names
{
    const char** items;
    size_t count, capacity;
} Names;

void AddName(Names* names, const char* name);
bool HasName(const char* const* items, size_t count, const char* name);
void SortNames(Names* names);

bool IsFile(const char* path);
bool IsFolder(const char* path);
Text Load(const char* path);
void MakeFoldersAbove(const char* path);
/* These two also make the folders above the file. */
void Save(const char* path, const Text* text);
void Copy(const char* from, const char* to);
/* A folder goes with all that is in it. */
void Remove(const char* path);
/* The files in the folder and below it, relative to it and sorted. Links are left out. */
Names ListFiles(const char* folder);
/* The folder of the Gem OpenCryBridge, which holds the folder Tools. */
const char* GemFolder(void);
/* The folder of any of the Gems, which lie side by side. */
const char* FolderOf(const char* gem);
/* The folder of the user, which holds .o3de. */
const char* HomeFolder(void);
/* On Windows, capitals make no difference. */
bool SamePath(const char* a, const char* b);

#define ARGUMENTS(...) ((const char* const[]){ __VA_ARGS__, NULL })
/* Runs a program in the folder, or in the current one for NULL. Returns its exit code, or -1 when it did not start.
   With output, what the program prints goes there. */
int Run(const char* folder, Text* output, const char* const* arguments);
/* Prints the command, and ends this program when it fails. */
void MustRun(const char* folder, const char* const* arguments);

/* ---------- sha256.c ---------- */

void Sha256(const void* data, size_t size, uint8_t digest[32]);

/* ---------- json.c ---------- */

typedef enum JsonKind
{
    JSON_NULL,
    JSON_FALSE,
    JSON_TRUE,
    JSON_NUMBER,
    JSON_STRING,
    JSON_ARRAY,
    JSON_OBJECT
} JsonKind;

typedef struct Json
{
    JsonKind kind;
    const char* text;                 /* a string, or a number as it is written */
    const char* key;                  /* its name inside an object */
    struct Json *first, *last, *next; /* what an array or object holds, and the next one beside this */
} Json;

/* Returns NULL and sets error when the text is not JSON. */
Json* ReadJson(const char* text, const char** error);
/* The same value always gives the same text. */
void WriteJson(Text* text, const Json* value, int indent);

Json* JsonNew(JsonKind kind);
Json* JsonString(const char* text);
Json* JsonNumber(double value);
Json* JsonId(uint64_t value);
/* These add a copy and return it. What the value holds is shared. Put replaces a value with the same key. */
Json* JsonAppend(Json* array, const Json* value);
Json* JsonPut(Json* object, const char* key, const Json* value);
/* NULL when it is not there, also when object is NULL or no object. */
const Json* JsonGet(const Json* object, const char* key);
int JsonCount(const Json* value);

/* ---------- the commands ---------- */

/* gems.c */
void WriteCMake(void);
/* setup.c */
void Setup(bool withSbox, const char* sboxSource, const char* project, bool withPython);
/* project.c. The first two change what was read from o3de_manifest.json and project.json. */
void AddFolder(Json* manifest, const char* folder);
void AddGem(Json* project, const char* gem);
/* Ends the program when the project or O3DE's list of folders cannot be used. */
void CheckProject(const char* project);
void AddToProject(const char* project, const char* const* gems);
/* Writes the setting with which the Editor leaves its Python out. */
void StopPython(const char* project);
/* sbox.c */
void ImportSbox(const char* source, const char* framework);
void BuildSbox(void);
bool HasSbox(void);
/* scene.c. Returns NULL when it is no scene or prefab. What was not converted is added to the array unmapped. */
Json* ConvertScene(const Json* scene, const char* name, Json* unmapped);
void ConvertSceneFile(const char* source, const char* output);
/* headers.c */
typedef struct HeaderChoice
{
    const char* const* names;
    size_t count;
    bool all, gpl, apt, vcpkg, run;
} HeaderChoice;
void GenerateHeaders(void);
void PrintHeaders(void);
void InstallHeaders(const HeaderChoice* choice);
/* pack.c */
void PackGems(const char* output);
/* tests.c */
void RunTests(void);
