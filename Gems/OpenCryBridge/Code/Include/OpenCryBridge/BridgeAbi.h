/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * The boundary between the engine and C#. Plain C, no C++ types, no exceptions.
 *
 * Units on this boundary are always O3DE units: metres, right-handed, Z up, Y forward.
 * Strings are UTF-8 and only valid for the duration of the call that passes them.
 * Every function must be called on the main thread.
 *
 * Changing a struct means raising OCB_ABI_VERSION and updating Managed/OpenCry.Managed/Abi.cs.
 */
#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OCB_ABI_VERSION 3u

typedef uint64_t OcbEntity;   /* AZ::EntityId value; 0 is "none" */
typedef uint64_t OcbInstance; /* managed behaviour handle; 0 is "none" */

/* What panels take from the game, for capture_input. */
#define OCB_CAPTURE_CURSOR 1   /* shows the cursor, and mouse movement no longer turns the player */
#define OCB_CAPTURE_MOUSE 2    /* the cursor is over a panel, which gets the buttons and the wheel */
#define OCB_CAPTURE_KEYBOARD 4 /* a panel has the keyboard, for example a text field */

typedef struct OcbVec3
{
    float x, y, z;
} OcbVec3;

typedef struct OcbTransform
{
    OcbVec3 position;
    float qx, qy, qz, qw;
    float scale; /* O3DE entities have uniform scale */
} OcbTransform;

typedef struct OcbRayHit
{
    OcbEntity entity;
    OcbVec3 position;
    OcbVec3 normal;
    float distance;
} OcbRayHit;

typedef struct OcbScreen
{
    int32_t width, height;    /* pixels */
    float cursor_x, cursor_y; /* 0..1 from the top left */
} OcbScreen;

typedef enum OcbLogLevel
{
    OCB_LOG_INFO = 0,
    OCB_LOG_WARNING = 1,
    OCB_LOG_ERROR = 2
} OcbLogLevel;

/* Implemented by the engine. Functions returning int32_t return 1 on success, 0 on failure. */
typedef struct OcbHostApi
{
    uint32_t version;
    uint32_t size;
    void* context; /* passed back as the first argument of every call */

    void (*log)(void* context, int32_t level, const char* message);
    int32_t (*execute_command)(void* context, const char* command);
    /* Copies up to capacity bytes including the terminator. Returns the full length without it, or -1. */
    int32_t (*get_cvar)(void* context, const char* name, char* buffer, int32_t capacity);

    int32_t (*entity_exists)(void* context, OcbEntity entity);
    int32_t (*entity_name)(void* context, OcbEntity entity, char* buffer, int32_t capacity);
    OcbEntity (*entity_find)(void* context, const char* name);
    OcbEntity (*entity_parent)(void* context, OcbEntity entity);

    /* Batched: one crossing for any number of entities. Return how many succeeded. */
    int32_t (*get_transforms)(void* context, const OcbEntity* entities, OcbTransform* out, int32_t count);
    int32_t (*set_transforms)(void* context, const OcbEntity* entities, const OcbTransform* in, int32_t count);

    int32_t (*raycast)(void* context, OcbVec3 start, OcbVec3 direction, float distance, OcbEntity ignore, OcbRayHit* hit);
    int32_t (*get_velocity)(void* context, OcbEntity entity, OcbVec3* out);
    int32_t (*set_velocity)(void* context, OcbEntity entity, OcbVec3 velocity);
    int32_t (*apply_impulse)(void* context, OcbEntity entity, OcbVec3 impulse);

    /* Current value of an O3DE input channel such as "keyboard_key_alphanumeric_W". */
    float (*get_input)(void* context, const char* channel);

    /* Creates an active entity with a transform. Returns 0 when there is no running game. */
    OcbEntity (*entity_create)(void* context, const char* name, const OcbTransform* transform);
    /* Removes an entity and its children at the end of the frame. */
    int32_t (*entity_destroy)(void* context, OcbEntity entity);
    /* Keeps the world transform. parent 0 detaches. */
    int32_t (*entity_set_parent)(void* context, OcbEntity entity, OcbEntity parent);

    /* Debug lines for this frame. points holds count positions, two for each line. */
    void (*draw_lines)(void* context, const OcbVec3* points, int32_t count, float r, float g, float b, float a);
    /* Collision surfaces of static bodies in a box, three positions a triangle, counter-clockwise from outside.
       Returns the number of positions, which may be more than capacity. */
    int32_t (*collect_triangles)(void* context, OcbVec3 min, OcbVec3 max, OcbVec3* out, int32_t capacity);

    /* Adds a command to the engine console. It comes back through run_command. */
    int32_t (*register_command)(void* context, const char* name, const char* help);

    /* Returns 0 when nothing can show an overlay, as on a server. */
    int32_t (*get_screen)(void* context, OcbScreen* out);
    /* Shows an RGBA image with straight alpha over the game until the next call. null hides it. */
    int32_t (*show_overlay)(void* context, const uint8_t* pixels, int32_t width, int32_t height);
    void (*capture_input)(void* context, int32_t flags); /* OCB_CAPTURE_ flags. get_input leaves out what they take. */
} OcbHostApi;

/* Filled in by the managed runtime. */
typedef struct OcbManagedApi
{
    uint32_t version;
    uint32_t size;

    /* path is a compiled .dll, or a directory of .cs files that is watched and hot reloaded. */
    int32_t (*load_scripts)(const char* path);
    /* properties_json is a flat object of string values, or null. */
    OcbInstance (*create)(OcbEntity entity, const char* type_name, const char* properties_json);
    void (*destroy)(OcbInstance instance);
    int32_t (*set_enabled)(OcbInstance instance, int32_t enabled);
    int32_t (*set_property)(OcbInstance instance, const char* name, const char* value);
    int32_t (*get_property)(OcbInstance instance, const char* name, char* buffer, int32_t capacity);
    /* JSON list of script types and their properties, for editors. Same length rules as get_cvar. */
    int32_t (*describe_types)(char* buffer, int32_t capacity);
    void (*tick)(double now, float delta);
    void (*fixed_tick)(float delta);
    void (*shutdown)(void);

    /* The whole line of a command added with register_command. */
    int32_t (*run_command)(const char* line);
    /* Input in the order it happened. value is 0 on release. */
    void (*input_event)(const char* channel, float value);
    void (*text_input)(const char* text);
} OcbManagedApi;

/* Managed entry point: OpenCry.Bridge.Initialize. Returns 1 on success. */
typedef int32_t (*OcbInitializeFn)(const OcbHostApi* host, OcbManagedApi* managed);

#ifdef __cplusplus
}
#endif
