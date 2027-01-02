/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#define _DEFAULT_SOURCE
#include "ocb.h"

#include <stdarg.h>
#include <stdlib.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#ifdef _MSC_VER
#pragma comment(lib, "shell32.lib")
#endif
#else
#include <dirent.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

void Fail(const char* format, ...)
{
    va_list values;
    fflush(stdout);
    va_start(values, format);
    vfprintf(stderr, format, values);
    va_end(values);
    fputc('\n', stderr);
    exit(1);
}

void* Allocate(size_t size)
{
    void* memory = calloc(1, size ? size : 1);
    if (!memory) Fail("Out of memory.");
    return memory;
}

/* ---------- text ---------- */

static void Reserve(Text* text, size_t more)
{
    if (text->size + more < text->capacity) return;
    text->capacity = (text->size + more) * 2 + 64;
    text->data = realloc(text->data, text->capacity);
    if (!text->data) Fail("Out of memory.");
}

void AddBytes(Text* text, const void* data, size_t size)
{
    Reserve(text, size);
    memcpy(text->data + text->size, data, size);
    text->size += size;
    text->data[text->size] = 0;
}

static void AddValues(Text* text, const char* format, va_list values)
{
    va_list again;
    int size;
    va_copy(again, values);
    size = vsnprintf(NULL, 0, format, again);
    va_end(again);
    if (size < 0) Fail("A text could not be written.");
    Reserve(text, (size_t)size);
    vsnprintf(text->data + text->size, (size_t)size + 1, format, values);
    text->size += (size_t)size;
}

void Add(Text* text, const char* format, ...)
{
    va_list values;
    va_start(values, format);
    AddValues(text, format, values);
    va_end(values);
}

char* Format(const char* format, ...)
{
    Text text = { 0 };
    va_list values;
    va_start(values, format);
    AddValues(&text, format, values);
    va_end(values);
    return text.data;
}

size_t Replace(Text* text, const char* old, const char* with)
{
    Text result = { 0 };
    const char *at = text->data, *found;
    size_t count = 0;
    while ((found = strstr(at, old)) != NULL)
    {
        AddBytes(&result, at, (size_t)(found - at));
        AddBytes(&result, with, strlen(with));
        at = found + strlen(old);
        ++count;
    }
    AddBytes(&result, at, strlen(at));
    *text = result;
    return count;
}

bool StartsWith(const char* text, const char* start)
{
    return strncmp(text, start, strlen(start)) == 0;
}

bool EndsWith(const char* text, const char* end)
{
    size_t size = strlen(text), endSize = strlen(end);
    return size >= endSize && strcmp(text + size - endSize, end) == 0;
}

char* Stem(const char* path)
{
    const char* slash = strrchr(path, '/');
    char* name = Format("%s", slash ? slash + 1 : path);
    char* dot = strrchr(name, '.');
    if (dot && dot != name) *dot = 0;
    return name;
}

const char* WithoutMark(const char* text)
{
    return StartsWith(text, "\xEF\xBB\xBF") ? text + 3 : text;
}

void AddName(Names* names, const char* name)
{
    if (names->count == names->capacity)
    {
        names->capacity = names->capacity * 2 + 16;
        names->items = realloc((void*)names->items, names->capacity * sizeof(names->items[0]));
        if (!names->items) Fail("Out of memory.");
    }
    names->items[names->count++] = name;
}

bool HasName(const char* const* items, size_t count, const char* name)
{
    size_t i;
    for (i = 0; i < count; ++i)
    {
        if (strcmp(items[i], name) == 0) return true;
    }
    return false;
}

static int CompareNames(const void* a, const void* b)
{
    return strcmp(*(const char* const*)a, *(const char* const*)b);
}

void SortNames(Names* names)
{
    if (names->count) qsort((void*)names->items, names->count, sizeof(names->items[0]), CompareNames);
}

/* ---------- files ---------- */

typedef enum Kind
{
    KIND_NOTHING,
    KIND_FILE,
    KIND_FOLDER,
    KIND_OTHER /* such as a link. Links are never followed. */
} Kind;

#ifdef _WIN32

static wchar_t* Wide(const char* text)
{
    int size = MultiByteToWideChar(CP_UTF8, 0, text, -1, NULL, 0);
    wchar_t* wide = Allocate((size_t)size * sizeof(wchar_t));
    MultiByteToWideChar(CP_UTF8, 0, text, -1, wide, size);
    return wide;
}

/* Also turns \ into /. */
static char* Narrow(const wchar_t* wide)
{
    int size = WideCharToMultiByte(CP_UTF8, 0, wide, -1, NULL, 0, NULL, NULL);
    char *text = Allocate((size_t)size), *at;
    WideCharToMultiByte(CP_UTF8, 0, wide, -1, text, size, NULL, NULL);
    for (at = text; *at; ++at)
    {
        if (*at == '\\') *at = '/';
    }
    return text;
}

static Kind KindOf(DWORD attributes)
{
    if (attributes == INVALID_FILE_ATTRIBUTES) return KIND_NOTHING;
    if (attributes & FILE_ATTRIBUTE_REPARSE_POINT) return KIND_OTHER;
    return attributes & FILE_ATTRIBUTE_DIRECTORY ? KIND_FOLDER : KIND_FILE;
}

static Kind Look(const char* path)
{
    return KindOf(GetFileAttributesW(Wide(path)));
}

static Names NamesIn(const char* folder)
{
    Names names = { 0 };
    WIN32_FIND_DATAW item;
    HANDLE search = FindFirstFileW(Wide(Format("%s/*", folder)), &item);
    if (search == INVALID_HANDLE_VALUE) Fail("%s cannot be read.", folder);
    do
    {
        if (wcscmp(item.cFileName, L".") != 0 && wcscmp(item.cFileName, L"..") != 0) AddName(&names, Narrow(item.cFileName));
    } while (FindNextFileW(search, &item));
    FindClose(search);
    return names;
}

static FILE* Open(const char* path, const char* mode)
{
    return _wfopen(Wide(path), Wide(mode));
}

static void MakeFolder(const char* path)
{
    CreateDirectoryW(Wide(path), NULL);
}

static bool RemoveOne(const char* path)
{
    const wchar_t* wide = Wide(path);
    bool folder = (GetFileAttributesW(wide) & FILE_ATTRIBUTE_DIRECTORY) != 0;
    SetFileAttributesW(wide, FILE_ATTRIBUTE_NORMAL); /* Git makes files read-only */
    return folder ? RemoveDirectoryW(wide) : DeleteFileW(wide);
}

bool IsFolder(const char* path)
{
    DWORD attributes = GetFileAttributesW(Wide(path));
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY);
}

bool IsFile(const char* path)
{
    DWORD attributes = GetFileAttributesW(Wide(path));
    return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_DIRECTORY);
}

/* With the capitals that the disk has, as the Python programs of O3DE write them. */
static char* TruePath(const wchar_t* path, DWORD size, DWORD capacity)
{
    wchar_t found[32768] = L"";
    HANDLE file;
    if (size == 0 || size >= capacity) return Format("?");
    file = CreateFileW(path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
    if (file == INVALID_HANDLE_VALUE) return Narrow(path);
    size = GetFinalPathNameByHandleW(file, found, COUNT(found), 0);
    CloseHandle(file);
    /* The answer starts with \\?\ and can also be the place behind a link. Only the capitals are of use here. */
    return size > 4 && size < COUNT(found) && SamePath(Narrow(found + 4), Narrow(path)) ? Narrow(found + 4) : Narrow(path);
}

static char* ProgramPath(void)
{
    wchar_t path[32768];
    return TruePath(path, GetModuleFileNameW(NULL, path, COUNT(path)), COUNT(path));
}

static char* CurrentFolder(void)
{
    wchar_t path[32768];
    return TruePath(path, GetCurrentDirectoryW(COUNT(path), path), COUNT(path));
}

bool SamePath(const char* a, const char* b)
{
    return CompareStringOrdinal(Wide(a), -1, Wide(b), -1, TRUE) == CSTR_EQUAL;
}

const char* HomeFolder(void)
{
    const wchar_t* home = _wgetenv(L"USERPROFILE");
    return home ? Narrow(home) : "";
}

#else

static Kind Look(const char* path)
{
    struct stat status;
    if (lstat(path, &status) != 0) return KIND_NOTHING;
    return S_ISDIR(status.st_mode) ? KIND_FOLDER : S_ISREG(status.st_mode) ? KIND_FILE : KIND_OTHER;
}

static Names NamesIn(const char* folder)
{
    Names names = { 0 };
    struct dirent* item;
    DIR* search = opendir(folder);
    if (!search) Fail("%s cannot be read.", folder);
    while ((item = readdir(search)) != NULL)
    {
        if (strcmp(item->d_name, ".") != 0 && strcmp(item->d_name, "..") != 0) AddName(&names, Format("%s", item->d_name));
    }
    closedir(search);
    return names;
}

static FILE* Open(const char* path, const char* mode)
{
    return fopen(path, mode);
}

static void MakeFolder(const char* path)
{
    mkdir(path, 0777);
}

static bool RemoveOne(const char* path)
{
    return remove(path) == 0;
}

bool IsFolder(const char* path)
{
    struct stat status;
    return stat(path, &status) == 0 && S_ISDIR(status.st_mode);
}

bool IsFile(const char* path)
{
    struct stat status;
    return stat(path, &status) == 0 && S_ISREG(status.st_mode);
}

static char* ProgramPath(void)
{
    char path[4096];
    ssize_t size = readlink("/proc/self/exe", path, sizeof(path) - 1);
    path[size > 0 ? size : 0] = 0;
    return Format("%s", path);
}

static char* CurrentFolder(void)
{
    char path[4096];
    return Format("%s", getcwd(path, sizeof(path)) ? path : "");
}

bool SamePath(const char* a, const char* b)
{
    return strcmp(a, b) == 0;
}

const char* HomeFolder(void)
{
    const char* home = getenv("HOME");
    return home ? home : "";
}

#endif

Text Load(const char* path)
{
    Text text = { 0 };
    char block[16384];
    size_t size;
    FILE* file = Open(path, "rb");
    if (!file) Fail("%s cannot be read.", path);
    AddBytes(&text, "", 0);
    while ((size = fread(block, 1, sizeof(block), file)) > 0) AddBytes(&text, block, size);
    if (ferror(file)) Fail("%s cannot be read.", path);
    fclose(file);
    return text;
}

void MakeFoldersAbove(const char* path)
{
    char *folders = Format("%s", path), *slash = folders;
    while (*slash && (slash = strchr(slash + 1, '/')) != NULL)
    {
        *slash = 0;
        MakeFolder(folders); /* fails for those that exist. If another one fails, writing the file fails too. */
        *slash = '/';
    }
}

void Save(const char* path, const Text* text)
{
    FILE* file;
    MakeFoldersAbove(path);
    file = Open(path, "wb");
    if (!file || fwrite(text->data, 1, text->size, file) != text->size || fclose(file) != 0) Fail("%s cannot be written.", path);
}

void Copy(const char* from, const char* to)
{
    Text text = Load(from);
    Save(to, &text);
}

void Remove(const char* path)
{
    Kind kind = Look(path);
    if (kind == KIND_NOTHING) return;
    if (kind == KIND_FOLDER)
    {
        Names names = NamesIn(path);
        size_t i;
        for (i = 0; i < names.count; ++i) Remove(Format("%s/%s", path, names.items[i]));
    }
    if (!RemoveOne(path)) Fail("%s cannot be removed.", path);
}

static void ListInto(Names* files, const char* folder, const char* prefix)
{
    Names names = NamesIn(folder);
    size_t i;
    SortNames(&names);
    for (i = 0; i < names.count; ++i)
    {
        const char* path = Format("%s/%s", folder, names.items[i]);
        Kind kind = Look(path);
        if (kind == KIND_FILE) AddName(files, Format("%s%s", prefix, names.items[i]));
        if (kind == KIND_FOLDER) ListInto(files, path, Format("%s%s/", prefix, names.items[i]));
    }
}

Names ListFiles(const char* folder)
{
    Names files = { 0 };
    ListInto(&files, folder, "");
    return files;
}

/* Looks in the folder and in the ones above it. */
static bool FindGem(char* path)
{
    for (;;)
    {
        char* slash;
        if (IsFile(Format("%s/Code/Include/OpenCryBridge/BridgeAbi.h", path))) return true;
        slash = strrchr(path, '/');
        if (!slash) return false;
        *slash = 0;
    }
}

const char* GemFolder(void)
{
    static char* gem;
    if (!gem)
    {
        gem = ProgramPath();
        if (!FindGem(gem))
        {
            gem = CurrentFolder();
            if (!FindGem(gem)) Fail("The Gem was not found. Start this program inside the folder OpenCryBridge.");
        }
    }
    return gem;
}

const char* FolderOf(const char* gem)
{
    const char *own = GemFolder(), *slash = strrchr(own, '/');
    return strcmp(gem, "OpenCryBridge") == 0 ? own : Format("%.*s/%s", (int)(slash - own), own, gem);
}

/* ---------- programs ---------- */

#ifdef _WIN32

/* The reverse of how Windows programs split their command line: a \ counts double in front of a quote. */
static void AddQuoted(Text* line, const char* argument)
{
    bool quote = !*argument || strpbrk(argument, " \t\"");
    size_t slashes = 0;
    if (line->size) AddBytes(line, " ", 1);
    if (quote) AddBytes(line, "\"", 1);
    for (;; ++argument)
    {
        if (*argument == '\\')
        {
            ++slashes;
            continue;
        }
        if (*argument == '"' || (!*argument && quote)) slashes *= 2;
        while (slashes)
        {
            AddBytes(line, "\\", 1);
            --slashes;
        }
        if (!*argument) break;
        if (*argument == '"') AddBytes(line, "\\", 1);
        AddBytes(line, argument, 1);
    }
    if (quote) AddBytes(line, "\"", 1);
}

int Run(const char* folder, Text* output, const char* const* arguments)
{
    SECURITY_ATTRIBUTES inherit = { sizeof(inherit), NULL, TRUE };
    STARTUPINFOW start = { 0 };
    PROCESS_INFORMATION process;
    HANDLE reader = NULL, writer = NULL;
    DWORD code = 1;
    Text line = { 0 };
    char *program = Format("%s", arguments[0]), *at;
    for (at = program; *at; ++at)
    {
        if (*at == '/') *at = '\\';
    }
    AddQuoted(&line, program);
    while (*++arguments) AddQuoted(&line, *arguments);
    fflush(stdout);

    start.cb = sizeof(start);
    start.dwFlags = STARTF_USESTDHANDLES;
    start.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    start.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    start.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    if (output)
    {
        AddBytes(output, "", 0);
        if (!CreatePipe(&reader, &writer, &inherit, 0)) Fail("No pipe for %s.", program);
        SetHandleInformation(reader, HANDLE_FLAG_INHERIT, 0);
        start.hStdOutput = writer;
    }
    if (!CreateProcessW(NULL, Wide(line.data), NULL, NULL, TRUE, 0, NULL, folder ? Wide(folder) : NULL, &start, &process)) return -1;
    if (output)
    {
        char block[4096];
        DWORD size;
        CloseHandle(writer);
        while (ReadFile(reader, block, sizeof(block), &size, NULL) && size > 0) AddBytes(output, block, size);
        CloseHandle(reader);
    }
    WaitForSingleObject(process.hProcess, INFINITE);
    GetExitCodeProcess(process.hProcess, &code);
    CloseHandle(process.hProcess);
    CloseHandle(process.hThread);
    return (int)code;
}

static UINT s_codePage;

static void RestoreConsole(void)
{
    SetConsoleOutputCP(s_codePage);
}

void StartProgram(int* count, char*** arguments)
{
    int i;
    wchar_t** wide = CommandLineToArgvW(GetCommandLineW(), count);
    *arguments = Allocate(((size_t)*count + 1) * sizeof(char*));
    for (i = 0; i < *count; ++i) (*arguments)[i] = Narrow(wide[i]);
    s_codePage = GetConsoleOutputCP();
    if (s_codePage && SetConsoleOutputCP(CP_UTF8)) atexit(RestoreConsole);
}

#else

int Run(const char* folder, Text* output, const char* const* arguments)
{
    int ends[2], status;
    pid_t child;
    fflush(stdout);
    if (output)
    {
        AddBytes(output, "", 0);
        if (pipe(ends) != 0) Fail("No pipe for %s.", arguments[0]);
    }
    child = fork();
    if (child < 0) Fail("%s did not start.", arguments[0]);
    if (child == 0)
    {
        if (output)
        {
            dup2(ends[1], STDOUT_FILENO);
            close(ends[0]);
            close(ends[1]);
        }
        if (!folder || chdir(folder) == 0) execvp(arguments[0], (char* const*)arguments);
        _exit(127);
    }
    if (output)
    {
        char block[4096];
        ssize_t size;
        close(ends[1]);
        while ((size = read(ends[0], block, sizeof(block))) > 0) AddBytes(output, block, (size_t)size);
        close(ends[0]);
    }
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status)) return 1;
    return WEXITSTATUS(status) == 127 ? -1 : WEXITSTATUS(status);
}

void StartProgram(int* count, char*** arguments)
{
    (void)count;
    (void)arguments;
}

#endif

void MustRun(const char* folder, const char* const* arguments)
{
    const char* const* argument;
    int code;
    printf("+");
    for (argument = arguments; *argument; ++argument) printf(" %s", *argument);
    printf("\n");
    code = Run(folder, NULL, arguments);
    if (code < 0) Fail("%s did not start. Is it installed?", arguments[0]);
    if (code > 0) Fail("%s failed.", arguments[0]);
}
