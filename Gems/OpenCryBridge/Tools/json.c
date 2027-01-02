/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include "ocb.h"

#include <inttypes.h>
#include <math.h>
#include <stdlib.h>

/* ---------- making and finding values ---------- */

Json* JsonNew(JsonKind kind)
{
    Json* value = Allocate(sizeof(Json));
    value->kind = kind;
    return value;
}

Json* JsonString(const char* text)
{
    Json* value = JsonNew(JSON_STRING);
    value->text = text;
    return value;
}

Json* JsonId(uint64_t id)
{
    Json* value = JsonNew(JSON_NUMBER);
    value->text = Format("%" PRIu64, id);
    return value;
}

/* The shortest text that reads back as the same number, such as 0.1, 90.0 or 1e-05. */
Json* JsonNumber(double number)
{
    Json* value = JsonNew(JSON_NUMBER);
    char text[40], *e;
    int digits = 0, exponent;
    do
    {
        snprintf(text, sizeof(text), "%.*e", digits, number);
    } while (strtod(text, NULL) != number && ++digits < 17);
    e = strchr(text, 'e');
    if (!e) Fail("A number is not finite.");
    exponent = atoi(e + 1);
    if (exponent < -4 || exponent > 15)
    {
        *e = 0;
        value->text = Format("%se%c%02d", text, exponent < 0 ? '-' : '+', abs(exponent));
    }
    else
    {
        value->text = Format("%.*f", digits > exponent ? digits - exponent : 1, number);
    }
    return value;
}

Json* JsonAppend(Json* array, const Json* value)
{
    Json* copy = Allocate(sizeof(Json));
    *copy = *value;
    copy->key = NULL;
    copy->next = NULL;
    if (array->last) array->last->next = copy;
    else array->first = copy;
    array->last = copy;
    return copy;
}

Json* JsonPut(Json* object, const char* key, const Json* value)
{
    Json* item = (Json*)JsonGet(object, key);
    if (item)
    {
        Json* next = item->next;
        *item = *value;
        item->next = next;
    }
    else
    {
        item = JsonAppend(object, value);
    }
    item->key = key;
    return item;
}

const Json* JsonGet(const Json* object, const char* key)
{
    const Json* item = object && object->kind == JSON_OBJECT ? object->first : NULL;
    while (item && strcmp(item->key, key) != 0) item = item->next;
    return item;
}

int JsonCount(const Json* value)
{
    const Json* item;
    int count = 0;
    for (item = value->first; item; item = item->next) ++count;
    return count;
}

/* ---------- UTF-8 ---------- */

/* Returns what follows the character, or NULL when it is not UTF-8. */
static const char* ReadCharacter(const char* at, uint32_t* character)
{
    static const uint32_t smallest[] = { 0, 0, 0x80, 0x800, 0x10000 };
    unsigned char first = (unsigned char)*at;
    int size = first < 0x80 ? 1 : first >> 5 == 6 ? 2 : first >> 4 == 14 ? 3 : first >> 3 == 30 ? 4 : 0, i;
    if (size == 0) return NULL;
    *character = size == 1 ? first : first & (0x7Fu >> size);
    for (i = 1; i < size; ++i)
    {
        if (((unsigned char)at[i] & 0xC0) != 0x80) return NULL;
        *character = *character << 6 | ((unsigned char)at[i] & 0x3F);
    }
    return *character >= smallest[size] && *character <= 0x10FFFF ? at + size : NULL;
}

static void AddCharacter(Text* text, uint32_t character)
{
    char bytes[4];
    int size = character < 0x80 ? 1 : character < 0x800 ? 2 : character < 0x10000 ? 3 : 4, i;
    for (i = size - 1; i > 0; --i)
    {
        bytes[i] = (char)(0x80 | (character & 0x3F));
        character >>= 6;
    }
    bytes[0] = (char)(size == 1 ? character : (0xF00u >> size & 0xFF) | character);
    AddBytes(text, bytes, (size_t)size);
}

/* ---------- reading ---------- */

typedef struct Reader
{
    const char* at;
    const char* error;
    int depth;
} Reader;

static Json* Wrong(Reader* reader, const char* error)
{
    if (!reader->error) reader->error = error;
    return NULL;
}

static void SkipSpace(Reader* reader)
{
    reader->at += strspn(reader->at, " \t\r\n");
}

static bool Take(Reader* reader, const char* word)
{
    if (!StartsWith(reader->at, word)) return false;
    reader->at += strlen(word);
    return true;
}

static bool ReadHex(Reader* reader, uint32_t* character)
{
    int i;
    *character = 0;
    for (i = 0; i < 4; ++i)
    {
        static const char digits[] = "0123456789abcdefABCDEF";
        const char* digit = *reader->at ? strchr(digits, *reader->at) : NULL;
        if (!digit) return false;
        *character = *character << 4 | (uint32_t)(digit - digits < 16 ? digit - digits : digit - digits - 6);
        ++reader->at;
    }
    return true;
}

/* Starts behind the opening quote. */
static const char* ReadString(Reader* reader)
{
    Text text = { 0 };
    AddBytes(&text, "", 0);
    for (;;)
    {
        uint32_t character, second;
        const char* next = ReadCharacter(reader->at, &character);
        if (!next) return Wrong(reader, "a text that is not UTF-8"), NULL;
        if (character < 0x20) return Wrong(reader, "a text without its closing quote"), NULL;
        reader->at = next;
        if (character == '"') return text.data;
        if (character == '\\')
        {
            static const char from[] = "\"\\/bfnrt", to[] = "\"\\/\b\f\n\r\t";
            const char* escape = *reader->at ? strchr(from, *reader->at) : NULL;
            if (escape)
            {
                ++reader->at;
                character = (uint32_t)to[escape - from];
            }
            else if (!Take(reader, "u") || !ReadHex(reader, &character) || character == 0)
            {
                return Wrong(reader, "a \\ that is not followed by something known"), NULL;
            }
            else if (character >= 0xD800 && character < 0xDC00 && StartsWith(reader->at, "\\u"))
            {
                /* Characters above 0xFFFF come in two halves. */
                const char* back = reader->at;
                reader->at += 2;
                if (ReadHex(reader, &second) && second >= 0xDC00 && second < 0xE000)
                {
                    character = 0x10000 + ((character - 0xD800) << 10) + (second - 0xDC00);
                }
                else
                {
                    reader->at = back;
                }
            }
        }
        AddCharacter(&text, character);
    }
}

static Json* ReadNumber(Reader* reader)
{
    const char *start = reader->at, *at = start, *digits;
    bool whole = true;
    char* text;
    at += *at == '-';
    digits = at;
    at += strspn(at, "0123456789");
    if (at == digits || (*digits == '0' && at - digits > 1)) return Wrong(reader, "something that is no value");
    if (*at == '.')
    {
        digits = ++at;
        at += strspn(at, "0123456789");
        if (at == digits) return Wrong(reader, "a number that ends with a point");
        whole = false;
    }
    if (*at == 'e' || *at == 'E')
    {
        ++at;
        at += *at == '-' || *at == '+';
        digits = at;
        at += strspn(at, "0123456789");
        if (at == digits) return Wrong(reader, "a number without its exponent");
        whole = false;
    }
    reader->at = at;
    text = Format("%.*s", (int)(at - start), start);
    if (whole)
    {
        Json* value = JsonNew(JSON_NUMBER);
        value->text = strcmp(text, "-0") == 0 ? "0" : text;
        return value;
    }
    return isfinite(strtod(text, NULL)) ? JsonNumber(strtod(text, NULL)) : Wrong(reader, "a number that is too large");
}

static Json* ReadValue(Reader* reader);

static Json* ReadItems(Reader* reader, JsonKind kind)
{
    Json* value = JsonNew(kind);
    const char* end = kind == JSON_OBJECT ? "}" : "]";
    if (++reader->depth > 1000) return Wrong(reader, "too many levels");
    SkipSpace(reader);
    if (Take(reader, end)) return --reader->depth, value;
    for (;;)
    {
        const char* key = NULL;
        Json* item;
        SkipSpace(reader);
        if (kind == JSON_OBJECT)
        {
            if (!Take(reader, "\"")) return Wrong(reader, "no name where one is needed");
            key = ReadString(reader);
            if (!key) return NULL;
            SkipSpace(reader);
            if (!Take(reader, ":")) return Wrong(reader, "no : after a name");
        }
        item = ReadValue(reader);
        if (!item) return NULL;
        if (key) JsonPut(value, key, item);
        else JsonAppend(value, item);
        SkipSpace(reader);
        if (Take(reader, end)) return --reader->depth, value;
        if (!Take(reader, ",")) return Wrong(reader, "no , between two values");
    }
}

static Json* ReadValue(Reader* reader)
{
    SkipSpace(reader);
    if (Take(reader, "{")) return ReadItems(reader, JSON_OBJECT);
    if (Take(reader, "[")) return ReadItems(reader, JSON_ARRAY);
    if (Take(reader, "null")) return JsonNew(JSON_NULL);
    if (Take(reader, "false")) return JsonNew(JSON_FALSE);
    if (Take(reader, "true")) return JsonNew(JSON_TRUE);
    if (Take(reader, "\""))
    {
        const char* text = ReadString(reader);
        return text ? JsonString(text) : NULL;
    }
    return ReadNumber(reader);
}

Json* ReadJson(const char* text, const char** error)
{
    Reader reader = { 0 };
    Json* value;
    reader.at = text;
    value = ReadValue(&reader);
    SkipSpace(&reader);
    if (value && *reader.at) value = Wrong(&reader, "something behind its end");
    if (!value)
    {
        int line = 1;
        for (; text < reader.at; ++text) line += *text == '\n';
        *error = Format("line %d has %s", line, reader.error);
    }
    return value;
}

/* ---------- writing ---------- */

static void WriteString(Text* text, const char* string)
{
    AddBytes(text, "\"", 1);
    while (*string)
    {
        static const char from[] = "\"\\\b\f\n\r\t", to[] = "\"\\bfnrt";
        const char* escape = strchr(from, *string);
        uint32_t character;
        if (escape)
        {
            Add(text, "\\%c", to[escape - from]);
            ++string;
            continue;
        }
        string = ReadCharacter(string, &character);
        if (!string) Fail("A text is not UTF-8.");
        if (character >= 0x10000)
        {
            Add(text, "\\u%04x", 0xD800 + (unsigned)((character - 0x10000) >> 10));
            character = 0xDC00 + ((character - 0x10000) & 0x3FF);
        }
        if (character < 0x20 || character > 0x7E) Add(text, "\\u%04x", (unsigned)character);
        else AddCharacter(text, character);
    }
    AddBytes(text, "\"", 1);
}

static void WriteValue(Text* text, const Json* value, int indent, int depth)
{
    static const char* const words[] = { "null", "false", "true" };
    const Json* item;
    bool object = value->kind == JSON_OBJECT;
    if (value->kind == JSON_STRING)
    {
        WriteString(text, value->text);
        return;
    }
    if (value->kind < JSON_ARRAY)
    {
        Add(text, "%s", value->kind == JSON_NUMBER ? value->text : words[value->kind]);
        return;
    }
    Add(text, object ? "{" : "[");
    for (item = value->first; item; item = item->next)
    {
        Add(text, "%s\n%*s", item == value->first ? "" : ",", indent * (depth + 1), "");
        if (object)
        {
            WriteString(text, item->key);
            Add(text, ": ");
        }
        WriteValue(text, item, indent, depth + 1);
    }
    if (value->first) Add(text, "\n%*s", indent * depth, "");
    Add(text, object ? "}" : "]");
}

void WriteJson(Text* text, const Json* value, int indent)
{
    WriteValue(text, value, indent, 0);
}
