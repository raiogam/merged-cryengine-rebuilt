#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""OpenCryBridge for Open 3D Engine, as one text file.

Save this text as OpenCryBridge.py and run:  python3 OpenCryBridge.py <folder>
It creates the Gems OpenCryBridge, OpenCryBridgeUi and OpenCryCommunity in <folder>. Then read OpenCryBridge/README.md.
"""
import sys
from pathlib import Path

FILES = {}

FILES['OpenCryBridge/.gitignore'] = '''
# Build output. External/ holds the imported s&box sources and is committed.
bin/
obj/
build/
build.log
__pycache__/
logs/
'''

FILES['OpenCryBridge/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

if(COMMAND o3de_gem_setup)
    o3de_gem_setup("OpenCryBridge")
    add_subdirectory(Code)
else()
    # Outside O3DE this builds only the engine-free parts and their tests.
    cmake_minimum_required(VERSION 3.22)
    project(OpenCryBridgeStandalone C CXX)
    enable_testing()
    add_subdirectory(Tests)
endif()
'''

FILES['OpenCryBridge/Code/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

o3de_pal_dir(pal_dir ${CMAKE_CURRENT_LIST_DIR}/Platform/${PAL_PLATFORM_NAME} "${gem_restricted_path}" "${gem_path}" "${gem_parent_relative_path}")
include(${pal_dir}/PAL_${PAL_PLATFORM_NAME_LOWERCASE}.cmake OPTIONAL)
if(NOT PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED)
    return()
endif()

ly_add_target(
    NAME ${gem_name}.API INTERFACE
    NAMESPACE Gem
    FILES_CMAKE
        opencrybridge_api_files.cmake
    INCLUDE_DIRECTORIES
        INTERFACE
            Include
    BUILD_DEPENDENCIES
        INTERFACE
            AZ::AzCore
)

ly_add_target(
    NAME ${gem_name} ${PAL_TRAIT_MONOLITHIC_DRIVEN_MODULE_TYPE}
    NAMESPACE Gem
    FILES_CMAKE
        opencrybridge_files.cmake
    INCLUDE_DIRECTORIES
        PUBLIC
            Include
        PRIVATE
            Source
    BUILD_DEPENDENCIES
        PUBLIC
            Gem::${gem_name}.API
        PRIVATE
            AZ::AzFramework
            Legacy::CryCommon
            ${CMAKE_DL_LIBS}
)

ly_add_source_properties(
    SOURCES
        Source/Clients/Module.cpp
    PROPERTY COMPILE_DEFINITIONS
        VALUES
            O3DE_GEM_NAME=${gem_name}
            O3DE_GEM_VERSION=${gem_version}
)

foreach(variant Clients Servers Unified Tools Builders)
    ly_create_alias(NAME ${gem_name}.${variant} NAMESPACE Gem TARGETS Gem::${gem_name})
    ly_create_alias(NAME ${gem_name}.${variant}.API NAMESPACE Gem TARGETS Gem::${gem_name}.API)
endforeach()

o3de_add_variant_dependencies_for_gem_dependencies(GEM_NAME ${gem_name} VARIANTS Clients Servers Unified Tools Builders)
'''

FILES['OpenCryBridge/Code/Include/OpenCryBridge/BridgeAbi.h'] = '''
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
'''

FILES['OpenCryBridge/Code/Include/OpenCryBridge/OpenCryBridgeBus.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>
#include <OpenCryBridge/OpenCryBridgeTypeIds.h>

#include <AzCore/Component/ComponentBus.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/std/containers/map.h>
#include <AzCore/std/string/string.h>

namespace OpenCryBridge
{
    using PropertyMap = AZStd::map<AZStd::string, AZStd::string>;

    //! The managed runtime, for C++ callers. Main thread only.
    class Requests
    {
    public:
        AZ_RTTI(Requests, RequestsTypeId);
        virtual ~Requests() = default;

        //! False when .NET or the built C# assemblies are missing. The reason is in the log.
        virtual bool IsRunning() const = 0;
        //! Loads a compiled assembly, or a directory of .cs files that is then watched for changes.
        virtual bool LoadScripts(const AZStd::string& path) = 0;
        virtual OcbInstance CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties) = 0;
        virtual void DestroyScript(OcbInstance instance) = 0;
        virtual bool SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value) = 0;
        virtual AZStd::string GetScriptProperty(OcbInstance instance, const AZStd::string& name) const = 0;
        //! JSON list of script classes and their editable properties.
        virtual AZStd::string DescribeScripts() const = 0;
    };
    using Interface = AZ::Interface<Requests>;

    //! Shows the picture of the C# panels. Another Gem registers it, so that this one needs no renderer.
    //! OpenCryBridgeUi does it with LyShine. Main thread only.
    class Overlay
    {
    public:
        AZ_RTTI(Overlay, OverlayTypeId);
        virtual ~Overlay() = default;

        //! Size of the game view in pixels. False while there is none.
        virtual bool GetSize(int32_t& width, int32_t& height) const = 0;
        //! RGBA with straight alpha, top row first, copied before returning. Null hides the overlay.
        virtual bool Show(const uint8_t* pixels, int32_t width, int32_t height) = 0;
    };
    using OverlayInterface = AZ::Interface<Overlay>;

    //! The C# script on one entity. Also available to Lua and Script Canvas.
    class CSharpScriptRequests : public AZ::ComponentBus
    {
    public:
        AZ_RTTI(CSharpScriptRequests, CSharpScriptRequestsTypeId);
        virtual ~CSharpScriptRequests() = default;

        virtual bool SetProperty(const AZStd::string& name, const AZStd::string& value) = 0;
        virtual AZStd::string GetProperty(const AZStd::string& name) = 0;
    };
    using CSharpScriptRequestBus = AZ::EBus<CSharpScriptRequests>;
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Include/OpenCryBridge/OpenCryBridgeTypeIds.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

namespace OpenCryBridge
{
    inline constexpr const char* SystemComponentTypeId = "{D0128FC3-2A4F-45DE-96F4-EA8EA0319661}";
    inline constexpr const char* CSharpScriptComponentTypeId = "{C1B8D8E8-25BD-40BF-AA15-AF3B5AE30C61}";
    inline constexpr const char* ModuleTypeId = "{C07C6F8E-53D9-4043-A3B2-7BA3C381F935}";
    inline constexpr const char* RequestsTypeId = "{90895E63-7018-4ECE-85C2-13BC729BBBAB}";
    inline constexpr const char* CSharpScriptRequestsTypeId = "{483D4511-BE03-454C-BC18-64D4DD34F8A1}";
    inline constexpr const char* OverlayTypeId = "{4F0C5A07-8E52-4B0B-9C0E-6A4B0A2F7D31}";
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Include/OpenHeaders/Detect.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Generated by Scripts/generate_headers.py from Headers/catalog.txt. */

/* OPENHEADERS_HAS_X is 1 when the compiler can find X, else 0. Nothing is included here. */
#pragma once

#if __has_include(<3ds.h>)
#define OPENHEADERS_HAS_3DS_H 1
#else
#define OPENHEADERS_HAS_3DS_H 0
#endif
#if __has_include(<aio.h>)
#define OPENHEADERS_HAS_AIO_H 1
#else
#define OPENHEADERS_HAS_AIO_H 0
#endif
#if __has_include(<alloca.h>)
#define OPENHEADERS_HAS_ALLOCA_H 1
#else
#define OPENHEADERS_HAS_ALLOCA_H 0
#endif
#if __has_include(<alsa/asoundlib.h>)
#define OPENHEADERS_HAS_ALSA_ASOUNDLIB_H 1
#else
#define OPENHEADERS_HAS_ALSA_ASOUNDLIB_H 0
#endif
#if __has_include(<AL/alc.h>)
#define OPENHEADERS_HAS_AL_ALC_H 1
#else
#define OPENHEADERS_HAS_AL_ALC_H 0
#endif
#if __has_include(<AL/al.h>)
#define OPENHEADERS_HAS_AL_AL_H 1
#else
#define OPENHEADERS_HAS_AL_AL_H 0
#endif
#if __has_include(<ao/ao.h>)
#define OPENHEADERS_HAS_AO_AO_H 1
#else
#define OPENHEADERS_HAS_AO_AO_H 0
#endif
#if __has_include(<archive.h>)
#define OPENHEADERS_HAS_ARCHIVE_H 1
#else
#define OPENHEADERS_HAS_ARCHIVE_H 0
#endif
#if __has_include(<argp.h>)
#define OPENHEADERS_HAS_ARGP_H 1
#else
#define OPENHEADERS_HAS_ARGP_H 0
#endif
#if __has_include(<arpa/inet.h>)
#define OPENHEADERS_HAS_ARPA_INET_H 1
#else
#define OPENHEADERS_HAS_ARPA_INET_H 0
#endif
#if __has_include(<assert.h>)
#define OPENHEADERS_HAS_ASSERT_H 1
#else
#define OPENHEADERS_HAS_ASSERT_H 0
#endif
#if __has_include(<assimp/cimport.h>)
#define OPENHEADERS_HAS_ASSIMP_CIMPORT_H 1
#else
#define OPENHEADERS_HAS_ASSIMP_CIMPORT_H 0
#endif
#if __has_include(<assimp/Importer.hpp>)
#define OPENHEADERS_HAS_ASSIMP_IMPORTER_HPP 1
#else
#define OPENHEADERS_HAS_ASSIMP_IMPORTER_HPP 0
#endif
#if __has_include(<assimp/scene.h>)
#define OPENHEADERS_HAS_ASSIMP_SCENE_H 1
#else
#define OPENHEADERS_HAS_ASSIMP_SCENE_H 0
#endif
#if __has_include(<asterisk.h>)
#define OPENHEADERS_HAS_ASTERISK_H 1
#else
#define OPENHEADERS_HAS_ASTERISK_H 0
#endif
#if __has_include(<audioclient.h>)
#define OPENHEADERS_HAS_AUDIOCLIENT_H 1
#else
#define OPENHEADERS_HAS_AUDIOCLIENT_H 0
#endif
#if __has_include(<avro.h>)
#define OPENHEADERS_HAS_AVRO_H 1
#else
#define OPENHEADERS_HAS_AVRO_H 0
#endif
#if __has_include(<bitcoin/block.h>)
#define OPENHEADERS_HAS_BITCOIN_BLOCK_H 1
#else
#define OPENHEADERS_HAS_BITCOIN_BLOCK_H 0
#endif
#if __has_include(<box2d/box2d.h>)
#define OPENHEADERS_HAS_BOX2D_BOX2D_H 1
#else
#define OPENHEADERS_HAS_BOX2D_BOX2D_H 0
#endif
#if __has_include(<bson/bson.h>)
#define OPENHEADERS_HAS_BSON_BSON_H 1
#else
#define OPENHEADERS_HAS_BSON_BSON_H 0
#endif
#if __has_include(<btBulletCollisionCommon.h>)
#define OPENHEADERS_HAS_BTBULLETCOLLISIONCOMMON_H 1
#else
#define OPENHEADERS_HAS_BTBULLETCOLLISIONCOMMON_H 0
#endif
#if __has_include(<btBulletDynamicsCommon.h>)
#define OPENHEADERS_HAS_BTBULLETDYNAMICSCOMMON_H 1
#else
#define OPENHEADERS_HAS_BTBULLETDYNAMICSCOMMON_H 0
#endif
#if __has_include(<cairo/cairo.h>)
#define OPENHEADERS_HAS_CAIRO_CAIRO_H 1
#else
#define OPENHEADERS_HAS_CAIRO_CAIRO_H 0
#endif
#if __has_include(<cairo/cairo-pdf.h>)
#define OPENHEADERS_HAS_CAIRO_CAIRO_PDF_H 1
#else
#define OPENHEADERS_HAS_CAIRO_CAIRO_PDF_H 0
#endif
#if __has_include(<cbor.h>)
#define OPENHEADERS_HAS_CBOR_H 1
#else
#define OPENHEADERS_HAS_CBOR_H 0
#endif
#if __has_include(<chipmunk/chipmunk.h>)
#define OPENHEADERS_HAS_CHIPMUNK_CHIPMUNK_H 1
#else
#define OPENHEADERS_HAS_CHIPMUNK_CHIPMUNK_H 0
#endif
#if __has_include(<ch.h>)
#define OPENHEADERS_HAS_CH_H 1
#else
#define OPENHEADERS_HAS_CH_H 0
#endif
#if __has_include(<CL/cl.h>)
#define OPENHEADERS_HAS_CL_CL_H 1
#else
#define OPENHEADERS_HAS_CL_CL_H 0
#endif
#if __has_include(<codec2/codec2.h>)
#define OPENHEADERS_HAS_CODEC2_CODEC2_H 1
#else
#define OPENHEADERS_HAS_CODEC2_CODEC2_H 0
#endif
#if __has_include(<commdlg.h>)
#define OPENHEADERS_HAS_COMMDLG_H 1
#else
#define OPENHEADERS_HAS_COMMDLG_H 0
#endif
#if __has_include(<complex.h>)
#define OPENHEADERS_HAS_COMPLEX_H 1
#else
#define OPENHEADERS_HAS_COMPLEX_H 0
#endif
#if __has_include(<contiki.h>)
#define OPENHEADERS_HAS_CONTIKI_H 1
#else
#define OPENHEADERS_HAS_CONTIKI_H 0
#endif
#if __has_include(<cpio.h>)
#define OPENHEADERS_HAS_CPIO_H 1
#else
#define OPENHEADERS_HAS_CPIO_H 0
#endif
#if __has_include(<cs104_connection.h>)
#define OPENHEADERS_HAS_CS104_CONNECTION_H 1
#else
#define OPENHEADERS_HAS_CS104_CONNECTION_H 0
#endif
#if __has_include(<csp/csp.h>)
#define OPENHEADERS_HAS_CSP_CSP_H 1
#else
#define OPENHEADERS_HAS_CSP_CSP_H 0
#endif
#if __has_include(<ctype.h>)
#define OPENHEADERS_HAS_CTYPE_H 1
#else
#define OPENHEADERS_HAS_CTYPE_H 0
#endif
#if __has_include(<cuda_runtime.h>)
#define OPENHEADERS_HAS_CUDA_RUNTIME_H 1
#else
#define OPENHEADERS_HAS_CUDA_RUNTIME_H 0
#endif
#if __has_include(<cups/cups.h>)
#define OPENHEADERS_HAS_CUPS_CUPS_H 1
#else
#define OPENHEADERS_HAS_CUPS_CUPS_H 0
#endif
#if __has_include(<curl/curl.h>)
#define OPENHEADERS_HAS_CURL_CURL_H 1
#else
#define OPENHEADERS_HAS_CURL_CURL_H 0
#endif
#if __has_include(<d3d11.h>)
#define OPENHEADERS_HAS_D3D11_H 1
#else
#define OPENHEADERS_HAS_D3D11_H 0
#endif
#if __has_include(<d3d9.h>)
#define OPENHEADERS_HAS_D3D9_H 1
#else
#define OPENHEADERS_HAS_D3D9_H 0
#endif
#if __has_include(<dcmtk/dcmdata/dctk.h>)
#define OPENHEADERS_HAS_DCMTK_DCMDATA_DCTK_H 1
#else
#define OPENHEADERS_HAS_DCMTK_DCMDATA_DCTK_H 0
#endif
#if __has_include(<dirent.h>)
#define OPENHEADERS_HAS_DIRENT_H 1
#else
#define OPENHEADERS_HAS_DIRENT_H 0
#endif
#if __has_include(<dlfcn.h>)
#define OPENHEADERS_HAS_DLFCN_H 1
#else
#define OPENHEADERS_HAS_DLFCN_H 0
#endif
#if __has_include(<dos.h>)
#define OPENHEADERS_HAS_DOS_H 1
#else
#define OPENHEADERS_HAS_DOS_H 0
#endif
#if __has_include(<dpkg/dpkg.h>)
#define OPENHEADERS_HAS_DPKG_DPKG_H 1
#else
#define OPENHEADERS_HAS_DPKG_DPKG_H 0
#endif
#if __has_include(<dsound.h>)
#define OPENHEADERS_HAS_DSOUND_H 1
#else
#define OPENHEADERS_HAS_DSOUND_H 0
#endif
#if __has_include(<dxgi.h>)
#define OPENHEADERS_HAS_DXGI_H 1
#else
#define OPENHEADERS_HAS_DXGI_H 0
#endif
#if __has_include(<EnergyPlus/api/runtime.h>)
#define OPENHEADERS_HAS_ENERGYPLUS_API_RUNTIME_H 1
#else
#define OPENHEADERS_HAS_ENERGYPLUS_API_RUNTIME_H 0
#endif
#if __has_include(<enet/enet.h>)
#define OPENHEADERS_HAS_ENET_ENET_H 1
#else
#define OPENHEADERS_HAS_ENET_ENET_H 0
#endif
#if __has_include(<errno.h>)
#define OPENHEADERS_HAS_ERRNO_H 1
#else
#define OPENHEADERS_HAS_ERRNO_H 0
#endif
#if __has_include(<ethercat.h>)
#define OPENHEADERS_HAS_ETHERCAT_H 1
#else
#define OPENHEADERS_HAS_ETHERCAT_H 0
#endif
#if __has_include(<expat.h>)
#define OPENHEADERS_HAS_EXPAT_H 1
#else
#define OPENHEADERS_HAS_EXPAT_H 0
#endif
#if __has_include(<ext2fs/ext2fs.h>)
#define OPENHEADERS_HAS_EXT2FS_EXT2FS_H 1
#else
#define OPENHEADERS_HAS_EXT2FS_EXT2FS_H 0
#endif
#if __has_include(<fcntl.h>)
#define OPENHEADERS_HAS_FCNTL_H 1
#else
#define OPENHEADERS_HAS_FCNTL_H 0
#endif
#if __has_include(<fenv.h>)
#define OPENHEADERS_HAS_FENV_H 1
#else
#define OPENHEADERS_HAS_FENV_H 0
#endif
#if __has_include(<FLAC/all.h>)
#define OPENHEADERS_HAS_FLAC_ALL_H 1
#else
#define OPENHEADERS_HAS_FLAC_ALL_H 0
#endif
#if __has_include(<flatpak/flatpak.h>)
#define OPENHEADERS_HAS_FLATPAK_FLATPAK_H 1
#else
#define OPENHEADERS_HAS_FLATPAK_FLATPAK_H 0
#endif
#if __has_include(<float.h>)
#define OPENHEADERS_HAS_FLOAT_H 1
#else
#define OPENHEADERS_HAS_FLOAT_H 0
#endif
#if __has_include(<fmod.h>)
#define OPENHEADERS_HAS_FMOD_H 1
#else
#define OPENHEADERS_HAS_FMOD_H 0
#endif
#if __has_include(<fmtmsg.h>)
#define OPENHEADERS_HAS_FMTMSG_H 1
#else
#define OPENHEADERS_HAS_FMTMSG_H 0
#endif
#if __has_include(<fnmatch.h>)
#define OPENHEADERS_HAS_FNMATCH_H 1
#else
#define OPENHEADERS_HAS_FNMATCH_H 0
#endif
#if __has_include(<FreeRTOS.h>)
#define OPENHEADERS_HAS_FREERTOS_H 1
#else
#define OPENHEADERS_HAS_FREERTOS_H 0
#endif
#if __has_include(<ft2build.h>)
#define OPENHEADERS_HAS_FT2BUILD_H 1
#else
#define OPENHEADERS_HAS_FT2BUILD_H 0
#endif
#if __has_include(<ftw.h>)
#define OPENHEADERS_HAS_FTW_H 1
#else
#define OPENHEADERS_HAS_FTW_H 0
#endif
#if __has_include(<fuse3/fuse.h>)
#define OPENHEADERS_HAS_FUSE3_FUSE_H 1
#else
#define OPENHEADERS_HAS_FUSE3_FUSE_H 0
#endif
#if __has_include(<gb/gb.h>)
#define OPENHEADERS_HAS_GB_GB_H 1
#else
#define OPENHEADERS_HAS_GB_GB_H 0
#endif
#if __has_include(<gdal.h>)
#define OPENHEADERS_HAS_GDAL_H 1
#else
#define OPENHEADERS_HAS_GDAL_H 0
#endif
#if __has_include(<gd.h>)
#define OPENHEADERS_HAS_GD_H 1
#else
#define OPENHEADERS_HAS_GD_H 0
#endif
#if __has_include(<geos_c.h>)
#define OPENHEADERS_HAS_GEOS_C_H 1
#else
#define OPENHEADERS_HAS_GEOS_C_H 0
#endif
#if __has_include(<getopt.h>)
#define OPENHEADERS_HAS_GETOPT_H 1
#else
#define OPENHEADERS_HAS_GETOPT_H 0
#endif
#if __has_include(<GLFW/glfw3.h>)
#define OPENHEADERS_HAS_GLFW_GLFW3_H 1
#else
#define OPENHEADERS_HAS_GLFW_GLFW3_H 0
#endif
#if __has_include(<glib.h>)
#define OPENHEADERS_HAS_GLIB_H 1
#else
#define OPENHEADERS_HAS_GLIB_H 0
#endif
#if __has_include(<glob.h>)
#define OPENHEADERS_HAS_GLOB_H 1
#else
#define OPENHEADERS_HAS_GLOB_H 0
#endif
#if __has_include(<GL/glext.h>)
#define OPENHEADERS_HAS_GL_GLEXT_H 1
#else
#define OPENHEADERS_HAS_GL_GLEXT_H 0
#endif
#if __has_include(<GL/glu.h>)
#define OPENHEADERS_HAS_GL_GLU_H 1
#else
#define OPENHEADERS_HAS_GL_GLU_H 0
#endif
#if __has_include(<GL/gl.h>)
#define OPENHEADERS_HAS_GL_GL_H 1
#else
#define OPENHEADERS_HAS_GL_GL_H 0
#endif
#if __has_include(<gnunet/gnunet_util_lib.h>)
#define OPENHEADERS_HAS_GNUNET_GNUNET_UTIL_LIB_H 1
#else
#define OPENHEADERS_HAS_GNUNET_GNUNET_UTIL_LIB_H 0
#endif
#if __has_include(<gnuradio/fft/fft.h>)
#define OPENHEADERS_HAS_GNURADIO_FFT_FFT_H 1
#else
#define OPENHEADERS_HAS_GNURADIO_FFT_FFT_H 0
#endif
#if __has_include(<gromacs/trajectory/trajectoryframe.h>)
#define OPENHEADERS_HAS_GROMACS_TRAJECTORY_TRAJECTORYFRAME_H 1
#else
#define OPENHEADERS_HAS_GROMACS_TRAJECTORY_TRAJECTORYFRAME_H 0
#endif
#if __has_include(<grp.h>)
#define OPENHEADERS_HAS_GRP_H 1
#else
#define OPENHEADERS_HAS_GRP_H 0
#endif
#if __has_include(<gsm/gsm.h>)
#define OPENHEADERS_HAS_GSM_GSM_H 1
#else
#define OPENHEADERS_HAS_GSM_GSM_H 0
#endif
#if __has_include(<gtk/gtk.h>)
#define OPENHEADERS_HAS_GTK_GTK_H 1
#else
#define OPENHEADERS_HAS_GTK_GTK_H 0
#endif
#if __has_include(<gz/sim/Server.hh>)
#define OPENHEADERS_HAS_GZ_SIM_SERVER_HH 1
#else
#define OPENHEADERS_HAS_GZ_SIM_SERVER_HH 0
#endif
#if __has_include(<hb.h>)
#define OPENHEADERS_HAS_HB_H 1
#else
#define OPENHEADERS_HAS_HB_H 0
#endif
#if __has_include(<htslib/faidx.h>)
#define OPENHEADERS_HAS_HTSLIB_FAIDX_H 1
#else
#define OPENHEADERS_HAS_HTSLIB_FAIDX_H 0
#endif
#if __has_include(<htslib/sam.h>)
#define OPENHEADERS_HAS_HTSLIB_SAM_H 1
#else
#define OPENHEADERS_HAS_HTSLIB_SAM_H 0
#endif
#if __has_include(<htslib/vcf.h>)
#define OPENHEADERS_HAS_HTSLIB_VCF_H 1
#else
#define OPENHEADERS_HAS_HTSLIB_VCF_H 0
#endif
#if __has_include(<iconv.h>)
#define OPENHEADERS_HAS_ICONV_H 1
#else
#define OPENHEADERS_HAS_ICONV_H 0
#endif
#if __has_include(<iec61850_client.h>)
#define OPENHEADERS_HAS_IEC61850_CLIENT_H 1
#else
#define OPENHEADERS_HAS_IEC61850_CLIENT_H 0
#endif
#if __has_include(<imgui.h>)
#define OPENHEADERS_HAS_IMGUI_H 1
#else
#define OPENHEADERS_HAS_IMGUI_H 0
#endif
#if __has_include(<imgui_impl_opengl3.h>)
#define OPENHEADERS_HAS_IMGUI_IMPL_OPENGL3_H 1
#else
#define OPENHEADERS_HAS_IMGUI_IMPL_OPENGL3_H 0
#endif
#if __has_include(<imgui_impl_win32.h>)
#define OPENHEADERS_HAS_IMGUI_IMPL_WIN32_H 1
#else
#define OPENHEADERS_HAS_IMGUI_IMPL_WIN32_H 0
#endif
#if __has_include(<immintrin.h>)
#define OPENHEADERS_HAS_IMMINTRIN_H 1
#else
#define OPENHEADERS_HAS_IMMINTRIN_H 0
#endif
#if __has_include(<inttypes.h>)
#define OPENHEADERS_HAS_INTTYPES_H 1
#else
#define OPENHEADERS_HAS_INTTYPES_H 0
#endif
#if __has_include(<iso646.h>)
#define OPENHEADERS_HAS_ISO646_H 1
#else
#define OPENHEADERS_HAS_ISO646_H 0
#endif
#if __has_include(<itkImage.h>)
#define OPENHEADERS_HAS_ITKIMAGE_H 1
#else
#define OPENHEADERS_HAS_ITKIMAGE_H 0
#endif
#if __has_include(<jack/jack.h>)
#define OPENHEADERS_HAS_JACK_JACK_H 1
#else
#define OPENHEADERS_HAS_JACK_JACK_H 0
#endif
#if __has_include(<jpeglib.h>)
#define OPENHEADERS_HAS_JPEGLIB_H 1
#else
#define OPENHEADERS_HAS_JPEGLIB_H 0
#endif
#if __has_include(<json-c/json.h>)
#define OPENHEADERS_HAS_JSON_C_JSON_H 1
#else
#define OPENHEADERS_HAS_JSON_C_JSON_H 0
#endif
#if __has_include(<kernel.h>)
#define OPENHEADERS_HAS_KERNEL_H 1
#else
#define OPENHEADERS_HAS_KERNEL_H 0
#endif
#if __has_include(<ladspa.h>)
#define OPENHEADERS_HAS_LADSPA_H 1
#else
#define OPENHEADERS_HAS_LADSPA_H 0
#endif
#if __has_include(<langinfo.h>)
#define OPENHEADERS_HAS_LANGINFO_H 1
#else
#define OPENHEADERS_HAS_LANGINFO_H 0
#endif
#if __has_include(<lauxlib.h>)
#define OPENHEADERS_HAS_LAUXLIB_H 1
#else
#define OPENHEADERS_HAS_LAUXLIB_H 0
#endif
#if __has_include(<leptonica/allheaders.h>)
#define OPENHEADERS_HAS_LEPTONICA_ALLHEADERS_H 1
#else
#define OPENHEADERS_HAS_LEPTONICA_ALLHEADERS_H 0
#endif
#if __has_include(<lib3mf.h>)
#define OPENHEADERS_HAS_LIB3MF_H 1
#else
#define OPENHEADERS_HAS_LIB3MF_H 0
#endif
#if __has_include(<libavcodec/avcodec.h>)
#define OPENHEADERS_HAS_LIBAVCODEC_AVCODEC_H 1
#else
#define OPENHEADERS_HAS_LIBAVCODEC_AVCODEC_H 0
#endif
#if __has_include(<libavformat/avformat.h>)
#define OPENHEADERS_HAS_LIBAVFORMAT_AVFORMAT_H 1
#else
#define OPENHEADERS_HAS_LIBAVFORMAT_AVFORMAT_H 0
#endif
#if __has_include(<libdragon.h>)
#define OPENHEADERS_HAS_LIBDRAGON_H 1
#else
#define OPENHEADERS_HAS_LIBDRAGON_H 0
#endif
#if __has_include(<libgen.h>)
#define OPENHEADERS_HAS_LIBGEN_H 1
#else
#define OPENHEADERS_HAS_LIBGEN_H 0
#endif
#if __has_include(<libircclient.h>)
#define OPENHEADERS_HAS_LIBIRCCLIENT_H 1
#else
#define OPENHEADERS_HAS_LIBIRCCLIENT_H 0
#endif
#if __has_include(<liblas/capi/liblas.h>)
#define OPENHEADERS_HAS_LIBLAS_CAPI_LIBLAS_H 1
#else
#define OPENHEADERS_HAS_LIBLAS_CAPI_LIBLAS_H 0
#endif
#if __has_include(<libnova/libnova.h>)
#define OPENHEADERS_HAS_LIBNOVA_LIBNOVA_H 1
#else
#define OPENHEADERS_HAS_LIBNOVA_LIBNOVA_H 0
#endif
#if __has_include(<libraw/libraw.h>)
#define OPENHEADERS_HAS_LIBRAW_LIBRAW_H 1
#else
#define OPENHEADERS_HAS_LIBRAW_LIBRAW_H 0
#endif
#if __has_include(<libswscale/swscale.h>)
#define OPENHEADERS_HAS_LIBSWSCALE_SWSCALE_H 1
#else
#define OPENHEADERS_HAS_LIBSWSCALE_SWSCALE_H 0
#endif
#if __has_include(<libvirt/libvirt.h>)
#define OPENHEADERS_HAS_LIBVIRT_LIBVIRT_H 1
#else
#define OPENHEADERS_HAS_LIBVIRT_LIBVIRT_H 0
#endif
#if __has_include(<libxml/parser.h>)
#define OPENHEADERS_HAS_LIBXML_PARSER_H 1
#else
#define OPENHEADERS_HAS_LIBXML_PARSER_H 0
#endif
#if __has_include(<libzfs.h>)
#define OPENHEADERS_HAS_LIBZFS_H 1
#else
#define OPENHEADERS_HAS_LIBZFS_H 0
#endif
#if __has_include(<limits.h>)
#define OPENHEADERS_HAS_LIMITS_H 1
#else
#define OPENHEADERS_HAS_LIMITS_H 0
#endif
#if __has_include(<locale.h>)
#define OPENHEADERS_HAS_LOCALE_H 1
#else
#define OPENHEADERS_HAS_LOCALE_H 0
#endif
#if __has_include(<lualib.h>)
#define OPENHEADERS_HAS_LUALIB_H 1
#else
#define OPENHEADERS_HAS_LUALIB_H 0
#endif
#if __has_include(<lua.h>)
#define OPENHEADERS_HAS_LUA_H 1
#else
#define OPENHEADERS_HAS_LUA_H 0
#endif
#if __has_include(<lv2/core/lv2.h>)
#define OPENHEADERS_HAS_LV2_CORE_LV2_H 1
#else
#define OPENHEADERS_HAS_LV2_CORE_LV2_H 0
#endif
#if __has_include(<MagickWand/MagickWand.h>)
#define OPENHEADERS_HAS_MAGICKWAND_MAGICKWAND_H 1
#else
#define OPENHEADERS_HAS_MAGICKWAND_MAGICKWAND_H 0
#endif
#if __has_include(<malloc.h>)
#define OPENHEADERS_HAS_MALLOC_H 1
#else
#define OPENHEADERS_HAS_MALLOC_H 0
#endif
#if __has_include(<mapserver/mapserver.h>)
#define OPENHEADERS_HAS_MAPSERVER_MAPSERVER_H 1
#else
#define OPENHEADERS_HAS_MAPSERVER_MAPSERVER_H 0
#endif
#if __has_include(<math.h>)
#define OPENHEADERS_HAS_MATH_H 1
#else
#define OPENHEADERS_HAS_MATH_H 0
#endif
#if __has_include(<memory.h>)
#define OPENHEADERS_HAS_MEMORY_H 1
#else
#define OPENHEADERS_HAS_MEMORY_H 0
#endif
#if __has_include(<miniz.h>)
#define OPENHEADERS_HAS_MINIZ_H 1
#else
#define OPENHEADERS_HAS_MINIZ_H 0
#endif
#if __has_include(<mmsystem.h>)
#define OPENHEADERS_HAS_MMSYSTEM_H 1
#else
#define OPENHEADERS_HAS_MMSYSTEM_H 0
#endif
#if __has_include(<modbus/modbus.h>)
#define OPENHEADERS_HAS_MODBUS_MODBUS_H 1
#else
#define OPENHEADERS_HAS_MODBUS_MODBUS_H 0
#endif
#if __has_include(<monetary.h>)
#define OPENHEADERS_HAS_MONETARY_H 1
#else
#define OPENHEADERS_HAS_MONETARY_H 0
#endif
#if __has_include(<mono/metadata/assembly.h>)
#define OPENHEADERS_HAS_MONO_METADATA_ASSEMBLY_H 1
#else
#define OPENHEADERS_HAS_MONO_METADATA_ASSEMBLY_H 0
#endif
#if __has_include(<mpg123.h>)
#define OPENHEADERS_HAS_MPG123_H 1
#else
#define OPENHEADERS_HAS_MPG123_H 0
#endif
#if __has_include(<mqueue.h>)
#define OPENHEADERS_HAS_MQUEUE_H 1
#else
#define OPENHEADERS_HAS_MQUEUE_H 0
#endif
#if __has_include(<msgpack.h>)
#define OPENHEADERS_HAS_MSGPACK_H 1
#else
#define OPENHEADERS_HAS_MSGPACK_H 0
#endif
#if __has_include(<mujoco/mjdata.h>)
#define OPENHEADERS_HAS_MUJOCO_MJDATA_H 1
#else
#define OPENHEADERS_HAS_MUJOCO_MJDATA_H 0
#endif
#if __has_include(<mupdf/fitz.h>)
#define OPENHEADERS_HAS_MUPDF_FITZ_H 1
#else
#define OPENHEADERS_HAS_MUPDF_FITZ_H 0
#endif
#if __has_include(<mxnet/c_api.h>)
#define OPENHEADERS_HAS_MXNET_C_API_H 1
#else
#define OPENHEADERS_HAS_MXNET_C_API_H 0
#endif
#if __has_include(<ndbm.h>)
#define OPENHEADERS_HAS_NDBM_H 1
#else
#define OPENHEADERS_HAS_NDBM_H 0
#endif
#if __has_include(<nds.h>)
#define OPENHEADERS_HAS_NDS_H 1
#else
#define OPENHEADERS_HAS_NDS_H 0
#endif
#if __has_include(<netdb.h>)
#define OPENHEADERS_HAS_NETDB_H 1
#else
#define OPENHEADERS_HAS_NETDB_H 0
#endif
#if __has_include(<netinet/in.h>)
#define OPENHEADERS_HAS_NETINET_IN_H 1
#else
#define OPENHEADERS_HAS_NETINET_IN_H 0
#endif
#if __has_include(<netinet/ip.h>)
#define OPENHEADERS_HAS_NETINET_IP_H 1
#else
#define OPENHEADERS_HAS_NETINET_IP_H 0
#endif
#if __has_include(<netinet/tcp.h>)
#define OPENHEADERS_HAS_NETINET_TCP_H 1
#else
#define OPENHEADERS_HAS_NETINET_TCP_H 0
#endif
#if __has_include(<net/if.h>)
#define OPENHEADERS_HAS_NET_IF_H 1
#else
#define OPENHEADERS_HAS_NET_IF_H 0
#endif
#if __has_include(<nl_types.h>)
#define OPENHEADERS_HAS_NL_TYPES_H 1
#else
#define OPENHEADERS_HAS_NL_TYPES_H 0
#endif
#if __has_include(<ntfs-3g/volume.h>)
#define OPENHEADERS_HAS_NTFS_3G_VOLUME_H 1
#else
#define OPENHEADERS_HAS_NTFS_3G_VOLUME_H 0
#endif
#if __has_include(<nuklear.h>)
#define OPENHEADERS_HAS_NUKLEAR_H 1
#else
#define OPENHEADERS_HAS_NUKLEAR_H 0
#endif
#if __has_include(<ode/ode.h>)
#define OPENHEADERS_HAS_ODE_ODE_H 1
#else
#define OPENHEADERS_HAS_ODE_ODE_H 0
#endif
#if __has_include(<ogc/gx.h>)
#define OPENHEADERS_HAS_OGC_GX_H 1
#else
#define OPENHEADERS_HAS_OGC_GX_H 0
#endif
#if __has_include(<ogr_api.h>)
#define OPENHEADERS_HAS_OGR_API_H 1
#else
#define OPENHEADERS_HAS_OGR_API_H 0
#endif
#if __has_include(<ompl/base/StateSpace.h>)
#define OPENHEADERS_HAS_OMPL_BASE_STATESPACE_H 1
#else
#define OPENHEADERS_HAS_OMPL_BASE_STATESPACE_H 0
#endif
#if __has_include(<onnxruntime_c_api.h>)
#define OPENHEADERS_HAS_ONNXRUNTIME_C_API_H 1
#else
#define OPENHEADERS_HAS_ONNXRUNTIME_C_API_H 0
#endif
#if __has_include(<open62541/server.h>)
#define OPENHEADERS_HAS_OPEN62541_SERVER_H 1
#else
#define OPENHEADERS_HAS_OPEN62541_SERVER_H 0
#endif
#if __has_include(<opencv2/core.hpp>)
#define OPENHEADERS_HAS_OPENCV2_CORE_HPP 1
#else
#define OPENHEADERS_HAS_OPENCV2_CORE_HPP 0
#endif
#if __has_include(<opencv2/highgui.hpp>)
#define OPENHEADERS_HAS_OPENCV2_HIGHGUI_HPP 1
#else
#define OPENHEADERS_HAS_OPENCV2_HIGHGUI_HPP 0
#endif
#if __has_include(<opencv2/imgproc.hpp>)
#define OPENHEADERS_HAS_OPENCV2_IMGPROC_HPP 1
#else
#define OPENHEADERS_HAS_OPENCV2_IMGPROC_HPP 0
#endif
#if __has_include(<opendnp3/DNP3Manager.h>)
#define OPENHEADERS_HAS_OPENDNP3_DNP3MANAGER_H 1
#else
#define OPENHEADERS_HAS_OPENDNP3_DNP3MANAGER_H 0
#endif
#if __has_include(<openslide/openslide.h>)
#define OPENHEADERS_HAS_OPENSLIDE_OPENSLIDE_H 1
#else
#define OPENHEADERS_HAS_OPENSLIDE_OPENSLIDE_H 0
#endif
#if __has_include(<openssl/ssl.h>)
#define OPENHEADERS_HAS_OPENSSL_SSL_H 1
#else
#define OPENHEADERS_HAS_OPENSSL_SSL_H 0
#endif
#if __has_include(<opus/opus.h>)
#define OPENHEADERS_HAS_OPUS_OPUS_H 1
#else
#define OPENHEADERS_HAS_OPUS_OPUS_H 0
#endif
#if __has_include(<ortp/ortp.h>)
#define OPENHEADERS_HAS_ORTP_ORTP_H 1
#else
#define OPENHEADERS_HAS_ORTP_ORTP_H 0
#endif
#if __has_include(<ostree-1/ostree.h>)
#define OPENHEADERS_HAS_OSTREE_1_OSTREE_H 1
#else
#define OPENHEADERS_HAS_OSTREE_1_OSTREE_H 0
#endif
#if __has_include(<paper.h>)
#define OPENHEADERS_HAS_PAPER_H 1
#else
#define OPENHEADERS_HAS_PAPER_H 0
#endif
#if __has_include(<pcre2.h>)
#define OPENHEADERS_HAS_PCRE2_H 1
#else
#define OPENHEADERS_HAS_PCRE2_H 0
#endif
#if __has_include(<pHash.h>)
#define OPENHEADERS_HAS_PHASH_H 1
#else
#define OPENHEADERS_HAS_PHASH_H 0
#endif
#if __has_include(<physfs.h>)
#define OPENHEADERS_HAS_PHYSFS_H 1
#else
#define OPENHEADERS_HAS_PHYSFS_H 0
#endif
#if __has_include(<pnet_api.h>)
#define OPENHEADERS_HAS_PNET_API_H 1
#else
#define OPENHEADERS_HAS_PNET_API_H 0
#endif
#if __has_include(<png.h>)
#define OPENHEADERS_HAS_PNG_H 1
#else
#define OPENHEADERS_HAS_PNG_H 0
#endif
#if __has_include(<podofo/podofo.h>)
#define OPENHEADERS_HAS_PODOFO_PODOFO_H 1
#else
#define OPENHEADERS_HAS_PODOFO_PODOFO_H 0
#endif
#if __has_include(<poll.h>)
#define OPENHEADERS_HAS_POLL_H 1
#else
#define OPENHEADERS_HAS_POLL_H 0
#endif
#if __has_include(<poppler/cpp/poppler-document.h>)
#define OPENHEADERS_HAS_POPPLER_CPP_POPPLER_DOCUMENT_H 1
#else
#define OPENHEADERS_HAS_POPPLER_CPP_POPPLER_DOCUMENT_H 0
#endif
#if __has_include(<portaudio.h>)
#define OPENHEADERS_HAS_PORTAUDIO_H 1
#else
#define OPENHEADERS_HAS_PORTAUDIO_H 0
#endif
#if __has_include(<proj.h>)
#define OPENHEADERS_HAS_PROJ_H 1
#else
#define OPENHEADERS_HAS_PROJ_H 0
#endif
#if __has_include(<protobuf-c/protobuf-c.h>)
#define OPENHEADERS_HAS_PROTOBUF_C_PROTOBUF_C_H 1
#else
#define OPENHEADERS_HAS_PROTOBUF_C_PROTOBUF_C_H 0
#endif
#if __has_include(<pthread.h>)
#define OPENHEADERS_HAS_PTHREAD_H 1
#else
#define OPENHEADERS_HAS_PTHREAD_H 0
#endif
#if __has_include(<pulse/simple.h>)
#define OPENHEADERS_HAS_PULSE_SIMPLE_H 1
#else
#define OPENHEADERS_HAS_PULSE_SIMPLE_H 0
#endif
#if __has_include(<pwd.h>)
#define OPENHEADERS_HAS_PWD_H 1
#else
#define OPENHEADERS_HAS_PWD_H 0
#endif
#if __has_include(<Python.h>)
#define OPENHEADERS_HAS_PYTHON_H 1
#else
#define OPENHEADERS_HAS_PYTHON_H 0
#endif
#if __has_include(<qemu-plugin.h>)
#define OPENHEADERS_HAS_QEMU_PLUGIN_H 1
#else
#define OPENHEADERS_HAS_QEMU_PLUGIN_H 0
#endif
#if __has_include(<quest.h>)
#define OPENHEADERS_HAS_QUEST_H 1
#else
#define OPENHEADERS_HAS_QUEST_H 0
#endif
#if __has_include(<queue.h>)
#define OPENHEADERS_HAS_QUEUE_H 1
#else
#define OPENHEADERS_HAS_QUEUE_H 0
#endif
#if __has_include(<rclcpp/rclcpp.hpp>)
#define OPENHEADERS_HAS_RCLCPP_RCLCPP_HPP 1
#else
#define OPENHEADERS_HAS_RCLCPP_RCLCPP_HPP 0
#endif
#if __has_include(<regex.h>)
#define OPENHEADERS_HAS_REGEX_H 1
#else
#define OPENHEADERS_HAS_REGEX_H 0
#endif
#if __has_include(<rpc.h>)
#define OPENHEADERS_HAS_RPC_H 1
#else
#define OPENHEADERS_HAS_RPC_H 0
#endif
#if __has_include(<rpm/rpmlib.h>)
#define OPENHEADERS_HAS_RPM_RPMLIB_H 1
#else
#define OPENHEADERS_HAS_RPM_RPMLIB_H 0
#endif
#if __has_include(<rtai.h>)
#define OPENHEADERS_HAS_RTAI_H 1
#else
#define OPENHEADERS_HAS_RTAI_H 0
#endif
#if __has_include(<rtdm/rtdm.h>)
#define OPENHEADERS_HAS_RTDM_RTDM_H 1
#else
#define OPENHEADERS_HAS_RTDM_RTDM_H 0
#endif
#if __has_include(<rtems.h>)
#define OPENHEADERS_HAS_RTEMS_H 1
#else
#define OPENHEADERS_HAS_RTEMS_H 0
#endif
#if __has_include(<rubberband/RubberBandStretcher.h>)
#define OPENHEADERS_HAS_RUBBERBAND_RUBBERBANDSTRETCHER_H 1
#else
#define OPENHEADERS_HAS_RUBBERBAND_RUBBERBANDSTRETCHER_H 0
#endif
#if __has_include(<samplerate.h>)
#define OPENHEADERS_HAS_SAMPLERATE_H 1
#else
#define OPENHEADERS_HAS_SAMPLERATE_H 0
#endif
#if __has_include(<sched.h>)
#define OPENHEADERS_HAS_SCHED_H 1
#else
#define OPENHEADERS_HAS_SCHED_H 0
#endif
#if __has_include(<SDL2/SDL.h>)
#define OPENHEADERS_HAS_SDL2_SDL_H 1
#else
#define OPENHEADERS_HAS_SDL2_SDL_H 0
#endif
#if __has_include(<search.h>)
#define OPENHEADERS_HAS_SEARCH_H 1
#else
#define OPENHEADERS_HAS_SEARCH_H 0
#endif
#if __has_include(<secp256k1.h>)
#define OPENHEADERS_HAS_SECP256K1_H 1
#else
#define OPENHEADERS_HAS_SECP256K1_H 0
#endif
#if __has_include(<semaphore.h>)
#define OPENHEADERS_HAS_SEMAPHORE_H 1
#else
#define OPENHEADERS_HAS_SEMAPHORE_H 0
#endif
#if __has_include(<semphr.h>)
#define OPENHEADERS_HAS_SEMPHR_H 1
#else
#define OPENHEADERS_HAS_SEMPHR_H 0
#endif
#if __has_include(<setjmp.h>)
#define OPENHEADERS_HAS_SETJMP_H 1
#else
#define OPENHEADERS_HAS_SETJMP_H 0
#endif
#if __has_include(<SGP4.h>)
#define OPENHEADERS_HAS_SGP4_H 1
#else
#define OPENHEADERS_HAS_SGP4_H 0
#endif
#if __has_include(<shapefil.h>)
#define OPENHEADERS_HAS_SHAPEFIL_H 1
#else
#define OPENHEADERS_HAS_SHAPEFIL_H 0
#endif
#if __has_include(<shellapi.h>)
#define OPENHEADERS_HAS_SHELLAPI_H 1
#else
#define OPENHEADERS_HAS_SHELLAPI_H 0
#endif
#if __has_include(<shlobj.h>)
#define OPENHEADERS_HAS_SHLOBJ_H 1
#else
#define OPENHEADERS_HAS_SHLOBJ_H 0
#endif
#if __has_include(<signal.h>)
#define OPENHEADERS_HAS_SIGNAL_H 1
#else
#define OPENHEADERS_HAS_SIGNAL_H 0
#endif
#if __has_include(<SLES/OpenSLES.h>)
#define OPENHEADERS_HAS_SLES_OPENSLES_H 1
#else
#define OPENHEADERS_HAS_SLES_OPENSLES_H 0
#endif
#if __has_include(<snapd-glib/snapd-glib.h>)
#define OPENHEADERS_HAS_SNAPD_GLIB_SNAPD_GLIB_H 1
#else
#define OPENHEADERS_HAS_SNAPD_GLIB_SNAPD_GLIB_H 0
#endif
#if __has_include(<sndfile.h>)
#define OPENHEADERS_HAS_SNDFILE_H 1
#else
#define OPENHEADERS_HAS_SNDFILE_H 0
#endif
#if __has_include(<SoapySDR/Device.h>)
#define OPENHEADERS_HAS_SOAPYSDR_DEVICE_H 1
#else
#define OPENHEADERS_HAS_SOAPYSDR_DEVICE_H 0
#endif
#if __has_include(<sodium.h>)
#define OPENHEADERS_HAS_SODIUM_H 1
#else
#define OPENHEADERS_HAS_SODIUM_H 0
#endif
#if __has_include(<sofia-sip/sip.h>)
#define OPENHEADERS_HAS_SOFIA_SIP_SIP_H 1
#else
#define OPENHEADERS_HAS_SOFIA_SIP_SIP_H 0
#endif
#if __has_include(<solv/solver.h>)
#define OPENHEADERS_HAS_SOLV_SOLVER_H 1
#else
#define OPENHEADERS_HAS_SOLV_SOLVER_H 0
#endif
#if __has_include(<sosi.h>)
#define OPENHEADERS_HAS_SOSI_H 1
#else
#define OPENHEADERS_HAS_SOSI_H 0
#endif
#if __has_include(<soundtouch/SoundTouch.h>)
#define OPENHEADERS_HAS_SOUNDTOUCH_SOUNDTOUCH_H 1
#else
#define OPENHEADERS_HAS_SOUNDTOUCH_SOUNDTOUCH_H 0
#endif
#if __has_include(<spawn.h>)
#define OPENHEADERS_HAS_SPAWN_H 1
#else
#define OPENHEADERS_HAS_SPAWN_H 0
#endif
#if __has_include(<speex/speex.h>)
#define OPENHEADERS_HAS_SPEEX_SPEEX_H 1
#else
#define OPENHEADERS_HAS_SPEEX_SPEEX_H 0
#endif
#if __has_include(<sqlite3.h>)
#define OPENHEADERS_HAS_SQLITE3_H 1
#else
#define OPENHEADERS_HAS_SQLITE3_H 0
#endif
#if __has_include(<stb_image.h>)
#define OPENHEADERS_HAS_STB_IMAGE_H 1
#else
#define OPENHEADERS_HAS_STB_IMAGE_H 0
#endif
#if __has_include(<stb_image_write.h>)
#define OPENHEADERS_HAS_STB_IMAGE_WRITE_H 1
#else
#define OPENHEADERS_HAS_STB_IMAGE_WRITE_H 0
#endif
#if __has_include(<stdalign.h>)
#define OPENHEADERS_HAS_STDALIGN_H 1
#else
#define OPENHEADERS_HAS_STDALIGN_H 0
#endif
#if __has_include(<stdarg.h>)
#define OPENHEADERS_HAS_STDARG_H 1
#else
#define OPENHEADERS_HAS_STDARG_H 0
#endif
#if __has_include(<stdatomic.h>)
#define OPENHEADERS_HAS_STDATOMIC_H 1
#else
#define OPENHEADERS_HAS_STDATOMIC_H 0
#endif
#if __has_include(<stdbool.h>)
#define OPENHEADERS_HAS_STDBOOL_H 1
#else
#define OPENHEADERS_HAS_STDBOOL_H 0
#endif
#if __has_include(<stddef.h>)
#define OPENHEADERS_HAS_STDDEF_H 1
#else
#define OPENHEADERS_HAS_STDDEF_H 0
#endif
#if __has_include(<stdint.h>)
#define OPENHEADERS_HAS_STDINT_H 1
#else
#define OPENHEADERS_HAS_STDINT_H 0
#endif
#if __has_include(<stdio.h>)
#define OPENHEADERS_HAS_STDIO_H 1
#else
#define OPENHEADERS_HAS_STDIO_H 0
#endif
#if __has_include(<stdlib.h>)
#define OPENHEADERS_HAS_STDLIB_H 1
#else
#define OPENHEADERS_HAS_STDLIB_H 0
#endif
#if __has_include(<stdnoreturn.h>)
#define OPENHEADERS_HAS_STDNORETURN_H 1
#else
#define OPENHEADERS_HAS_STDNORETURN_H 0
#endif
#if __has_include(<strings.h>)
#define OPENHEADERS_HAS_STRINGS_H 1
#else
#define OPENHEADERS_HAS_STRINGS_H 0
#endif
#if __has_include(<string.h>)
#define OPENHEADERS_HAS_STRING_H 1
#else
#define OPENHEADERS_HAS_STRING_H 0
#endif
#if __has_include(<strophe.h>)
#define OPENHEADERS_HAS_STROPHE_H 1
#else
#define OPENHEADERS_HAS_STROPHE_H 0
#endif
#if __has_include(<stropts.h>)
#define OPENHEADERS_HAS_STROPTS_H 1
#else
#define OPENHEADERS_HAS_STROPTS_H 0
#endif
#if __has_include(<switch.h>)
#define OPENHEADERS_HAS_SWITCH_H 1
#else
#define OPENHEADERS_HAS_SWITCH_H 0
#endif
#if __has_include(<syslog.h>)
#define OPENHEADERS_HAS_SYSLOG_H 1
#else
#define OPENHEADERS_HAS_SYSLOG_H 0
#endif
#if __has_include(<sys/ipc.h>)
#define OPENHEADERS_HAS_SYS_IPC_H 1
#else
#define OPENHEADERS_HAS_SYS_IPC_H 0
#endif
#if __has_include(<sys/mman.h>)
#define OPENHEADERS_HAS_SYS_MMAN_H 1
#else
#define OPENHEADERS_HAS_SYS_MMAN_H 0
#endif
#if __has_include(<sys/msg.h>)
#define OPENHEADERS_HAS_SYS_MSG_H 1
#else
#define OPENHEADERS_HAS_SYS_MSG_H 0
#endif
#if __has_include(<sys/resource.h>)
#define OPENHEADERS_HAS_SYS_RESOURCE_H 1
#else
#define OPENHEADERS_HAS_SYS_RESOURCE_H 0
#endif
#if __has_include(<sys/select.h>)
#define OPENHEADERS_HAS_SYS_SELECT_H 1
#else
#define OPENHEADERS_HAS_SYS_SELECT_H 0
#endif
#if __has_include(<sys/sem.h>)
#define OPENHEADERS_HAS_SYS_SEM_H 1
#else
#define OPENHEADERS_HAS_SYS_SEM_H 0
#endif
#if __has_include(<sys/shm.h>)
#define OPENHEADERS_HAS_SYS_SHM_H 1
#else
#define OPENHEADERS_HAS_SYS_SHM_H 0
#endif
#if __has_include(<sys/socket.h>)
#define OPENHEADERS_HAS_SYS_SOCKET_H 1
#else
#define OPENHEADERS_HAS_SYS_SOCKET_H 0
#endif
#if __has_include(<sys/statvfs.h>)
#define OPENHEADERS_HAS_SYS_STATVFS_H 1
#else
#define OPENHEADERS_HAS_SYS_STATVFS_H 0
#endif
#if __has_include(<sys/stat.h>)
#define OPENHEADERS_HAS_SYS_STAT_H 1
#else
#define OPENHEADERS_HAS_SYS_STAT_H 0
#endif
#if __has_include(<sys/times.h>)
#define OPENHEADERS_HAS_SYS_TIMES_H 1
#else
#define OPENHEADERS_HAS_SYS_TIMES_H 0
#endif
#if __has_include(<sys/time.h>)
#define OPENHEADERS_HAS_SYS_TIME_H 1
#else
#define OPENHEADERS_HAS_SYS_TIME_H 0
#endif
#if __has_include(<sys/types.h>)
#define OPENHEADERS_HAS_SYS_TYPES_H 1
#else
#define OPENHEADERS_HAS_SYS_TYPES_H 0
#endif
#if __has_include(<sys/uio.h>)
#define OPENHEADERS_HAS_SYS_UIO_H 1
#else
#define OPENHEADERS_HAS_SYS_UIO_H 0
#endif
#if __has_include(<sys/un.h>)
#define OPENHEADERS_HAS_SYS_UN_H 1
#else
#define OPENHEADERS_HAS_SYS_UN_H 0
#endif
#if __has_include(<sys/utsname.h>)
#define OPENHEADERS_HAS_SYS_UTSNAME_H 1
#else
#define OPENHEADERS_HAS_SYS_UTSNAME_H 0
#endif
#if __has_include(<sys/wait.h>)
#define OPENHEADERS_HAS_SYS_WAIT_H 1
#else
#define OPENHEADERS_HAS_SYS_WAIT_H 0
#endif
#if __has_include(<tar.h>)
#define OPENHEADERS_HAS_TAR_H 1
#else
#define OPENHEADERS_HAS_TAR_H 0
#endif
#if __has_include(<task.h>)
#define OPENHEADERS_HAS_TASK_H 1
#else
#define OPENHEADERS_HAS_TASK_H 0
#endif
#if __has_include(<tensorflow/c/c_api.h>)
#define OPENHEADERS_HAS_TENSORFLOW_C_C_API_H 1
#else
#define OPENHEADERS_HAS_TENSORFLOW_C_C_API_H 0
#endif
#if __has_include(<termios.h>)
#define OPENHEADERS_HAS_TERMIOS_H 1
#else
#define OPENHEADERS_HAS_TERMIOS_H 0
#endif
#if __has_include(<tesseract/capi.h>)
#define OPENHEADERS_HAS_TESSERACT_CAPI_H 1
#else
#define OPENHEADERS_HAS_TESSERACT_CAPI_H 0
#endif
#if __has_include(<tgmath.h>)
#define OPENHEADERS_HAS_TGMATH_H 1
#else
#define OPENHEADERS_HAS_TGMATH_H 0
#endif
#if __has_include(<threads.h>)
#define OPENHEADERS_HAS_THREADS_H 1
#else
#define OPENHEADERS_HAS_THREADS_H 0
#endif
#if __has_include(<tiff.h>)
#define OPENHEADERS_HAS_TIFF_H 1
#else
#define OPENHEADERS_HAS_TIFF_H 0
#endif
#if __has_include(<time.h>)
#define OPENHEADERS_HAS_TIME_H 1
#else
#define OPENHEADERS_HAS_TIME_H 0
#endif
#if __has_include(<torch/torch.h>)
#define OPENHEADERS_HAS_TORCH_TORCH_H 1
#else
#define OPENHEADERS_HAS_TORCH_TORCH_H 0
#endif
#if __has_include(<trace.h>)
#define OPENHEADERS_HAS_TRACE_H 1
#else
#define OPENHEADERS_HAS_TRACE_H 0
#endif
#if __has_include(<tvm/runtime/c_runtime_api.h>)
#define OPENHEADERS_HAS_TVM_RUNTIME_C_RUNTIME_API_H 1
#else
#define OPENHEADERS_HAS_TVM_RUNTIME_C_RUNTIME_API_H 0
#endif
#if __has_include(<uchar.h>)
#define OPENHEADERS_HAS_UCHAR_H 1
#else
#define OPENHEADERS_HAS_UCHAR_H 0
#endif
#if __has_include(<ucos_ii.h>)
#define OPENHEADERS_HAS_UCOS_II_H 1
#else
#define OPENHEADERS_HAS_UCOS_II_H 0
#endif
#if __has_include(<ulimit.h>)
#define OPENHEADERS_HAS_ULIMIT_H 1
#else
#define OPENHEADERS_HAS_ULIMIT_H 0
#endif
#if __has_include(<ultra64.h>)
#define OPENHEADERS_HAS_ULTRA64_H 1
#else
#define OPENHEADERS_HAS_ULTRA64_H 0
#endif
#if __has_include(<unicode/utypes.h>)
#define OPENHEADERS_HAS_UNICODE_UTYPES_H 1
#else
#define OPENHEADERS_HAS_UNICODE_UTYPES_H 0
#endif
#if __has_include(<unistd.h>)
#define OPENHEADERS_HAS_UNISTD_H 1
#else
#define OPENHEADERS_HAS_UNISTD_H 0
#endif
#if __has_include(<utime.h>)
#define OPENHEADERS_HAS_UTIME_H 1
#else
#define OPENHEADERS_HAS_UTIME_H 0
#endif
#if __has_include(<utmpx.h>)
#define OPENHEADERS_HAS_UTMPX_H 1
#else
#define OPENHEADERS_HAS_UTMPX_H 0
#endif
#if __has_include(<uuid/uuid.h>)
#define OPENHEADERS_HAS_UUID_UUID_H 1
#else
#define OPENHEADERS_HAS_UUID_UUID_H 0
#endif
#if __has_include(<vips/vips.h>)
#define OPENHEADERS_HAS_VIPS_VIPS_H 1
#else
#define OPENHEADERS_HAS_VIPS_VIPS_H 0
#endif
#if __has_include(<vorbis/codec.h>)
#define OPENHEADERS_HAS_VORBIS_CODEC_H 1
#else
#define OPENHEADERS_HAS_VORBIS_CODEC_H 0
#endif
#if __has_include(<vtkVersion.h>)
#define OPENHEADERS_HAS_VTKVERSION_H 1
#else
#define OPENHEADERS_HAS_VTKVERSION_H 0
#endif
#if __has_include(<vulkan/vulkan.h>)
#define OPENHEADERS_HAS_VULKAN_VULKAN_H 1
#else
#define OPENHEADERS_HAS_VULKAN_VULKAN_H 0
#endif
#if __has_include(<vxWorks.h>)
#define OPENHEADERS_HAS_VXWORKS_H 1
#else
#define OPENHEADERS_HAS_VXWORKS_H 0
#endif
#if __has_include(<wchar.h>)
#define OPENHEADERS_HAS_WCHAR_H 1
#else
#define OPENHEADERS_HAS_WCHAR_H 0
#endif
#if __has_include(<wctype.h>)
#define OPENHEADERS_HAS_WCTYPE_H 1
#else
#define OPENHEADERS_HAS_WCTYPE_H 0
#endif
#if __has_include(<winbase.h>)
#define OPENHEADERS_HAS_WINBASE_H 1
#else
#define OPENHEADERS_HAS_WINBASE_H 0
#endif
#if __has_include(<windef.h>)
#define OPENHEADERS_HAS_WINDEF_H 1
#else
#define OPENHEADERS_HAS_WINDEF_H 0
#endif
#if __has_include(<windows.h>)
#define OPENHEADERS_HAS_WINDOWS_H 1
#else
#define OPENHEADERS_HAS_WINDOWS_H 0
#endif
#if __has_include(<wingdi.h>)
#define OPENHEADERS_HAS_WINGDI_H 1
#else
#define OPENHEADERS_HAS_WINGDI_H 0
#endif
#if __has_include(<winsock2.h>)
#define OPENHEADERS_HAS_WINSOCK2_H 1
#else
#define OPENHEADERS_HAS_WINSOCK2_H 0
#endif
#if __has_include(<winuser.h>)
#define OPENHEADERS_HAS_WINUSER_H 1
#else
#define OPENHEADERS_HAS_WINUSER_H 0
#endif
#if __has_include(<wordexp.h>)
#define OPENHEADERS_HAS_WORDEXP_H 1
#else
#define OPENHEADERS_HAS_WORDEXP_H 0
#endif
#if __has_include(<ws2tcpip.h>)
#define OPENHEADERS_HAS_WS2TCPIP_H 1
#else
#define OPENHEADERS_HAS_WS2TCPIP_H 0
#endif
#if __has_include(<X11/Xlib.h>)
#define OPENHEADERS_HAS_X11_XLIB_H 1
#else
#define OPENHEADERS_HAS_X11_XLIB_H 0
#endif
#if __has_include(<xen/xen.h>)
#define OPENHEADERS_HAS_XEN_XEN_H 1
#else
#define OPENHEADERS_HAS_XEN_XEN_H 0
#endif
#if __has_include(<xinput.h>)
#define OPENHEADERS_HAS_XINPUT_H 1
#else
#define OPENHEADERS_HAS_XINPUT_H 0
#endif
#if __has_include(<yaml.h>)
#define OPENHEADERS_HAS_YAML_H 1
#else
#define OPENHEADERS_HAS_YAML_H 0
#endif
#if __has_include(<z88dk.h>)
#define OPENHEADERS_HAS_Z88DK_H 1
#else
#define OPENHEADERS_HAS_Z88DK_H 0
#endif
#if __has_include(<zephyr/kernel.h>)
#define OPENHEADERS_HAS_ZEPHYR_KERNEL_H 1
#else
#define OPENHEADERS_HAS_ZEPHYR_KERNEL_H 0
#endif
#if __has_include(<zlib.h>)
#define OPENHEADERS_HAS_ZLIB_H 1
#else
#define OPENHEADERS_HAS_ZLIB_H 0
#endif
#if __has_include(<zmouse.h>)
#define OPENHEADERS_HAS_ZMOUSE_H 1
#else
#define OPENHEADERS_HAS_ZMOUSE_H 0
#endif
'''

FILES['OpenCryBridge/Code/Include/OpenHeaders/OpenHeaders.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/*
 * What the build machine can compile against. The answers are fixed when this library is built.
 * To test for a header in your own code, include OpenHeaders/Detect.h instead.
 */
#pragma once

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum OpenHeadersKind
{
    OPENHEADERS_KIND_STD,    /* ISO C */
    OPENHEADERS_KIND_POSIX,  /* Unix system header */
    OPENHEADERS_KIND_WIN,    /* Windows SDK */
    OPENHEADERS_KIND_OPEN,   /* open source, permissive or weak copyleft */
    OPENHEADERS_KIND_GPL,    /* open source, strong copyleft: check before shipping */
    OPENHEADERS_KIND_VENDOR, /* closed or restricted SDK */
    OPENHEADERS_KIND_NONE    /* not a C library: see note */
} OpenHeadersKind;

typedef struct OpenHeadersEntry
{
    const char* requested; /* the name people look for */
    const char* header;    /* the name to #include, or "" when there is none */
    const char* license;
    const char* vcpkg; /* package names, or "" */
    const char* apt;
    const char* note;
    OpenHeadersKind kind;
    int available;
} OpenHeadersEntry;

size_t OpenHeaders_Count(void);
/* Returns NULL past the end. */
const OpenHeadersEntry* OpenHeaders_At(size_t index);
/* Finds an entry by requested or real name. Returns NULL when unknown. */
const OpenHeadersEntry* OpenHeaders_Find(const char* name);

#ifdef __cplusplus
}
#endif
'''

FILES['OpenCryBridge/Code/Include/OpenHeaders/Posix.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Every Unix system header the machine has. Empty on Windows. Defines many names: include it in .c or .cpp files only. */
#pragma once

#include <OpenHeaders/Detect.h>

#if !defined(_WIN32)

#if OPENHEADERS_HAS_AIO_H
#include <aio.h>
#endif
#if OPENHEADERS_HAS_ALLOCA_H
#include <alloca.h>
#endif
#if OPENHEADERS_HAS_ARGP_H
#include <argp.h>
#endif
#if OPENHEADERS_HAS_ARPA_INET_H
#include <arpa/inet.h>
#endif
#if OPENHEADERS_HAS_CPIO_H
#include <cpio.h>
#endif
#if OPENHEADERS_HAS_DIRENT_H
#include <dirent.h>
#endif
#if OPENHEADERS_HAS_DLFCN_H
#include <dlfcn.h>
#endif
#if OPENHEADERS_HAS_FCNTL_H
#include <fcntl.h>
#endif
#if OPENHEADERS_HAS_FMTMSG_H
#include <fmtmsg.h>
#endif
#if OPENHEADERS_HAS_FNMATCH_H
#include <fnmatch.h>
#endif
#if OPENHEADERS_HAS_FTW_H
#include <ftw.h>
#endif
#if OPENHEADERS_HAS_GETOPT_H
#include <getopt.h>
#endif
#if OPENHEADERS_HAS_GLOB_H
#include <glob.h>
#endif
#if OPENHEADERS_HAS_GRP_H
#include <grp.h>
#endif
#if OPENHEADERS_HAS_ICONV_H
#include <iconv.h>
#endif
#if OPENHEADERS_HAS_LANGINFO_H
#include <langinfo.h>
#endif
#if OPENHEADERS_HAS_LIBGEN_H
#include <libgen.h>
#endif
#if OPENHEADERS_HAS_MALLOC_H
#include <malloc.h>
#endif
#if OPENHEADERS_HAS_MEMORY_H
#include <memory.h>
#endif
#if OPENHEADERS_HAS_MONETARY_H
#include <monetary.h>
#endif
#if OPENHEADERS_HAS_MQUEUE_H
#include <mqueue.h>
#endif
#if OPENHEADERS_HAS_NET_IF_H
#include <net/if.h>
#endif
#if OPENHEADERS_HAS_NETDB_H
#include <netdb.h>
#endif
#if OPENHEADERS_HAS_NETINET_IN_H
#include <netinet/in.h>
#endif
#if OPENHEADERS_HAS_NETINET_TCP_H
#include <netinet/tcp.h>
#endif
#if OPENHEADERS_HAS_NL_TYPES_H
#include <nl_types.h>
#endif
#if OPENHEADERS_HAS_POLL_H
#include <poll.h>
#endif
#if OPENHEADERS_HAS_PTHREAD_H
#include <pthread.h>
#endif
#if OPENHEADERS_HAS_PWD_H
#include <pwd.h>
#endif
#if OPENHEADERS_HAS_REGEX_H
#include <regex.h>
#endif
#if OPENHEADERS_HAS_SCHED_H
#include <sched.h>
#endif
#if OPENHEADERS_HAS_SEARCH_H
#include <search.h>
#endif
#if OPENHEADERS_HAS_SEMAPHORE_H
#include <semaphore.h>
#endif
#if OPENHEADERS_HAS_SPAWN_H
#include <spawn.h>
#endif
#if OPENHEADERS_HAS_STRINGS_H
#include <strings.h>
#endif
#if OPENHEADERS_HAS_SYS_IPC_H
#include <sys/ipc.h>
#endif
#if OPENHEADERS_HAS_SYS_MMAN_H
#include <sys/mman.h>
#endif
#if OPENHEADERS_HAS_SYS_MSG_H
#include <sys/msg.h>
#endif
#if OPENHEADERS_HAS_SYS_RESOURCE_H
#include <sys/resource.h>
#endif
#if OPENHEADERS_HAS_SYS_SELECT_H
#include <sys/select.h>
#endif
#if OPENHEADERS_HAS_SYS_SEM_H
#include <sys/sem.h>
#endif
#if OPENHEADERS_HAS_SYS_SHM_H
#include <sys/shm.h>
#endif
#if OPENHEADERS_HAS_SYS_SOCKET_H
#include <sys/socket.h>
#endif
#if OPENHEADERS_HAS_SYS_STAT_H
#include <sys/stat.h>
#endif
#if OPENHEADERS_HAS_SYS_STATVFS_H
#include <sys/statvfs.h>
#endif
#if OPENHEADERS_HAS_SYS_TIME_H
#include <sys/time.h>
#endif
#if OPENHEADERS_HAS_SYS_TIMES_H
#include <sys/times.h>
#endif
#if OPENHEADERS_HAS_SYS_TYPES_H
#include <sys/types.h>
#endif
#if OPENHEADERS_HAS_SYS_UIO_H
#include <sys/uio.h>
#endif
#if OPENHEADERS_HAS_SYS_UN_H
#include <sys/un.h>
#endif
#if OPENHEADERS_HAS_SYS_UTSNAME_H
#include <sys/utsname.h>
#endif
#if OPENHEADERS_HAS_SYS_WAIT_H
#include <sys/wait.h>
#endif
#if OPENHEADERS_HAS_SYSLOG_H
#include <syslog.h>
#endif
#if OPENHEADERS_HAS_TAR_H
#include <tar.h>
#endif
#if OPENHEADERS_HAS_TERMIOS_H
#include <termios.h>
#endif
#if OPENHEADERS_HAS_ULIMIT_H
#include <ulimit.h>
#endif
#if OPENHEADERS_HAS_UNISTD_H
#include <unistd.h>
#endif
#if OPENHEADERS_HAS_UTIME_H
#include <utime.h>
#endif
#if OPENHEADERS_HAS_UTMPX_H
#include <utmpx.h>
#endif
#if OPENHEADERS_HAS_WORDEXP_H
#include <wordexp.h>
#endif
#if OPENHEADERS_HAS_NETINET_IP_H
#include <netinet/ip.h>
#endif
#endif
'''

FILES['OpenCryBridge/Code/Include/OpenHeaders/StandardC.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Every ISO C header the compiler has. In C++, use the <c...> headers instead of these three groups. */
#pragma once

#include <OpenHeaders/Detect.h>

#if OPENHEADERS_HAS_ASSERT_H
#include <assert.h>
#endif
#if OPENHEADERS_HAS_CTYPE_H
#include <ctype.h>
#endif
#if OPENHEADERS_HAS_ERRNO_H
#include <errno.h>
#endif
#if OPENHEADERS_HAS_FENV_H
#include <fenv.h>
#endif
#if OPENHEADERS_HAS_FLOAT_H
#include <float.h>
#endif
#if OPENHEADERS_HAS_INTTYPES_H
#include <inttypes.h>
#endif
#if OPENHEADERS_HAS_ISO646_H
#include <iso646.h>
#endif
#if OPENHEADERS_HAS_LIMITS_H
#include <limits.h>
#endif
#if OPENHEADERS_HAS_LOCALE_H
#include <locale.h>
#endif
#if OPENHEADERS_HAS_MATH_H
#include <math.h>
#endif
#if OPENHEADERS_HAS_SETJMP_H
#include <setjmp.h>
#endif
#if OPENHEADERS_HAS_SIGNAL_H
#include <signal.h>
#endif
#if OPENHEADERS_HAS_STDARG_H
#include <stdarg.h>
#endif
#if OPENHEADERS_HAS_STDBOOL_H
#include <stdbool.h>
#endif
#if OPENHEADERS_HAS_STDDEF_H
#include <stddef.h>
#endif
#if OPENHEADERS_HAS_STDINT_H
#include <stdint.h>
#endif
#if OPENHEADERS_HAS_STDIO_H
#include <stdio.h>
#endif
#if OPENHEADERS_HAS_STDLIB_H
#include <stdlib.h>
#endif
#if OPENHEADERS_HAS_STRING_H
#include <string.h>
#endif
#if OPENHEADERS_HAS_TIME_H
#include <time.h>
#endif
#if OPENHEADERS_HAS_UCHAR_H
#include <uchar.h>
#endif
#if OPENHEADERS_HAS_WCHAR_H
#include <wchar.h>
#endif
#if OPENHEADERS_HAS_WCTYPE_H
#include <wctype.h>
#endif

/* These define names or macros that clash with C++. */
#ifndef __cplusplus
#if OPENHEADERS_HAS_COMPLEX_H
#include <complex.h>
#endif
#if OPENHEADERS_HAS_TGMATH_H
#include <tgmath.h>
#endif
#if OPENHEADERS_HAS_STDATOMIC_H
#include <stdatomic.h>
#endif
#if OPENHEADERS_HAS_STDALIGN_H
#include <stdalign.h>
#endif
#if OPENHEADERS_HAS_THREADS_H
#include <threads.h>
#endif
#endif
'''

FILES['OpenCryBridge/Code/Include/OpenHeaders/WindowsApi.h'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* The Windows headers in an order that compiles. Empty elsewhere. Include it in .c or .cpp files only. */
#pragma once

#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
/* winsock2.h must come before windows.h, which pulls in windef.h, winbase.h, wingdi.h and winuser.h. */
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <commdlg.h>
#include <mmsystem.h>
#include <rpc.h>
#include <shellapi.h>
#include <shlobj.h>
#include <zmouse.h>
/* Graphics, input and audio */
#include <d3d11.h>
#include <d3d9.h>
#include <dxgi.h>
#include <audioclient.h>
#include <dsound.h>
#include <xinput.h>
#endif
'''

FILES['OpenCryBridge/Code/Platform/Android/PAL_android.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED FALSE)
'''

FILES['OpenCryBridge/Code/Platform/Linux/PAL_linux.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED TRUE)
'''

FILES['OpenCryBridge/Code/Platform/Mac/PAL_mac.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED FALSE)
'''

FILES['OpenCryBridge/Code/Platform/Windows/PAL_windows.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED TRUE)
'''

FILES['OpenCryBridge/Code/Platform/iOS/PAL_ios.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGE_SUPPORTED FALSE)
'''

FILES['OpenCryBridge/Code/Source/Clients/CSharpScriptComponent.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CSharpScriptComponent.h"

#include <AzCore/RTTI/BehaviorContext.h>
#include <AzCore/Serialization/EditContext.h>
#include <AzCore/Serialization/SerializeContext.h>

namespace OpenCryBridge
{
    AZ_COMPONENT_IMPL(CSharpScriptComponent, "CSharpScriptComponent", CSharpScriptComponentTypeId);

    void CSharpScriptComponent::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<CSharpScriptComponent, AZ::Component>()
                ->Version(1)
                ->Field("Class", &CSharpScriptComponent::m_class)
                ->Field("Properties", &CSharpScriptComponent::m_properties);

            if (auto* edit = serialize->GetEditContext())
            {
                edit->Class<CSharpScriptComponent>("C# Script", "Runs a C# class on this entity.")
                    ->ClassElement(AZ::Edit::ClassElements::EditorData, "")
                    ->Attribute(AZ::Edit::Attributes::Category, "Scripting")
                    ->Attribute(AZ::Edit::Attributes::AppearsInAddComponentMenu, AZ_CRC_CE("Game"))
                    ->Attribute(AZ::Edit::Attributes::AutoExpand, true)
                    ->DataElement(AZ::Edit::UIHandlers::Default, &CSharpScriptComponent::m_class, "Class", "Name of the C# class, for example Door.")
                    ->DataElement(
                        AZ::Edit::UIHandlers::Default, &CSharpScriptComponent::m_properties, "Properties",
                        "Values for members marked [Property] or [Exposed]. Vectors are written as 1,2,3.");
            }
        }

        if (auto* behavior = azrtti_cast<AZ::BehaviorContext*>(context))
        {
            behavior->EBus<CSharpScriptRequestBus>("CSharpScriptRequestBus")
                ->Attribute(AZ::Script::Attributes::Category, "Scripting")
                ->Event("SetProperty", &CSharpScriptRequestBus::Events::SetProperty)
                ->Event("GetProperty", &CSharpScriptRequestBus::Events::GetProperty);
        }
    }

    void CSharpScriptComponent::GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided)
    {
        provided.push_back(AZ_CRC_CE("CSharpScriptService"));
    }

    void CSharpScriptComponent::GetRequiredServices(AZ::ComponentDescriptor::DependencyArrayType& required)
    {
        required.push_back(AZ_CRC_CE("TransformService"));
    }

    void CSharpScriptComponent::Activate()
    {
        if (auto* runtime = Interface::Get(); runtime && runtime->IsRunning() && !m_class.empty())
        {
            m_instance = runtime->CreateScript(GetEntityId(), m_class, m_properties);
        }
        CSharpScriptRequestBus::Handler::BusConnect(GetEntityId());
    }

    void CSharpScriptComponent::Deactivate()
    {
        CSharpScriptRequestBus::Handler::BusDisconnect();
        if (auto* runtime = Interface::Get(); runtime && m_instance)
        {
            runtime->DestroyScript(m_instance);
        }
        m_instance = 0;
    }

    bool CSharpScriptComponent::SetProperty(const AZStd::string& name, const AZStd::string& value)
    {
        auto* runtime = Interface::Get();
        return runtime && m_instance && runtime->SetScriptProperty(m_instance, name, value);
    }

    AZStd::string CSharpScriptComponent::GetProperty(const AZStd::string& name)
    {
        auto* runtime = Interface::Get();
        return runtime && m_instance ? runtime->GetScriptProperty(m_instance, name) : AZStd::string();
    }
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Clients/CSharpScriptComponent.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/OpenCryBridgeBus.h>

#include <AzCore/Component/Component.h>

namespace OpenCryBridge
{
    //! Attaches one C# class to an entity. Add several to run several scripts.
    class CSharpScriptComponent
        : public AZ::Component
        , private CSharpScriptRequestBus::Handler
    {
    public:
        AZ_COMPONENT_DECL(CSharpScriptComponent);

        static void Reflect(AZ::ReflectContext* context);
        static void GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided);
        static void GetRequiredServices(AZ::ComponentDescriptor::DependencyArrayType& required);

    private:
        void Activate() override;
        void Deactivate() override;

        bool SetProperty(const AZStd::string& name, const AZStd::string& value) override;
        AZStd::string GetProperty(const AZStd::string& name) override;

        AZStd::string m_class;
        PropertyMap m_properties;
        OcbInstance m_instance = 0;
    };
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Clients/Module.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CSharpScriptComponent.h"
#include "SystemComponent.h"

#include <AzCore/Memory/SystemAllocator.h>
#include <AzCore/Module/Module.h>

namespace OpenCryBridge
{
    class Module : public AZ::Module
    {
    public:
        AZ_RTTI(Module, ModuleTypeId, AZ::Module);
        AZ_CLASS_ALLOCATOR(Module, AZ::SystemAllocator);

        Module()
        {
            m_descriptors.insert(m_descriptors.end(), { SystemComponent::CreateDescriptor(), CSharpScriptComponent::CreateDescriptor() });
        }

        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<SystemComponent>() };
        }
    };
} // namespace OpenCryBridge

#if defined(O3DE_GEM_NAME)
AZ_DECLARE_MODULE_CLASS(AZ_JOIN(Gem_, O3DE_GEM_NAME), OpenCryBridge::Module)
#else
AZ_DECLARE_MODULE_CLASS(Gem_OpenCryBridge, OpenCryBridge::Module)
#endif
'''

FILES['OpenCryBridge/Code/Source/Clients/SystemComponent.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "SystemComponent.h"
#include "../World/World.h"

#include <AzCore/Component/ComponentApplicationBus.h>
#include <AzCore/Component/Entity.h>
#include <AzCore/Component/TransformBus.h>
#include <AzCore/IO/FileIO.h>
#include <AzCore/JSON/stringbuffer.h>
#include <AzCore/JSON/writer.h>
#include <AzCore/Math/Transform.h>
#include <AzCore/Serialization/SerializeContext.h>
#include <AzCore/Settings/SettingsRegistry.h>
#include <AzFramework/Input/Buses/Requests/InputTextEntryRequestBus.h>
#include <AzFramework/Input/Channels/InputChannel.h>
#include <AzFramework/Input/Devices/Keyboard/InputDeviceKeyboard.h>
#include <AzFramework/Input/Devices/Mouse/InputDeviceMouse.h>
#include <AzFramework/Physics/Common/PhysicsSceneQueries.h>
#include <AzFramework/Physics/PhysicsScene.h>
#include <AzFramework/Physics/RigidBodyBus.h>

namespace OpenCryBridge
{
    namespace
    {
        constexpr const char* RuntimeDirectoryKey = "/O3DE/OpenCryBridge/RuntimeDirectory";
        constexpr const char* ScriptPathKey = "/O3DE/OpenCryBridge/ScriptPath";
        constexpr float FallbackStep = 1.0f / 60.0f;
        constexpr float MaxFrameTime = 0.25f;

        AZ::Vector3 ToAz(const OcbVec3& v)
        {
            return AZ::Vector3(v.x, v.y, v.z);
        }

        OcbVec3 FromAz(const AZ::Vector3& v)
        {
            return { v.GetX(), v.GetY(), v.GetZ() };
        }

        int32_t CopyOut(AZStd::string_view text, char* buffer, int32_t capacity)
        {
            if (buffer && capacity > 0)
            {
                const size_t count = AZStd::min(text.size(), static_cast<size_t>(capacity - 1));
                memcpy(buffer, text.data(), count);
                buffer[count] = '\\0';
            }
            return static_cast<int32_t>(text.size());
        }

        AZStd::string Setting(const char* key)
        {
            AZStd::string value;
            if (auto* registry = AZ::SettingsRegistry::Get())
            {
                registry->Get(value, key);
            }
            AZ::IO::FixedMaxPath resolved;
            auto* files = AZ::IO::FileIOBase::GetInstance();
            if (!value.empty() && files && files->ResolvePath(resolved, AZ::IO::PathView(value)))
            {
                return AZStd::string(resolved.c_str());
            }
            return value;
        }

        AZ::Entity* FindEntity(OcbEntity id)
        {
            AZ::Entity* entity = nullptr;
            AZ::ComponentApplicationBus::BroadcastResult(entity, &AZ::ComponentApplicationRequests::FindEntity, AZ::EntityId(id));
            return entity;
        }

        Physics::RigidBodyRequests* FindBody(OcbEntity id)
        {
            return Physics::RigidBodyRequestBus::FindFirstHandler(AZ::EntityId(id));
        }

        // EntityId's invalid value is not 0, so 0 is translated at the boundary.
        OcbEntity ToHandle(AZ::EntityId id)
        {
            return id.IsValid() ? static_cast<OcbEntity>(static_cast<AZ::u64>(id)) : 0;
        }

        int32_t GetTransforms(void*, const OcbEntity* entities, OcbTransform* out, int32_t count)
        {
            int32_t done = 0;
            for (int32_t i = 0; i < count; ++i)
            {
                if (auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(entities[i])))
                {
                    const AZ::Transform& world = handler->GetWorldTM();
                    const AZ::Quaternion rotation = world.GetRotation();
                    out[i] = { FromAz(world.GetTranslation()), rotation.GetX(), rotation.GetY(), rotation.GetZ(), rotation.GetW(),
                               world.GetUniformScale() };
                    ++done;
                }
            }
            return done;
        }

        int32_t SetTransforms(void*, const OcbEntity* entities, const OcbTransform* in, int32_t count)
        {
            int32_t done = 0;
            for (int32_t i = 0; i < count; ++i)
            {
                const OcbTransform& value = in[i];
                const AZ::Quaternion rotation(value.qx, value.qy, value.qz, value.qw);
                const AZ::Vector3 position = ToAz(value.position);
                auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(entities[i]));
                // A NaN from a script would spread through physics and rendering, so it stops here.
                if (handler && position.IsFinite() && rotation.IsFinite() && !rotation.IsZero() && AZ::IsFiniteFloat(value.scale))
                {
                    handler->SetWorldTM(AZ::Transform(position, rotation.GetNormalized(), AZ::GetMax(value.scale, AZ::MinTransformScale)));
                    ++done;
                }
            }
            return done;
        }

        int32_t Raycast(void*, OcbVec3 start, OcbVec3 direction, float distance, OcbEntity ignore, OcbRayHit* out)
        {
            auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
            const auto scene = scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
            if (scene == AzPhysics::InvalidSceneHandle)
            {
                return 0;
            }
            AzPhysics::RayCastRequest request;
            request.m_start = ToAz(start);
            request.m_direction = ToAz(direction);
            request.m_distance = distance;
            request.m_filterCallback = [ignored = AZ::EntityId(ignore)](const AzPhysics::SimulatedBody* body, const Physics::Shape*)
            {
                return body && body->GetEntityId() == ignored ? AzPhysics::SceneQuery::QueryHitType::None
                                                              : AzPhysics::SceneQuery::QueryHitType::Block;
            };
            const AzPhysics::SceneQueryHits result = scenes->QueryScene(scene, &request);
            if (result.m_hits.empty())
            {
                return 0;
            }
            const AzPhysics::SceneQueryHit& hit = result.m_hits.front();
            *out = { ToHandle(hit.m_entityId), FromAz(hit.m_position), FromAz(hit.m_normal), hit.m_distance };
            return 1;
        }

        template<typename Call>
        int32_t WithBody(OcbEntity entity, Call&& call)
        {
            Physics::RigidBodyRequests* body = FindBody(entity);
            if (body)
            {
                call(*body);
            }
            return body ? 1 : 0;
        }

        AZStd::string ToJson(const PropertyMap& properties)
        {
            rapidjson::StringBuffer buffer;
            rapidjson::Writer<rapidjson::StringBuffer> writer(buffer);
            writer.StartObject();
            for (const auto& [name, value] : properties)
            {
                writer.Key(name.c_str(), static_cast<rapidjson::SizeType>(name.size()));
                writer.String(value.c_str(), static_cast<rapidjson::SizeType>(value.size()));
            }
            writer.EndObject();
            return AZStd::string(buffer.GetString(), buffer.GetSize());
        }

        //! Reads a string through the "returns full length, or -1" convention of the ABI.
        template<typename Read>
        AZStd::string ReadString(Read&& read)
        {
            const int32_t length = read(nullptr, 0);
            if (length <= 0)
            {
                return {};
            }
            AZStd::string text(length + 1, '\\0');
            const int32_t written = read(text.data(), length + 1);
            text.resize(AZ::GetClamp(written, 0, length));
            return text;
        }
    } // namespace

    AZ_COMPONENT_IMPL(SystemComponent, "OpenCryBridgeSystemComponent", SystemComponentTypeId);

    SystemComponent::SystemComponent()
        : InputChannelEventListener(InputChannelEventListener::GetPriorityUI(), false) // like LyShine, before the game
        , InputTextEventListener(InputTextEventListener::GetPriorityUI(), false)
        , m_physicsStep(
              [this](AzPhysics::SceneHandle, float step)
              {
                  if (m_host.IsRunning())
                  {
                      m_host.Api().fixed_tick(step);
                  }
              },
              aznumeric_cast<int32_t>(AzPhysics::SceneEvents::PhysicsStartFinishSimulationPriority::Scripting))
    {
    }

    void SystemComponent::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<SystemComponent, AZ::Component>()->Version(1);
        }
    }

    void SystemComponent::GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided)
    {
        provided.push_back(AZ_CRC_CE("OpenCryBridgeService"));
    }

    void SystemComponent::GetIncompatibleServices(AZ::ComponentDescriptor::DependencyArrayType& incompatible)
    {
        incompatible.push_back(AZ_CRC_CE("OpenCryBridgeService"));
    }

    OcbHostApi SystemComponent::MakeHostApi()
    {
        OcbHostApi api{};
        api.version = OCB_ABI_VERSION;
        api.size = sizeof(api);
        api.context = this;
        api.log = [](void* self, int32_t level, const char* message)
        {
            static_cast<SystemComponent*>(self)->m_cry.Log(static_cast<OcbLogLevel>(level), message);
        };
        api.execute_command = [](void* self, const char* command) -> int32_t
        {
            return static_cast<SystemComponent*>(self)->m_cry.Execute(command) ? 1 : 0;
        };
        api.get_cvar = [](void* self, const char* name, char* buffer, int32_t capacity) -> int32_t
        {
            const auto value = static_cast<SystemComponent*>(self)->m_cry.GetVariable(name);
            return value ? CopyOut(*value, buffer, capacity) : -1;
        };
        api.entity_exists = [](void*, OcbEntity id) -> int32_t
        {
            return FindEntity(id) ? 1 : 0;
        };
        api.entity_name = [](void*, OcbEntity id, char* buffer, int32_t capacity) -> int32_t
        {
            const AZ::Entity* entity = FindEntity(id);
            return entity ? CopyOut(entity->GetName(), buffer, capacity) : -1;
        };
        api.entity_find = [](void*, const char* name) -> OcbEntity
        {
            // Lowest id wins, so the answer does not depend on hash order.
            AZ::EntityId found;
            AZ::ComponentApplicationBus::Broadcast(
                &AZ::ComponentApplicationRequests::EnumerateEntities,
                [&found, name](AZ::Entity* entity)
                {
                    if (entity->GetState() == AZ::Entity::State::Active && entity->GetName() == name &&
                        (!found.IsValid() || entity->GetId() < found))
                    {
                        found = entity->GetId();
                    }
                });
            return ToHandle(found);
        };
        api.entity_parent = [](void*, OcbEntity id) -> OcbEntity
        {
            auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(id));
            return handler ? ToHandle(handler->GetParentId()) : 0;
        };
        api.get_transforms = &GetTransforms;
        api.set_transforms = &SetTransforms;
        api.raycast = &Raycast;
        api.get_velocity = [](void*, OcbEntity id, OcbVec3* out) -> int32_t
        {
            return WithBody(id, [out](Physics::RigidBodyRequests& body) { *out = FromAz(body.GetLinearVelocity()); });
        };
        api.set_velocity = [](void*, OcbEntity id, OcbVec3 value) -> int32_t
        {
            return WithBody(id, [&value](Physics::RigidBodyRequests& body) { body.SetLinearVelocity(ToAz(value)); });
        };
        api.apply_impulse = [](void*, OcbEntity id, OcbVec3 value) -> int32_t
        {
            return WithBody(id, [&value](Physics::RigidBodyRequests& body) { body.ApplyLinearImpulse(ToAz(value)); });
        };
        api.get_input = [](void* self, const char* channel) -> float
        {
            const auto& input = static_cast<SystemComponent*>(self)->m_input;
            const auto found = input.find(channel);
            return found == input.end() ? 0.0f : found->second.m_value != 0.0f ? found->second.m_value : found->second.m_new;
        };
        api.entity_create = &World::CreateEntity;
        api.entity_destroy = &World::DestroyEntity;
        api.entity_set_parent = &World::SetParent;
        api.draw_lines = &World::DrawLines;
        api.collect_triangles = &World::CollectTriangles;
        api.register_command = [](void* self, const char* name, const char* help) -> int32_t
        {
            return static_cast<SystemComponent*>(self)->m_cry.AddCommand(name, help) ? 1 : 0;
        };
        api.get_screen = [](void*, OcbScreen* out) -> int32_t
        {
            const Overlay* overlay = OverlayInterface::Get();
            if (!overlay || !overlay->GetSize(out->width, out->height))
            {
                return 0;
            }
            AZ::Vector2 cursor = AZ::Vector2::CreateZero();
            AzFramework::InputSystemCursorRequestBus::EventResult(cursor, AzFramework::InputDeviceMouse::Id,
                &AzFramework::InputSystemCursorRequests::GetSystemCursorPositionNormalized);
            out->cursor_x = cursor.GetX();
            out->cursor_y = cursor.GetY();
            return 1;
        };
        api.show_overlay = [](void*, const uint8_t* pixels, int32_t width, int32_t height) -> int32_t
        {
            Overlay* overlay = OverlayInterface::Get();
            return overlay && overlay->Show(pixels, width, height) ? 1 : 0;
        };
        api.capture_input = [](void* self, int32_t flags)
        {
            static_cast<SystemComponent*>(self)->CaptureInput(flags);
        };
        return api;
    }

    void SystemComponent::Activate()
    {
        m_cry.Connect();
        const AZStd::string runtime = Setting(RuntimeDirectoryKey);
        if (!m_host.Start(std::filesystem::path(reinterpret_cast<const char8_t*>(runtime.c_str())), MakeHostApi()))
        {
            AZ_Warning("C#", false, "C# is off: %s", m_host.Error().c_str());
            return;
        }
        m_cry.SetCommandHandler(
            [this](const char* line)
            {
                if (m_host.IsRunning())
                {
                    m_host.Api().run_command(line);
                }
            });
        if (const AZStd::string scripts = Setting(ScriptPathKey); !scripts.empty())
        {
            LoadScripts(scripts);
        }
        InputChannelEventListener::Connect();
        InputTextEventListener::Connect();
        AZ::TickBus::Handler::BusConnect();
        AzFramework::GameEntityContextEventBus::Handler::BusConnect();
    }

    void SystemComponent::Deactivate()
    {
        AzFramework::GameEntityContextEventBus::Handler::BusDisconnect();
        AZ::TickBus::Handler::BusDisconnect();
        InputTextEventListener::Disconnect();
        InputChannelEventListener::Disconnect();
        m_physicsStep.Disconnect();
        m_input.clear();
        m_host.Stop();
        CaptureInput(0);
        m_cry.Disconnect();
    }

    void SystemComponent::ConnectPhysics()
    {
        auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
        const auto scene = scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
        if (scene != AzPhysics::InvalidSceneHandle)
        {
            scenes->RegisterSceneSimulationStartHandler(scene, m_physicsStep);
            m_unsimulated = 0.0f;
        }
    }

    void SystemComponent::OnTick(float deltaTime, AZ::ScriptTimePoint)
    {
        // O3DE's first frame can report the time since the computer started. A slow frame must not make scripts jump.
        deltaTime = AZ::GetMin(deltaTime, MaxFrameTime);
        // The default scene appears and disappears with levels and game mode.
        if (!m_physicsStep.IsConnected())
        {
            ConnectPhysics();
        }
        if (!m_physicsStep.IsConnected())
        {
            // Without a physics scene, scripts still get fixed updates. A long stall is not replayed.
            m_unsimulated = AZ::GetMin(m_unsimulated + deltaTime, 5 * FallbackStep);
            for (; m_unsimulated >= FallbackStep; m_unsimulated -= FallbackStep)
            {
                m_host.Api().fixed_tick(FallbackStep);
            }
        }
        m_time += deltaTime;
        m_host.Api().tick(m_time, deltaTime);
        for (auto& [name, input] : m_input)
        {
            input.m_new = 0.0f;
        }
    }

    void SystemComponent::OnPreGameEntitiesStarted()
    {
        m_time = 0.0; // every level, and every run in the Editor, starts from zero
    }

    int SystemComponent::GetTickOrder()
    {
        return AZ::TICK_GAME;
    }

    bool SystemComponent::OnInputChannelEventFiltered(const AzFramework::InputChannel& channel)
    {
        using AzFramework::InputDeviceMouse;
        const AzFramework::InputChannelId& id = channel.GetInputChannelId();
        const bool wheel = id == InputDeviceMouse::Movement::Z;
        const bool moved = id == InputDeviceMouse::Movement::X || id == InputDeviceMouse::Movement::Y ||
            id == InputDeviceMouse::SystemCursorPosition;
        const bool began = channel.IsStateBegan();
        const bool ended = channel.IsStateEnded();
        const float value = ended ? 0.0f : channel.GetValue();

        // s&box's rule: a key or button belongs to whoever has it when it goes down, until it comes up. So typing in a panel
        // moves no player and the click that closes a menu fires no gun, in scripts and in O3DE's own components.
        Input& input = m_input[id.GetName()];
        if (began || wheel || moved)
        {
            input.m_taken = IsCaptured(channel);
        }
        input.m_value = input.m_taken ? 0.0f : value;
        if (began)
        {
            input.m_new = input.m_value;
        }
        // Panels need every press in order. A held key repeats its state each frame, and only the wheel needs that.
        if (m_host.IsRunning() && !moved && (wheel ? value != 0.0f : began || ended))
        {
            m_host.Api().input_event(id.GetName(), value);
        }
        return input.m_taken && !ended; // a release is for everyone, so nothing stays pressed
    }

    bool SystemComponent::IsCaptured(const AzFramework::InputChannel& channel) const
    {
        using namespace AzFramework;
        const InputDeviceId device = channel.GetInputDevice().GetInputDeviceId();
        const InputChannelId& id = channel.GetInputChannelId();
        int32_t flag = 0;
        if (InputDeviceKeyboard::IsKeyboardDevice(device))
        {
            flag = OCB_CAPTURE_KEYBOARD;
        }
        else if (InputDeviceMouse::IsMouseDevice(device) && id != InputDeviceMouse::SystemCursorPosition)
        {
            const bool movement = id == InputDeviceMouse::Movement::X || id == InputDeviceMouse::Movement::Y;
            flag = movement ? OCB_CAPTURE_CURSOR : OCB_CAPTURE_MOUSE;
        }
        return (m_captured & flag) != 0;
    }

    bool SystemComponent::OnInputTextEventFiltered(const AZStd::string& textUTF8)
    {
        if (m_host.IsRunning())
        {
            m_host.Api().text_input(textUTF8.c_str());
        }
        return (m_captured & OCB_CAPTURE_KEYBOARD) != 0;
    }

    void SystemComponent::CaptureInput(int32_t flags)
    {
        using namespace AzFramework;
        ShowCursor((flags & OCB_CAPTURE_CURSOR) != 0);
        // This opens the keyboard on the screen of a phone. Elsewhere typed text arrives anyway, unless O3DE was built otherwise.
        if ((flags & ~m_captured) & OCB_CAPTURE_KEYBOARD)
        {
            InputTextEntryRequestBus::Broadcast(&InputTextEntryRequests::TextEntryStart, InputTextEntryRequests::VirtualKeyboardOptions());
        }
        else if ((m_captured & ~flags) & OCB_CAPTURE_KEYBOARD)
        {
            InputTextEntryRequestBus::Broadcast(&InputTextEntryRequests::TextEntryStop);
        }
        m_captured = flags;
    }

    void SystemComponent::ShowCursor(bool visible)
    {
        using namespace AzFramework;
        if (visible == m_gameCursor.has_value())
        {
            return;
        }
        SystemCursorState next = SystemCursorState::UnconstrainedAndVisible;
        if (visible)
        {
            SystemCursorState current = SystemCursorState::Unknown;
            InputSystemCursorRequestBus::EventResult(current, InputDeviceMouse::Id, &InputSystemCursorRequests::GetSystemCursorState);
            m_gameCursor = current;
        }
        else
        {
            next = *m_gameCursor;
            m_gameCursor.reset();
        }
        if (next != SystemCursorState::Unknown)
        {
            InputSystemCursorRequestBus::Event(InputDeviceMouse::Id, &InputSystemCursorRequests::SetSystemCursorState, next);
        }
    }

    bool SystemComponent::IsRunning() const
    {
        return m_host.IsRunning();
    }

    bool SystemComponent::LoadScripts(const AZStd::string& path)
    {
        return m_host.IsRunning() && m_host.Api().load_scripts(path.c_str()) != 0;
    }

    OcbInstance SystemComponent::CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties)
    {
        return m_host.IsRunning() ? m_host.Api().create(ToHandle(entity), type.c_str(), ToJson(properties).c_str()) : 0;
    }

    void SystemComponent::DestroyScript(OcbInstance instance)
    {
        if (m_host.IsRunning())
        {
            m_host.Api().destroy(instance);
        }
    }

    bool SystemComponent::SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value)
    {
        return m_host.IsRunning() && m_host.Api().set_property(instance, name.c_str(), value.c_str()) != 0;
    }

    AZStd::string SystemComponent::GetScriptProperty(OcbInstance instance, const AZStd::string& name) const
    {
        if (!m_host.IsRunning())
        {
            return {};
        }
        return ReadString([&](char* buffer, int32_t capacity) { return m_host.Api().get_property(instance, name.c_str(), buffer, capacity); });
    }

    AZStd::string SystemComponent::DescribeScripts() const
    {
        if (!m_host.IsRunning())
        {
            return {};
        }
        return ReadString([&](char* buffer, int32_t capacity) { return m_host.Api().describe_types(buffer, capacity); });
    }
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Clients/SystemComponent.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include "../Cry/CryServices.h"
#include "../Host/DotNetHost.h"

#include <OpenCryBridge/OpenCryBridgeBus.h>

#include <AzCore/Component/Component.h>
#include <AzCore/Component/TickBus.h>
#include <AzCore/std/containers/unordered_map.h>
#include <AzFramework/Entity/GameEntityContextBus.h>
#include <AzFramework/Input/Buses/Requests/InputSystemCursorRequestBus.h>
#include <AzFramework/Input/Events/InputChannelEventListener.h>
#include <AzFramework/Input/Events/InputTextEventListener.h>
#include <AzFramework/Physics/Common/PhysicsEvents.h>

namespace OpenCryBridge
{
    //! Runs .NET and answers its calls. O3DE stays in charge of entities, time and physics.
    class SystemComponent
        : public AZ::Component
        , public Interface::Registrar
        , private AZ::TickBus::Handler
        , private AzFramework::GameEntityContextEventBus::Handler
        , private AzFramework::InputChannelEventListener
        , private AzFramework::InputTextEventListener
    {
    public:
        AZ_COMPONENT_DECL(SystemComponent);

        SystemComponent();

        static void Reflect(AZ::ReflectContext* context);
        static void GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided);
        static void GetIncompatibleServices(AZ::ComponentDescriptor::DependencyArrayType& incompatible);

        bool IsRunning() const override;
        bool LoadScripts(const AZStd::string& path) override;
        OcbInstance CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties) override;
        void DestroyScript(OcbInstance instance) override;
        bool SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value) override;
        AZStd::string GetScriptProperty(OcbInstance instance, const AZStd::string& name) const override;
        AZStd::string DescribeScripts() const override;

    private:
        void Activate() override;
        void Deactivate() override;
        void OnTick(float deltaTime, AZ::ScriptTimePoint time) override;
        int GetTickOrder() override;
        void OnPreGameEntitiesStarted() override;
        bool OnInputChannelEventFiltered(const AzFramework::InputChannel& channel) override;
        bool OnInputTextEventFiltered(const AZStd::string& textUTF8) override;
        void CaptureInput(int32_t flags);
        bool IsCaptured(const AzFramework::InputChannel& channel) const;
        void ShowCursor(bool visible);

        void ConnectPhysics();
        OcbHostApi MakeHostApi();

        //! What scripts may know of an input channel.
        struct Input
        {
            float m_value = 0.0f;
            float m_new = 0.0f; //!< pressed since the last tick, so a key that goes down and up between two frames still counts
            bool m_taken = false; //!< went down in a panel, so nobody else hears of it before it comes up
        };

        DotNetHost m_host;
        CryServices m_cry;
        AZStd::unordered_map<AZStd::string, Input> m_input;
        AzPhysics::SceneEvents::OnSceneSimulationStartHandler m_physicsStep;
        AZStd::optional<AzFramework::SystemCursorState> m_gameCursor; //!< set while C# shows the cursor
        int32_t m_captured = 0; //!< OCB_CAPTURE_ flags
        double m_time = 0.0;
        float m_unsimulated = 0.0f;
    };
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Cry/CryServices.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CryServices.h"

#include <AzCore/Debug/Trace.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/std/algorithm.h>

#include <IConsole.h>
#include <ILog.h>
#include <ISystem.h>

namespace OpenCryBridge
{
    namespace
    {
        AZStd::function<void(const char*)> g_commandHandler;

        //! The console hands over the words. The C# side wants the line, because it knows about quotes.
        void RunCommand(AZStd::string& name, const AZ::ConsoleCommandContainer& words)
        {
            AZStd::string line = name;
            for (const AZStd::string_view word : words)
            {
                line += ' ';
                line += word;
            }
            if (g_commandHandler)
            {
                g_commandHandler(line.c_str());
            }
        }
    } // namespace

    CryServices::Command::Command(const char* name, const char* help)
        : m_name(name)
        , m_help(help)
        , m_functor(m_name.c_str(), m_help.c_str(), AZ::ConsoleFunctorFlags::DontReplicate, AZ::TypeId::CreateNull(), m_name, &RunCommand)
    {
    }

    void CryServices::Connect()
    {
        // CrySystem may already be up, for example when the Gem is activated late.
        CrySystemRequestBus::BroadcastResult(m_system, &CrySystemRequestBus::Events::GetCrySystem);
        CrySystemEventBus::Handler::BusConnect();
    }

    void CryServices::Disconnect()
    {
        CrySystemEventBus::Handler::BusDisconnect();
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            for (const auto& command : m_commands)
            {
                console->RemoveCommand(command->m_name.c_str());
            }
        }
        m_commands.clear();
        g_commandHandler = nullptr;
        m_system = nullptr;
    }

    void CryServices::SetCommandHandler(AZStd::function<void(const char* line)> handler)
    {
        g_commandHandler = AZStd::move(handler);
    }

    bool CryServices::AddCommand(const char* name, const char* help)
    {
        // Scripts add their commands again after every reload.
        if (AZStd::any_of(m_commands.begin(), m_commands.end(), [name](const auto& command) { return command->m_name == name; }))
        {
            return true;
        }
        auto* console = AZ::Interface<AZ::IConsole>::Get();
        if (console && console->HasCommand(name, AZ::ConsoleFunctorFlags::Null))
        {
            AZ_Warning("C#", false, "The console command '%s' is taken, so the C# one was not added.", name);
            return false;
        }
        m_commands.push_back(AZStd::make_unique<Command>(name, help));
        return true;
    }

    void CryServices::OnCrySystemInitialized(ISystem& system, const SSystemInitParams&)
    {
        m_system = &system;
    }

    void CryServices::OnCrySystemShutdown(ISystem&)
    {
        m_system = nullptr;
    }

    void CryServices::Log(OcbLogLevel level, const char* message) const
    {
        if (ILog* log = m_system ? m_system->GetILog() : nullptr)
        {
            const auto type = level == OCB_LOG_ERROR ? IMiniLog::eError : level == OCB_LOG_WARNING ? IMiniLog::eWarning : IMiniLog::eAlways;
            log->LogWithType(type, "[C#] %s", message);
            return;
        }
        AZ_Error("C#", level != OCB_LOG_ERROR, "%s", message);
        AZ_Warning("C#", level != OCB_LOG_WARNING, "%s", message);
        if (level == OCB_LOG_INFO)
        {
            AZ_Printf("C#", "%s\\n", message);
        }
    }

    bool CryServices::Execute(const char* command) const
    {
        // Commands registered with AzCore come first: they report whether they ran.
        if (auto* console = AZ::Interface<AZ::IConsole>::Get(); console && console->PerformCommand(command).IsSuccess())
        {
            return true;
        }
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            console->ExecuteString(command);
            return true;
        }
        return false;
    }

    AZStd::optional<AZStd::string> CryServices::GetVariable(const char* name) const
    {
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            if (ICVar* variable = console->GetCVar(name))
            {
                return AZStd::string(variable->GetString());
            }
        }
        if (auto* console = AZ::Interface<AZ::IConsole>::Get())
        {
            AZ::CVarFixedString value;
            if (console->GetCvarValue(name, value) == AZ::GetValueResult::Success)
            {
                return AZStd::string(value.c_str(), value.size());
            }
        }
        return AZStd::nullopt;
    }
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Cry/CryServices.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <AzCore/Console/IConsole.h>
#include <AzCore/std/containers/vector.h>
#include <AzCore/std/functional.h>
#include <AzCore/std/optional.h>
#include <AzCore/std/smart_ptr/unique_ptr.h>
#include <AzCore/std/string/string.h>
#include <CrySystemBus.h>

namespace OpenCryBridge
{
    //! Logging, console commands and console variables through CryCommon, the CryEngine-derived
    //! layer that ships in O3DE. Falls back to AzCore when CrySystem is not running, as in tools
    //! and headless builds that leave it out.
    class CryServices : private CrySystemEventBus::Handler
    {
    public:
        CryServices() = default;
        CryServices(const CryServices&) = delete;
        CryServices& operator=(const CryServices&) = delete;

        void Connect();
        void Disconnect();

        void Log(OcbLogLevel level, const char* message) const;
        bool Execute(const char* command) const;
        AZStd::optional<AZStd::string> GetVariable(const char* name) const;

        //! Adds a console command that is sent to the handler as a whole line. It works in both consoles of O3DE:
        //! CryCommon's, which is the Editor's, and AzCore's, which a game opens with the key ~.
        //! False when the name belongs to someone else.
        bool AddCommand(const char* name, const char* help);
        void SetCommandHandler(AZStd::function<void(const char* line)> handler);

    private:
        void OnCrySystemInitialized(ISystem& system, const SSystemInitParams& parameters) override;
        void OnCrySystemShutdown(ISystem& system) override;

        //! A command of AzCore's console. CrySystem copies those to CryCommon's console by itself.
        struct Command
        {
            Command(const char* name, const char* help);

            AZStd::string m_name;
            AZStd::string m_help;
            AZ::ConsoleFunctor<AZStd::string, false> m_functor; // points to the two above, so a command never moves
        };

        ISystem* m_system = nullptr;
        AZStd::vector<AZStd::unique_ptr<Command>> m_commands;
    };
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Host/DotNetHost.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "DotNetHost.h"

#include <array>
#include <cstdio>
#include <cstdlib>
#include <sstream>
#include <vector>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#define OCB_CALL __cdecl
#define OCB_TEXT(text) L##text
#else
#include <dlfcn.h>
#define OCB_CALL
#define OCB_TEXT(text) text
#endif

namespace OpenCryBridge
{
    namespace
    {
        namespace fs = std::filesystem;
        using Char = fs::path::value_type; // UTF-16 on Windows and UTF-8 elsewhere, as hostfxr expects

        // The documented hostfxr entry points: https://learn.microsoft.com/dotnet/core/tutorials/netcore-hosting
        using InitializeFn = int32_t(OCB_CALL*)(const Char* runtimeConfig, const void* parameters, void** context);
        using GetDelegateFn = int32_t(OCB_CALL*)(void* context, int32_t type, void** function);
        using GetPropertyFn = int32_t(OCB_CALL*)(void* context, const Char* name, const Char** value);
        using CloseFn = int32_t(OCB_CALL*)(void* context);
#if defined(_WIN32)
        using LoadAssemblyFn = int(__stdcall*)(const Char*, const Char*, const Char*, const Char*, void*, void**);
#else
        using LoadAssemblyFn = int (*)(const Char*, const Char*, const Char*, const Char*, void*, void**);
#endif
        constexpr int32_t LoadAssemblyAndGetFunctionPointer = 5;
        const Char* const UnmanagedCallersOnlyMethod = reinterpret_cast<const Char*>(static_cast<intptr_t>(-1));

        void* OpenLibrary(const fs::path& path)
        {
#if defined(_WIN32)
            return reinterpret_cast<void*>(::LoadLibraryW(path.c_str()));
#else
            return ::dlopen(path.c_str(), RTLD_LAZY | RTLD_LOCAL);
#endif
        }

        template<typename Function>
        Function Symbol(void* library, const char* name)
        {
#if defined(_WIN32)
            return reinterpret_cast<Function>(::GetProcAddress(static_cast<HMODULE>(library), name));
#else
            return reinterpret_cast<Function>(::dlsym(library, name));
#endif
        }

        fs::path Environment(const char* name)
        {
#if defined(_WIN32)
            const std::wstring wide(name, name + std::char_traits<char>::length(name));
            const wchar_t* value = ::_wgetenv(wide.c_str());
#else
            const char* value = std::getenv(name);
#endif
            return value ? fs::path(value) : fs::path();
        }

        //! Numeric parts of "10.0.16". A preview suffix is ignored, so a release sorts equal to its previews.
        std::array<int, 3> ParseVersion(const std::string& text)
        {
            std::array<int, 3> parts{};
            size_t index = 0;
            for (const char c : text)
            {
                if (c >= '0' && c <= '9')
                {
                    parts[index] = parts[index] * 10 + (c - '0');
                }
                else if (c != '.' || ++index == parts.size())
                {
                    break;
                }
            }
            return parts;
        }

        std::string Hex(int32_t code)
        {
            char buffer[16];
            std::snprintf(buffer, sizeof(buffer), "0x%08x", static_cast<unsigned>(code));
            return buffer;
        }

        //! O3DE's libraries and Qt export the OpenSSL and Brotli built into them. On Linux those take the place of the system's
        //! inside .NET, and the Editor crashes when C# computes its first hash. Opening .NET's own libraries before it does, with
        //! their own dependencies ahead of everything else, keeps the two apart.
        void KeepNativeLibrariesApart([[maybe_unused]] const Char* searchDirectories)
        {
#if !defined(_WIN32) && defined(RTLD_DEEPBIND)
            constexpr int mode = RTLD_LAZY | RTLD_LOCAL | RTLD_DEEPBIND;
            // Some builds of .NET end the process when they find no OpenSSL. Leave that to the moment it is needed.
            const bool hasOpenSsl = ::dlopen("libssl.so.3", mode) || ::dlopen("libssl.so.1.1", mode);
            std::istringstream directories(searchDirectories ? searchDirectories : "");
            for (std::string directory; std::getline(directories, directory, ':');)
            {
                ::dlopen((directory + "/libSystem.IO.Compression.Native.so").c_str(), mode);
                if (hasOpenSsl)
                {
                    ::dlopen((directory + "/libSystem.Security.Cryptography.Native.OpenSsl.so").c_str(), mode);
                }
            }
#endif
        }

        LoadAssemblyFn g_loadAssembly = nullptr; // set once: the runtime lives as long as the process
    } // namespace

    fs::path DotNetHost::FindHostFxr(const fs::path& dotnetRoot)
    {
        std::vector<fs::path> roots;
        if (!dotnetRoot.empty())
        {
            roots.push_back(dotnetRoot);
        }
        else
        {
            roots.push_back(Environment("DOTNET_ROOT"));
#if defined(_WIN32)
            roots.push_back(Environment("ProgramFiles") / "dotnet");
#elif defined(__APPLE__)
            roots.insert(roots.end(), { "/usr/local/share/dotnet", "/opt/homebrew/opt/dotnet/libexec" });
#else
            roots.insert(roots.end(), { "/usr/lib/dotnet", "/usr/share/dotnet", "/usr/lib64/dotnet", "/snap/dotnet-sdk/current" });
#endif
#if !defined(_WIN32)
            if (const fs::path home = Environment("HOME"); !home.empty())
            {
                roots.push_back(home / ".dotnet");
            }
#endif
        }

#if defined(_WIN32)
        constexpr const char* fileName = "hostfxr.dll";
#elif defined(__APPLE__)
        constexpr const char* fileName = "libhostfxr.dylib";
#else
        constexpr const char* fileName = "libhostfxr.so";
#endif
        for (const fs::path& root : roots)
        {
            if (root.empty())
            {
                continue;
            }
            fs::path best;
            std::array<int, 3> bestVersion{ -1, 0, 0 };
            std::error_code error;
            for (const auto& entry : fs::directory_iterator(root / "host" / "fxr", error))
            {
                const auto version = ParseVersion(entry.path().filename().string());
                if (version > bestVersion && fs::exists(entry.path() / fileName, error))
                {
                    bestVersion = version;
                    best = entry.path() / fileName;
                }
            }
            if (!best.empty())
            {
                return best;
            }
        }
        return {};
    }

    bool DotNetHost::Start(const fs::path& runtimeDirectory, const OcbHostApi& host)
    {
        if (m_running)
        {
            return true;
        }
        const fs::path assembly = runtimeDirectory / "OpenCry.Managed.dll";
        const fs::path config = runtimeDirectory / "OpenCry.Managed.runtimeconfig.json";
        std::error_code error;
        if (!fs::exists(assembly, error) || !fs::exists(config, error))
        {
            return Fail("OpenCry.Managed was not found in " + runtimeDirectory.string() + ". Run Scripts/setup.py first.");
        }

        if (!g_loadAssembly)
        {
            const fs::path library = FindHostFxr();
            if (library.empty())
            {
                return Fail("No .NET runtime was found. Install .NET 10 or newer, or set DOTNET_ROOT.");
            }
            void* hostfxr = OpenLibrary(library);
            const auto initialize = hostfxr ? Symbol<InitializeFn>(hostfxr, "hostfxr_initialize_for_runtime_config") : nullptr;
            const auto getDelegate = hostfxr ? Symbol<GetDelegateFn>(hostfxr, "hostfxr_get_runtime_delegate") : nullptr;
            const auto getProperty = hostfxr ? Symbol<GetPropertyFn>(hostfxr, "hostfxr_get_runtime_property_value") : nullptr;
            const auto close = hostfxr ? Symbol<CloseFn>(hostfxr, "hostfxr_close") : nullptr;
            if (!initialize || !getDelegate || !getProperty || !close)
            {
                return Fail("Could not load " + library.string());
            }

            void* context = nullptr;
            // Positive codes mean the runtime was already started by someone else, which is fine.
            int32_t code = initialize(config.c_str(), nullptr, &context);
            if (code < 0 || !context)
            {
                return Fail("The .NET runtime did not start (" + Hex(code) + "). The installed version may be too old.");
            }
            const Char* searchDirectories = nullptr;
            getProperty(context, OCB_TEXT("NATIVE_DLL_SEARCH_DIRECTORIES"), &searchDirectories);
            KeepNativeLibrariesApart(searchDirectories);
            void* function = nullptr;
            code = getDelegate(context, LoadAssemblyAndGetFunctionPointer, &function);
            close(context);
            if (code != 0 || !function)
            {
                return Fail("The .NET runtime did not provide its loader (" + Hex(code) + ").");
            }
            g_loadAssembly = reinterpret_cast<LoadAssemblyFn>(function);
        }

        void* entry = nullptr;
        const int code = g_loadAssembly(assembly.c_str(), OCB_TEXT("OpenCry.Bridge, OpenCry.Managed"), OCB_TEXT("Initialize"),
            UnmanagedCallersOnlyMethod, nullptr, &entry);
        if (code != 0 || !entry)
        {
            return Fail("OpenCry.Bridge.Initialize could not be loaded (" + Hex(code) + ").");
        }

        m_api = {};
        m_api.version = OCB_ABI_VERSION;
        m_api.size = sizeof(OcbManagedApi);
        if (!reinterpret_cast<OcbInitializeFn>(entry)(&host, &m_api))
        {
            return Fail("The C# assemblies and this Gem were built from different versions. Rebuild both.");
        }
        m_error.clear();
        m_running = true;
        return true;
    }

    void DotNetHost::Stop()
    {
        if (m_running)
        {
            m_running = false;
            m_api.shutdown();
            m_api = {};
        }
    }

    bool DotNetHost::Fail(std::string message)
    {
        m_error = std::move(message);
        return false;
    }
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/Host/DotNetHost.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <filesystem>
#include <string>

namespace OpenCryBridge
{
    //! Starts the .NET runtime inside this process and connects it to the bridge.
    //! Uses only the standard library, so it builds and is tested without O3DE.
    class DotNetHost
    {
    public:
        //! runtimeDirectory holds OpenCry.Managed.dll and its runtimeconfig.json.
        //! .NET cannot be unloaded or started twice in one process. Later calls reuse it.
        bool Start(const std::filesystem::path& runtimeDirectory, const OcbHostApi& host);
        void Stop();

        bool IsRunning() const { return m_running; }
        const OcbManagedApi& Api() const { return m_api; }
        const std::string& Error() const { return m_error; }

        //! Newest hostfxr library in the given .NET install, or in the usual places when empty.
        static std::filesystem::path FindHostFxr(const std::filesystem::path& dotnetRoot = {});

    private:
        bool Fail(std::string message);

        OcbManagedApi m_api{};
        std::string m_error;
        bool m_running = false;
    };
} // namespace OpenCryBridge
'''

FILES['OpenCryBridge/Code/Source/OpenHeaders/Catalog.inl'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
/* Generated by Scripts/generate_headers.py from Headers/catalog.txt. */

{ "assert.h", "assert.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_ASSERT_H },
{ "complex.h", "complex.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_COMPLEX_H },
{ "ctype.h", "ctype.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_CTYPE_H },
{ "errno.h", "errno.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_ERRNO_H },
{ "fenv.h", "fenv.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_FENV_H },
{ "float.h", "float.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_FLOAT_H },
{ "inttypes.h", "inttypes.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_INTTYPES_H },
{ "iso646.h", "iso646.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_ISO646_H },
{ "limits.h", "limits.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_LIMITS_H },
{ "locale.h", "locale.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_LOCALE_H },
{ "math.h", "math.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_MATH_H },
{ "setjmp.h", "setjmp.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_SETJMP_H },
{ "signal.h", "signal.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_SIGNAL_H },
{ "stdalign.h", "stdalign.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDALIGN_H },
{ "stdarg.h", "stdarg.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDARG_H },
{ "stdatomic.h", "stdatomic.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDATOMIC_H },
{ "stdbool.h", "stdbool.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDBOOL_H },
{ "stddef.h", "stddef.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDDEF_H },
{ "stdint.h", "stdint.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDINT_H },
{ "stdio.h", "stdio.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDIO_H },
{ "stdlib.h", "stdlib.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDLIB_H },
{ "stdnoreturn.h", "stdnoreturn.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STDNORETURN_H },
{ "string.h", "string.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_STRING_H },
{ "tgmath.h", "tgmath.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_TGMATH_H },
{ "threads.h", "threads.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_THREADS_H },
{ "time.h", "time.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_TIME_H },
{ "uchar.h", "uchar.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_UCHAR_H },
{ "wchar.h", "wchar.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_WCHAR_H },
{ "wctype.h", "wctype.h", "", "", "", "", OPENHEADERS_KIND_STD, OPENHEADERS_HAS_WCTYPE_H },
{ "aio.h", "aio.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_AIO_H },
{ "alloca.h", "alloca.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ALLOCA_H },
{ "argp.h", "argp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ARGP_H },
{ "arpa/inet.h", "arpa/inet.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ARPA_INET_H },
{ "cpio.h", "cpio.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_CPIO_H },
{ "dirent.h", "dirent.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_DIRENT_H },
{ "dlfcn.h", "dlfcn.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_DLFCN_H },
{ "fcntl.h", "fcntl.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FCNTL_H },
{ "fmtmsg.h", "fmtmsg.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FMTMSG_H },
{ "fnmatch.h", "fnmatch.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FNMATCH_H },
{ "ftw.h", "ftw.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_FTW_H },
{ "getopt.h", "getopt.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_GETOPT_H },
{ "glob.h", "glob.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_GLOB_H },
{ "grp.h", "grp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_GRP_H },
{ "iconv.h", "iconv.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ICONV_H },
{ "langinfo.h", "langinfo.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_LANGINFO_H },
{ "libgen.h", "libgen.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_LIBGEN_H },
{ "malloc.h", "malloc.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MALLOC_H },
{ "memory.h", "memory.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MEMORY_H },
{ "monetary.h", "monetary.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MONETARY_H },
{ "mqueue.h", "mqueue.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_MQUEUE_H },
{ "ndbm.h", "ndbm.h", "GPL-3.0", "", "libgdbm-compat-dev", "provided on Linux by GDBM", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NDBM_H },
{ "net/if.h", "net/if.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NET_IF_H },
{ "netdb.h", "netdb.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETDB_H },
{ "netinet/in.h", "netinet/in.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETINET_IN_H },
{ "netinet/tcp.h", "netinet/tcp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETINET_TCP_H },
{ "nl_types.h", "nl_types.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NL_TYPES_H },
{ "poll.h", "poll.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_POLL_H },
{ "pthread.h", "pthread.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_PTHREAD_H },
{ "pwd.h", "pwd.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_PWD_H },
{ "regex.h", "regex.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_REGEX_H },
{ "sched.h", "sched.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SCHED_H },
{ "search.h", "search.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SEARCH_H },
{ "semaphore.h", "semaphore.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SEMAPHORE_H },
{ "spawn.h", "spawn.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SPAWN_H },
{ "strings.h", "strings.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_STRINGS_H },
{ "stropts.h", "stropts.h", "", "", "", "removed from glibc 2.30 and later", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_STROPTS_H },
{ "sys/ipc.h", "sys/ipc.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_IPC_H },
{ "sys/mman.h", "sys/mman.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_MMAN_H },
{ "sys/msg.h", "sys/msg.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_MSG_H },
{ "sys/resource.h", "sys/resource.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_RESOURCE_H },
{ "sys/select.h", "sys/select.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SELECT_H },
{ "sys/sem.h", "sys/sem.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SEM_H },
{ "sys/shm.h", "sys/shm.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SHM_H },
{ "sys/socket.h", "sys/socket.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_SOCKET_H },
{ "sys/stat.h", "sys/stat.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_STAT_H },
{ "sys/statvfs.h", "sys/statvfs.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_STATVFS_H },
{ "sys/time.h", "sys/time.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_TIME_H },
{ "sys/times.h", "sys/times.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_TIMES_H },
{ "sys/types.h", "sys/types.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_TYPES_H },
{ "sys/uio.h", "sys/uio.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_UIO_H },
{ "sys/un.h", "sys/un.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_UN_H },
{ "sys/utsname.h", "sys/utsname.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_UTSNAME_H },
{ "sys/wait.h", "sys/wait.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYS_WAIT_H },
{ "syslog.h", "syslog.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_SYSLOG_H },
{ "tar.h", "tar.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_TAR_H },
{ "termios.h", "termios.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_TERMIOS_H },
{ "trace.h", "trace.h", "", "", "", "POSIX tracing, not implemented by Linux", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_TRACE_H },
{ "ulimit.h", "ulimit.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_ULIMIT_H },
{ "unistd.h", "unistd.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_UNISTD_H },
{ "utime.h", "utime.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_UTIME_H },
{ "utmpx.h", "utmpx.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_UTMPX_H },
{ "wordexp.h", "wordexp.h", "", "", "", "", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_WORDEXP_H },
{ "tcp/ip.h", "netinet/ip.h", "", "", "", "IP header; TCP is netinet/tcp.h", OPENHEADERS_KIND_POSIX, OPENHEADERS_HAS_NETINET_IP_H },
{ "windows.h", "windows.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINDOWS_H },
{ "windef.h", "windef.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINDEF_H },
{ "winbase.h", "winbase.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINBASE_H },
{ "winuser.h", "winuser.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINUSER_H },
{ "wingdi.h", "wingdi.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINGDI_H },
{ "winsock2.h", "winsock2.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WINSOCK2_H },
{ "ws2tcpip.h", "ws2tcpip.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_WS2TCPIP_H },
{ "shlobj.h", "shlobj.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_SHLOBJ_H },
{ "shellapi.h", "shellapi.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_SHELLAPI_H },
{ "commdlg.h", "commdlg.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_COMMDLG_H },
{ "mmsystem.h", "mmsystem.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_MMSYSTEM_H },
{ "rpc.h", "rpc.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_RPC_H },
{ "zmouse.h", "zmouse.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_ZMOUSE_H },
{ "xinput.h", "xinput.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_XINPUT_H },
{ "dsound.h", "dsound.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_DSOUND_H },
{ "audioclient.h", "audioclient.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_AUDIOCLIENT_H },
{ "d3d9.h", "d3d9.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_D3D9_H },
{ "d3d11.h", "d3d11.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_D3D11_H },
{ "dxgi.h", "dxgi.h", "", "", "", "", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_DXGI_H },
{ "dos.h", "dos.h", "", "", "", "DOS and old Windows compilers only", OPENHEADERS_KIND_WIN, OPENHEADERS_HAS_DOS_H },
{ "yaml.h", "yaml.h", "MIT", "libyaml", "libyaml-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_YAML_H },
{ "expat.h", "expat.h", "MIT", "expat", "libexpat1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_EXPAT_H },
{ "libxml/xml.h", "libxml/parser.h", "MIT", "libxml2", "libxml2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBXML_PARSER_H },
{ "cbor.h", "cbor.h", "MIT", "libcbor", "libcbor-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CBOR_H },
{ "msgpack.h", "msgpack.h", "BSL-1.0", "msgpack-c", "libmsgpack-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MSGPACK_H },
{ "protobuf-c.h", "protobuf-c/protobuf-c.h", "BSD-2-Clause", "protobuf-c", "libprotobuf-c-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PROTOBUF_C_PROTOBUF_C_H },
{ "avro.h", "avro.h", "Apache-2.0", "avro-c", "libavro-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_AVRO_H },
{ "bson.h", "bson/bson.h", "Apache-2.0", "libbson", "libbson-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BSON_BSON_H },
{ "json-c/json.h", "json-c/json.h", "MIT", "json-c", "libjson-c-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_JSON_C_JSON_H },
{ "sqlite3.h", "sqlite3.h", "blessing", "sqlite3", "libsqlite3-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SQLITE3_H },
{ "unicode/utypes.h", "unicode/utypes.h", "Unicode-3.0", "icu", "libicu-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_UNICODE_UTYPES_H },
{ "pcre.h", "pcre2.h", "BSD-3-Clause", "pcre2", "libpcre2-dev", "PCRE2 replaces the retired PCRE", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PCRE2_H },
{ "uuid/uuid.h", "uuid/uuid.h", "BSD-3-Clause", "libuuid", "uuid-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_UUID_UUID_H },
{ "harfbuzz/hb.h", "hb.h", "MIT", "harfbuzz", "libharfbuzz-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HB_H },
{ "freetype/ft2build.h", "ft2build.h", "FTL", "freetype", "libfreetype-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FT2BUILD_H },
{ "opus.h", "opus/opus.h", "BSD-3-Clause", "opus", "libopus-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPUS_OPUS_H },
{ "vorbis/codec.h", "vorbis/codec.h", "BSD-3-Clause", "libvorbis", "libvorbis-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VORBIS_CODEC_H },
{ "flac.h", "FLAC/all.h", "BSD-3-Clause", "libflac", "libflac-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FLAC_ALL_H },
{ "mpg123.h", "mpg123.h", "LGPL-2.1", "mpg123", "libmpg123-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MPG123_H },
{ "alsa/asoundlib.h", "alsa/asoundlib.h", "LGPL-2.1", "alsa", "libasound2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ALSA_ASOUNDLIB_H },
{ "pulse/simple.h", "pulse/simple.h", "LGPL-2.1", "", "libpulse-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PULSE_SIMPLE_H },
{ "al.h", "AL/al.h", "LGPL-2.0", "openal-soft", "libopenal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_AL_AL_H },
{ "alc.h", "AL/alc.h", "LGPL-2.0", "openal-soft", "libopenal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_AL_ALC_H },
{ "opensl/sl.h", "SLES/OpenSLES.h", "Khronos", "", "", "part of the Android NDK", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SLES_OPENSLES_H },
{ "sndfile.h", "sndfile.h", "LGPL-2.1", "libsndfile", "libsndfile1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SNDFILE_H },
{ "samplerate.h", "samplerate.h", "BSD-2-Clause", "libsamplerate", "libsamplerate0-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SAMPLERATE_H },
{ "soundtouch/SoundTouch.h", "soundtouch/SoundTouch.h", "LGPL-2.1", "soundtouch", "libsoundtouch-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOUNDTOUCH_SOUNDTOUCH_H },
{ "ladspa.h", "ladspa.h", "LGPL-2.1", "", "ladspa-sdk", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LADSPA_H },
{ "lv2/lv2plug.in/ns/lv2core/lv2.h", "lv2/core/lv2.h", "ISC", "lv2", "lv2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LV2_CORE_LV2_H },
{ "jack/jack.h", "jack/jack.h", "LGPL-2.1", "jack2", "libjack-jackd2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_JACK_JACK_H },
{ "portaudio.h", "portaudio.h", "MIT", "portaudio", "portaudio19-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PORTAUDIO_H },
{ "gsm.h", "gsm/gsm.h", "ISC", "libgsm", "libgsm1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GSM_GSM_H },
{ "speex/speex.h", "speex/speex.h", "BSD-3-Clause", "speex", "libspeex-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SPEEX_SPEEX_H },
{ "codec2.h", "codec2/codec2.h", "LGPL-2.1", "", "libcodec2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CODEC2_CODEC2_H },
{ "avcodec.h", "libavcodec/avcodec.h", "LGPL-2.1", "ffmpeg", "libavcodec-dev", "some build options make it GPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBAVCODEC_AVCODEC_H },
{ "avformat.h", "libavformat/avformat.h", "LGPL-2.1", "ffmpeg", "libavformat-dev", "some build options make it GPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBAVFORMAT_AVFORMAT_H },
{ "swscale.h", "libswscale/swscale.h", "LGPL-2.1", "ffmpeg", "libswscale-dev", "some build options make it GPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBSWSCALE_SWSCALE_H },
{ "stb_image.h", "stb_image.h", "MIT", "stb", "libstb-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_STB_IMAGE_H },
{ "stb_image_write.h", "stb_image_write.h", "MIT", "stb", "libstb-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_STB_IMAGE_WRITE_H },
{ "png.h", "png.h", "libpng-2.0", "libpng", "libpng-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PNG_H },
{ "jpeglib.h", "jpeglib.h", "IJG", "libjpeg-turbo", "libjpeg-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_JPEGLIB_H },
{ "tiff.h", "tiff.h", "libtiff", "tiff", "libtiff-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TIFF_H },
{ "leptonica/allheaders.h", "leptonica/allheaders.h", "BSD-2-Clause", "leptonica", "libleptonica-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LEPTONICA_ALLHEADERS_H },
{ "tesseract/capi.h", "tesseract/capi.h", "Apache-2.0", "tesseract", "libtesseract-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TESSERACT_CAPI_H },
{ "libraw/libraw.h", "libraw/libraw.h", "LGPL-2.1", "libraw", "libraw-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBRAW_LIBRAW_H },
{ "libvips/header.h", "vips/vips.h", "LGPL-2.1", "libvips", "libvips-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VIPS_VIPS_H },
{ "gd.h", "gd.h", "GD", "libgd", "libgd-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GD_H },
{ "cairo.h", "cairo/cairo.h", "LGPL-2.1", "cairo", "libcairo2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CAIRO_CAIRO_H },
{ "cairo-pdf.h", "cairo/cairo-pdf.h", "LGPL-2.1", "cairo", "libcairo2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CAIRO_CAIRO_PDF_H },
{ "ImageMagick/magick.h", "MagickWand/MagickWand.h", "ImageMagick", "imagemagick", "libmagickwand-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MAGICKWAND_MAGICKWAND_H },
{ "opencv2/core.h", "opencv2/core.hpp", "Apache-2.0", "opencv4", "libopencv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENCV2_CORE_HPP },
{ "opencv2/imgproc.h", "opencv2/imgproc.hpp", "Apache-2.0", "opencv4", "libopencv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENCV2_IMGPROC_HPP },
{ "opencv2/highgui.h", "opencv2/highgui.hpp", "Apache-2.0", "opencv4", "libopencv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENCV2_HIGHGUI_HPP },
{ "podofo.h", "podofo/podofo.h", "LGPL-2.0", "podofo", "libpodofo-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PODOFO_PODOFO_H },
{ "cups/cups.h", "cups/cups.h", "Apache-2.0", "", "libcups2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CUPS_CUPS_H },
{ "GL/gl.h", "GL/gl.h", "MIT", "opengl", "libgl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GL_H },
{ "opengl/gl.h", "GL/gl.h", "MIT", "opengl", "libgl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GL_H },
{ "GL/glu.h", "GL/glu.h", "SGI-B-2.0", "glu", "libglu1-mesa-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GLU_H },
{ "GL/glext.h", "GL/glext.h", "MIT", "opengl-registry", "libgl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GL_GLEXT_H },
{ "vulkan/vulkan.h", "vulkan/vulkan.h", "Apache-2.0", "vulkan-headers", "libvulkan-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VULKAN_VULKAN_H },
{ "opencl.h", "CL/cl.h", "Apache-2.0", "opencl", "opencl-headers", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CL_CL_H },
{ "opencl/cl.h", "CL/cl.h", "Apache-2.0", "opencl", "opencl-headers", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CL_CL_H },
{ "X11/Xlib.h", "X11/Xlib.h", "MIT", "libx11", "libx11-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_X11_XLIB_H },
{ "glib.h", "glib.h", "LGPL-2.1", "glib", "libglib2.0-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GLIB_H },
{ "gtk/gtk.h", "gtk/gtk.h", "LGPL-2.1", "gtk", "libgtk-4-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GTK_GTK_H },
{ "SDL2/SDL.h", "SDL2/SDL.h", "Zlib", "sdl2", "libsdl2-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SDL2_SDL_H },
{ "GLFW/glfw3.h", "GLFW/glfw3.h", "Zlib", "glfw3", "libglfw3-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GLFW_GLFW3_H },
{ "imgui.h", "imgui.h", "MIT", "imgui", "libimgui-dev", "O3DE has an ImGui Gem", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMGUI_H },
{ "imgui_impl_win32.h", "imgui_impl_win32.h", "MIT", "imgui", "libimgui-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMGUI_IMPL_WIN32_H },
{ "imgui_impl_opengl3.h", "imgui_impl_opengl3.h", "MIT", "imgui", "libimgui-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMGUI_IMPL_OPENGL3_H },
{ "nuklear.h", "nuklear.h", "MIT", "nuklear", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_NUKLEAR_H },
{ "box2d/box2d.h", "box2d/box2d.h", "MIT", "box2d", "libbox2d-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BOX2D_BOX2D_H },
{ "bullet/btBulletCollisionCommon.h", "btBulletCollisionCommon.h", "Zlib", "bullet3", "libbullet-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BTBULLETCOLLISIONCOMMON_H },
{ "bullet/btBulletDynamicsCommon.h", "btBulletDynamicsCommon.h", "Zlib", "bullet3", "libbullet-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BTBULLETDYNAMICSCOMMON_H },
{ "ode/ode.h", "ode/ode.h", "BSD-3-Clause", "ode", "libode-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ODE_ODE_H },
{ "chipmunk/chipmunk.h", "chipmunk/chipmunk.h", "MIT", "chipmunk", "chipmunk-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CHIPMUNK_CHIPMUNK_H },
{ "mujoco/mjdata.h", "mujoco/mjdata.h", "Apache-2.0", "mujoco", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MUJOCO_MJDATA_H },
{ "gazebo/gazebo.h", "gz/sim/Server.hh", "Apache-2.0", "", "", "Gazebo Classic is retired; O3DE has ROS 2 Gems", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GZ_SIM_SERVER_HH },
{ "ros/ros.h", "rclcpp/rclcpp.hpp", "Apache-2.0", "", "", "ROS 2 replaces ROS 1; O3DE has a ROS 2 Gem", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_RCLCPP_RCLCPP_HPP },
{ "ompl/base/StateSpace.h", "ompl/base/StateSpace.h", "BSD-3-Clause", "ompl", "libompl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OMPL_BASE_STATESPACE_H },
{ "assimp/Importer.h", "assimp/Importer.hpp", "BSD-3-Clause", "assimp", "libassimp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ASSIMP_IMPORTER_HPP },
{ "assimp/scene.h", "assimp/scene.h", "BSD-3-Clause", "assimp", "libassimp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ASSIMP_SCENE_H },
{ "assimp/assimp.h", "assimp/cimport.h", "BSD-3-Clause", "assimp", "libassimp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ASSIMP_CIMPORT_H },
{ "lib3mf.h", "lib3mf.h", "BSD-2-Clause", "lib3mf", "lib3mf-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIB3MF_H },
{ "physfs.h", "physfs.h", "Zlib", "physfs", "libphysfs-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PHYSFS_H },
{ "physicsfs.h", "physfs.h", "Zlib", "physfs", "libphysfs-dev", "same library as physfs.h", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PHYSFS_H },
{ "lua.h", "lua.h", "MIT", "lua", "liblua5.4-dev", "O3DE already embeds Lua", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LUA_H },
{ "lualib.h", "lualib.h", "MIT", "lua", "liblua5.4-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LUALIB_H },
{ "lauxlib.h", "lauxlib.h", "MIT", "lua", "liblua5.4-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LAUXLIB_H },
{ "python.h", "Python.h", "PSF-2.0", "python3", "python3-dev", "O3DE already embeds Python", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PYTHON_H },
{ "mono/metadata/assembly.h", "mono/metadata/assembly.h", "MIT", "", "libmono-2.0-dev", "this Gem hosts modern .NET instead", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MONO_METADATA_ASSEMBLY_H },
{ "zlib.h", "zlib.h", "Zlib", "zlib", "zlib1g-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ZLIB_H },
{ "miniz.h", "miniz.h", "MIT", "miniz", "libminiz-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MINIZ_H },
{ "archive.h", "archive.h", "BSD-2-Clause", "libarchive", "libarchive-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ARCHIVE_H },
{ "curl/curl.h", "curl/curl.h", "curl", "curl", "libcurl4-openssl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CURL_CURL_H },
{ "openssl/ssl.h", "openssl/ssl.h", "Apache-2.0", "openssl", "libssl-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENSSL_SSL_H },
{ "net/enet.h", "enet/enet.h", "MIT", "enet", "libenet-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ENET_ENET_H },
{ "secp256k1.h", "secp256k1.h", "MIT", "secp256k1", "libsecp256k1-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SECP256K1_H },
{ "ed25519.h", "sodium.h", "ISC", "libsodium", "libsodium-dev", "libsodium provides Ed25519", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SODIUM_H },
{ "sofia-sip/sip.h", "sofia-sip/sip.h", "LGPL-2.1", "", "libsofia-sip-ua-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOFIA_SIP_SIP_H },
{ "bitcoin/block.h", "bitcoin/block.h", "MIT", "", "", "Bitcoin Core source tree, not an installed library", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_BITCOIN_BLOCK_H },
{ "gdal.h", "gdal.h", "MIT", "gdal", "libgdal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GDAL_H },
{ "ogr_api.h", "ogr_api.h", "MIT", "gdal", "libgdal-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OGR_API_H },
{ "proj_api.h", "proj.h", "MIT", "proj", "libproj-dev", "proj_api.h was removed in PROJ 8", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PROJ_H },
{ "geos_c.h", "geos_c.h", "LGPL-2.1", "geos", "libgeos-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GEOS_C_H },
{ "liblas/capi/liblas.h", "liblas/capi/liblas.h", "BSD-3-Clause", "liblas", "liblas-c-dev", "PDAL is the maintained successor", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBLAS_CAPI_LIBLAS_H },
{ "shapefil.h", "shapefil.h", "MIT", "shapelib", "libshp-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SHAPEFIL_H },
{ "mapserver.h", "mapserver/mapserver.h", "MIT", "", "libmapserver-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MAPSERVER_MAPSERVER_H },
{ "sosi.h", "sosi.h", "MIT", "", "", "FYBA", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOSI_H },
{ "dcmtk/dcmdata/dctk.h", "dcmtk/dcmdata/dctk.h", "BSD-3-Clause", "dcmtk", "libdcmtk-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_DCMTK_DCMDATA_DCTK_H },
{ "itkImage.h", "itkImage.h", "Apache-2.0", "itk", "libinsighttoolkit5-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ITKIMAGE_H },
{ "vtk.h", "vtkVersion.h", "BSD-3-Clause", "vtk", "libvtk9-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_VTKVERSION_H },
{ "openslide.h", "openslide/openslide.h", "LGPL-2.1", "openslide", "libopenslide-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENSLIDE_OPENSLIDE_H },
{ "htslib/sam.h", "htslib/sam.h", "MIT", "htslib", "libhts-dev", "also reads BAM", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_SAM_H },
{ "bam.h", "htslib/sam.h", "MIT", "htslib", "libhts-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_SAM_H },
{ "vcf.h", "htslib/vcf.h", "MIT", "htslib", "libhts-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_VCF_H },
{ "fasta.h", "htslib/faidx.h", "MIT", "htslib", "libhts-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_HTSLIB_FAIDX_H },
{ "gromacs/trajectory.h", "gromacs/trajectory/trajectoryframe.h", "LGPL-2.1", "", "libgromacs-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_GROMACS_TRAJECTORY_TRAJECTORYFRAME_H },
{ "SoapySDR/Device.h", "SoapySDR/Device.h", "BSL-1.0", "", "libsoapysdr-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOAPYSDR_DEVICE_H },
{ "tensorflow/c/c_api.h", "tensorflow/c/c_api.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TENSORFLOW_C_C_API_H },
{ "onnxruntime_c_api.h", "onnxruntime_c_api.h", "MIT", "onnxruntime", "libonnxruntime-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ONNXRUNTIME_C_API_H },
{ "tvm/runtime/c_runtime_api.h", "tvm/runtime/c_runtime_api.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TVM_RUNTIME_C_RUNTIME_API_H },
{ "libtorch/torch.h", "torch/torch.h", "BSD-3-Clause", "libtorch", "libtorch-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TORCH_TORCH_H },
{ "mxnet/c_api.h", "mxnet/c_api.h", "Apache-2.0", "", "", "the project is retired", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MXNET_C_API_H },
{ "QuEST.h", "quest.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_QUEST_H },
{ "freertos/FreeRTOS.h", "FreeRTOS.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FREERTOS_H },
{ "freertos/task.h", "task.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_TASK_H },
{ "freertos/queue.h", "queue.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_QUEUE_H },
{ "freertos/semphr.h", "semphr.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SEMPHR_H },
{ "rtems.h", "rtems.h", "BSD-2-Clause", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_RTEMS_H },
{ "zephyr/kernel.h", "zephyr/kernel.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ZEPHYR_KERNEL_H },
{ "contiki.h", "contiki.h", "BSD-3-Clause", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CONTIKI_H },
{ "ucos_ii.h", "ucos_ii.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_UCOS_II_H },
{ "xenomai/rtdm.h", "rtdm/rtdm.h", "LGPL-2.1", "", "libxenomai-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_RTDM_RTDM_H },
{ "dnp3.h", "opendnp3/DNP3Manager.h", "Apache-2.0", "", "", "archived upstream", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPENDNP3_DNP3MANAGER_H },
{ "mbmaster.h", "modbus/modbus.h", "LGPL-2.1", "libmodbus", "libmodbus-dev", "libmodbus covers the master role", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MODBUS_MODBUS_H },
{ "mb_slave.h", "modbus/modbus.h", "LGPL-2.1", "libmodbus", "libmodbus-dev", "libmodbus covers the slave role", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MODBUS_MODBUS_H },
{ "modbus_solar.h", "modbus/modbus.h", "LGPL-2.1", "libmodbus", "libmodbus-dev", "SunSpec registers over Modbus", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_MODBUS_MODBUS_H },
{ "opcua.h", "open62541/server.h", "MPL-2.0", "open62541", "libopen62541-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OPEN62541_SERVER_H },
{ "csp/csp.h", "csp/csp.h", "MIT", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_CSP_CSP_H },
{ "libsgp4/sgp4.h", "SGP4.h", "Apache-2.0", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SGP4_H },
{ "energyplus/api.h", "EnergyPlus/api/runtime.h", "BSD-3-Clause", "", "", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_ENERGYPLUS_API_RUNTIME_H },
{ "fuse.h", "fuse3/fuse.h", "LGPL-2.1", "libfuse", "libfuse3-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FUSE3_FUSE_H },
{ "libvirt/libvirt.h", "libvirt/libvirt.h", "LGPL-2.1", "libvirt", "libvirt-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBVIRT_LIBVIRT_H },
{ "xen/xen.h", "xen/xen.h", "MIT", "", "libxen-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_XEN_XEN_H },
{ "libsolv/solver.h", "solv/solver.h", "BSD-3-Clause", "", "libsolv-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SOLV_SOLVER_H },
{ "ostree.h", "ostree-1/ostree.h", "LGPL-2.0", "", "libostree-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OSTREE_1_OSTREE_H },
{ "snapd-glib.h", "snapd-glib/snapd-glib.h", "LGPL-2.0", "", "libsnapd-glib-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SNAPD_GLIB_SNAPD_GLIB_H },
{ "flatpak.h", "flatpak/flatpak.h", "LGPL-2.1", "", "libflatpak-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_FLATPAK_FLATPAK_H },
{ "libpaper.h", "paper.h", "LGPL-2.1", "", "libpaper-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_PAPER_H },
{ "ogc/gx.h", "ogc/gx.h", "Zlib", "", "", "devkitPro libogc: GameCube and Wii", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_OGC_GX_H },
{ "nds.h", "nds.h", "Zlib", "", "", "devkitPro libnds: Nintendo DS", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_NDS_H },
{ "3ds.h", "3ds.h", "Zlib", "", "", "devkitPro libctru: Nintendo 3DS", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_3DS_H },
{ "switch.h", "switch.h", "ISC", "", "", "devkitPro libnx: Nintendo Switch homebrew", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SWITCH_H },
{ "libdragon.h", "libdragon.h", "Unlicense", "", "", "Nintendo 64", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBDRAGON_H },
{ "ps2sdk.h", "kernel.h", "AFL-2.0", "", "", "ps2dev: PlayStation 2", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_KERNEL_H },
{ "z88dk.h", "z88dk.h", "Clarified Artistic", "", "", "Z80 machines", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_Z88DK_H },
{ "nova/nova.h", "libnova/libnova.h", "LGPL-2.0", "", "libnova-dev", "", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBNOVA_LIBNOVA_H },
{ "freeswitch.h", "switch.h", "MPL-1.1", "", "", "MPL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_SWITCH_H },
{ "zfs.h", "libzfs.h", "CDDL-1.0", "", "libzfslinux-dev", "CDDL", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_LIBZFS_H },
{ "immintrin.h", "immintrin.h", "", "", "", "compiler intrinsics, x86 only", OPENHEADERS_KIND_OPEN, OPENHEADERS_HAS_IMMINTRIN_H },
{ "ao/ao.h", "ao/ao.h", "GPL-2.0", "", "libao-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_AO_AO_H },
{ "rubberband/RubberBandStretcher.h", "rubberband/RubberBandStretcher.h", "GPL-2.0", "rubberband", "librubberband-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_RUBBERBAND_RUBBERBANDSTRETCHER_H },
{ "gnuradio/fft/fft.h", "gnuradio/fft/fft.h", "GPL-3.0", "", "gnuradio-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_GNURADIO_FFT_FFT_H },
{ "gnss-sdr.h", "", "GPL-3.0", "", "gnss-sdr", "a program; it streams results over UDP", OPENHEADERS_KIND_GPL, 0 },
{ "gpredict.h", "", "GPL-2.0", "", "gpredict", "a program; it has a TCP control port", OPENHEADERS_KIND_GPL, 0 },
{ "pHash.h", "pHash.h", "GPL-3.0", "", "libphash0-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_PHASH_H },
{ "ch.h", "ch.h", "GPL-3.0", "", "", "ChibiOS/RT", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_CH_H },
{ "rtai.h", "rtai.h", "GPL-2.0", "", "", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_RTAI_H },
{ "libiec61850.h", "iec61850_client.h", "GPL-3.0", "", "", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_IEC61850_CLIENT_H },
{ "lib60870.h", "cs104_connection.h", "GPL-3.0", "", "", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_CS104_CONNECTION_H },
{ "ethercat.h", "ethercat.h", "GPL-2.0", "", "", "SOEM", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_ETHERCAT_H },
{ "profinet.h", "pnet_api.h", "GPL-3.0", "", "", "p-net", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_PNET_API_H },
{ "gbdk.h", "gb/gb.h", "GPL-2.0", "", "", "GBDK-2020, with a linking exception", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_GB_GB_H },
{ "qemu/qemu-common.h", "qemu-plugin.h", "GPL-2.0", "", "", "QEMU has no library; its plugin header is public", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_QEMU_PLUGIN_H },
{ "ntfs-3g/ntfs.h", "ntfs-3g/volume.h", "GPL-2.0", "", "ntfs-3g-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_NTFS_3G_VOLUME_H },
{ "ext2fs/ext2fs.h", "ext2fs/ext2fs.h", "GPL-2.0", "", "libext2fs-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_EXT2FS_EXT2FS_H },
{ "asterisk.h", "asterisk.h", "GPL-2.0", "", "asterisk-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_ASTERISK_H },
{ "ortp/ortp.h", "ortp/ortp.h", "AGPL-3.0", "", "libortp-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_ORTP_ORTP_H },
{ "poppler.h", "poppler/cpp/poppler-document.h", "GPL-2.0", "poppler", "libpoppler-cpp-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_POPPLER_CPP_POPPLER_DOCUMENT_H },
{ "mupdf/fitz.h", "mupdf/fitz.h", "AGPL-3.0", "libmupdf", "libmupdf-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_MUPDF_FITZ_H },
{ "rpm/rpmlib.h", "rpm/rpmlib.h", "GPL-2.0", "", "librpm-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_RPM_RPMLIB_H },
{ "dpkg/dpkg.h", "dpkg/dpkg.h", "GPL-2.0", "", "libdpkg-dev", "", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_DPKG_DPKG_H },
{ "dcraw.h", "libraw/libraw.h", "GPL-2.0", "libraw", "libraw-dev", "dcraw is one C file; LibRaw is its library form", OPENHEADERS_KIND_GPL, OPENHEADERS_HAS_LIBRAW_LIBRAW_H },
{ "openscad.h", "", "GPL-2.0", "", "openscad", "a program: call it and import the STL or 3MF result", OPENHEADERS_KIND_GPL, 0 },
{ "FMOD/fmod.h", "fmod.h", "proprietary", "", "", "O3DE has a MiniAudio Gem as an open choice", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_FMOD_H },
{ "cuda_runtime.h", "cuda_runtime.h", "proprietary", "", "", "OpenCL and Vulkan compute are open", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_CUDA_RUNTIME_H },
{ "vxworks.h", "vxWorks.h", "proprietary", "", "", "", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_VXWORKS_H },
{ "vmware.h", "", "proprietary", "", "", "open-vm-tools covers the guest side", OPENHEADERS_KIND_VENDOR, 0 },
{ "psxsdk.h", "", "mixed", "", "", "use PSn00bSDK (MPL-2.0)", OPENHEADERS_KIND_VENDOR, 0 },
{ "libultra.h", "ultra64.h", "proprietary", "", "", "use libdragon", OPENHEADERS_KIND_VENDOR, OPENHEADERS_HAS_ULTRA64_H },
{ "hstl.h", "", "", "", "", "STL files: import through Assimp", OPENHEADERS_KIND_NONE, 0 },
{ "gcode.h", "", "", "", "", "a text format, one command per line", OPENHEADERS_KIND_NONE, 0 },
{ "sdlang.h", "", "", "", "", "a text format", OPENHEADERS_KIND_NONE, 0 },
{ "ilbc.h", "", "BSD-3-Clause", "", "", "part of the WebRTC source tree", OPENHEADERS_KIND_NONE, 0 },
{ "vbox.h", "", "GPL-3.0", "", "", "VirtualBox offers a web service and COM interface", OPENHEADERS_KIND_NONE, 0 },
{ "darknet.h", "", "public domain", "", "", "source tree only; ONNX Runtime is packaged", OPENHEADERS_KIND_NONE, 0 },
{ "satnogs.h", "", "AGPL-3.0", "", "", "REST API", OPENHEADERS_KIND_NONE, 0 },
{ "libgreenstar.h", "", "", "", "", "no public project found", OPENHEADERS_KIND_NONE, 0 },
{ "sunspec.h", "", "", "", "", "register maps read over Modbus", OPENHEADERS_KIND_NONE, 0 },
{ "openadr.h", "", "", "", "", "XML or JSON over HTTPS", OPENHEADERS_KIND_NONE, 0 },
{ "plc.h", "", "", "", "", "IEC 61131-3: use Modbus or OPC UA", OPENHEADERS_KIND_NONE, 0 },
{ "scada.h", "", "", "", "", "a kind of system: use OPC UA, Modbus or DNP3", OPENHEADERS_KIND_NONE, 0 },
{ "projectq.h", "", "Apache-2.0", "", "", "a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "cirq.h", "", "Apache-2.0", "", "", "a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "qiskit/qasm.h", "", "Apache-2.0", "", "", "OpenQASM is a text format", OPENHEADERS_KIND_NONE, 0 },
{ "qsharp.h", "", "MIT", "", "", "a language with a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "monero/crypto.h", "", "BSD-3-Clause", "", "", "JSON-RPC to a wallet daemon", OPENHEADERS_KIND_NONE, 0 },
{ "web3.h", "", "", "", "", "JSON-RPC to an Ethereum node", OPENHEADERS_KIND_NONE, 0 },
{ "solana.h", "", "Apache-2.0", "", "", "JSON-RPC to a node", OPENHEADERS_KIND_NONE, 0 },
{ "ripple/ledger.h", "", "ISC", "", "", "JSON-RPC or WebSocket to rippled", OPENHEADERS_KIND_NONE, 0 },
{ "hyperledger/fabric.h", "", "Apache-2.0", "", "", "gRPC gateway", OPENHEADERS_KIND_NONE, 0 },
{ "BlockEmulator.h", "", "", "", "", "a research program in Go", OPENHEADERS_KIND_NONE, 0 },
{ "GeoChain.h", "", "", "", "", "no public C interface found", OPENHEADERS_KIND_NONE, 0 },
{ "NeuChain.h", "", "", "", "", "a research program", OPENHEADERS_KIND_NONE, 0 },
{ "OpenSimulator.h", "", "BSD-3-Clause", "", "", "C# server: use the libremetaverse NuGet package", OPENHEADERS_KIND_NONE, 0 },
{ "Aurora-Sim.h", "", "BSD-3-Clause", "", "", "C# OpenSimulator fork", OPENHEADERS_KIND_NONE, 0 },
{ "Halcyon.h", "", "BSD-3-Clause", "", "", "C# OpenSimulator fork", OPENHEADERS_KIND_NONE, 0 },
{ "libopenmetaverse.h", "", "BSD-3-Clause", "", "", "C#: reference it from a script project", OPENHEADERS_KIND_NONE, 0 },
{ "libremetaverse.h", "", "BSD-3-Clause", "", "", "C#: NuGet package LibreMetaverse", OPENHEADERS_KIND_NONE, 0 },
{ "VOS.h", "", "", "", "", "no public C interface found", OPENHEADERS_KIND_NONE, 0 },
{ "PyOGP.h", "", "Apache-2.0", "", "", "a Python package", OPENHEADERS_KIND_NONE, 0 },
{ "Corrade.h", "", "", "", "", "HTTP and MQTT interface; the C++ library of this name is unrelated", OPENHEADERS_KIND_NONE, 0 },
{ "XMPP.h", "strophe.h", "MIT", "", "libstrophe-dev", "libstrophe is a C client for XMPP", OPENHEADERS_KIND_NONE, OPENHEADERS_HAS_STROPHE_H },
{ "Subway.h", "", "GPL-3.0", "", "", "a chat program: speak XMPP or IRC to it", OPENHEADERS_KIND_NONE, 0 },
{ "Empathy.h", "", "GPL-2.0", "", "", "a chat program: speak XMPP or IRC to it", OPENHEADERS_KIND_NONE, 0 },
{ "Instantbird.h", "", "MPL-2.0", "", "", "a chat program: speak XMPP or IRC to it", OPENHEADERS_KIND_NONE, 0 },
{ "Matrioshka.h", "", "", "", "", "no public C interface found", OPENHEADERS_KIND_NONE, 0 },
{ "irc.h", "libircclient.h", "LGPL-3.0", "", "libircclient-dev", "a line-based text protocol", OPENHEADERS_KIND_NONE, OPENHEADERS_HAS_LIBIRCCLIENT_H },
{ "bbs.h", "", "", "", "", "Telnet or SSH with ANSI text", OPENHEADERS_KIND_NONE, 0 },
{ "tor.h", "", "BSD-3-Clause", "", "tor", "SOCKS5 on 9050 and a control port on 9051", OPENHEADERS_KIND_NONE, 0 },
{ "Tor/Browser.h", "", "MPL-2.0", "", "", "a program", OPENHEADERS_KIND_NONE, 0 },
{ "i2p.h", "", "BSD-3-Clause", "", "i2pd", "SAM bridge on port 7656", OPENHEADERS_KIND_NONE, 0 },
{ "Freenet.h", "", "", "", "", "FCP on port 9481", OPENHEADERS_KIND_NONE, 0 },
{ "ZeroNet.h", "", "GPL-3.0", "", "", "WebSocket on port 43110", OPENHEADERS_KIND_NONE, 0 },
{ "GNUnet.h", "gnunet/gnunet_util_lib.h", "AGPL-3.0", "", "libgnunet-dev", "", OPENHEADERS_KIND_NONE, OPENHEADERS_HAS_GNUNET_GNUNET_UTIL_LIB_H },
{ "Tribler.h", "", "GPL-3.0", "", "", "local REST API", OPENHEADERS_KIND_NONE, 0 },
{ "Riffle.h", "", "", "", "", "a research design", OPENHEADERS_KIND_NONE, 0 },
{ "Ahmia.h", "", "", "", "", "a web search site", OPENHEADERS_KIND_NONE, 0 },
{ "OnionScan.h", "", "", "", "", "a command-line program", OPENHEADERS_KIND_NONE, 0 },
{ "TorBot.h", "", "GPL-3.0", "", "", "a command-line program", OPENHEADERS_KIND_NONE, 0 },
{ "MISP.h", "", "AGPL-3.0", "", "", "REST API", OPENHEADERS_KIND_NONE, 0 },
{ "yacy.h", "", "GPL-2.0", "", "", "HTTP API on port 8090", OPENHEADERS_KIND_NONE, 0 },
{ "Spectre.h", "", "", "", "", "several unrelated projects use this name", OPENHEADERS_KIND_NONE, 0 },
{ "Phantom.h", "", "", "", "", "several unrelated projects use this name", OPENHEADERS_KIND_NONE, 0 },
{ "Coral.h", "", "", "", "", "several unrelated projects use this name", OPENHEADERS_KIND_NONE, 0 },
{ "IPFS.h", "", "MIT", "", "", "Kubo HTTP API on port 5001", OPENHEADERS_KIND_NONE, 0 },
{ "LBRY.h", "", "MIT", "", "", "JSON-RPC on port 5279", OPENHEADERS_KIND_NONE, 0 },
{ "openclaw.h", "", "", "", "", "no C interface; use its own network interface", OPENHEADERS_KIND_NONE, 0 },
{ "protocol.h", "", "", "", "", "not one specific header", OPENHEADERS_KIND_NONE, 0 },
'''

FILES['OpenCryBridge/Code/Source/OpenHeaders/OpenHeaders.c'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include <OpenHeaders/Detect.h>
#include <OpenHeaders/OpenHeaders.h>

#include <string.h>

static const OpenHeadersEntry s_entries[] = {
#include "Catalog.inl"
};

size_t OpenHeaders_Count(void)
{
    return sizeof(s_entries) / sizeof(s_entries[0]);
}

const OpenHeadersEntry* OpenHeaders_At(size_t index)
{
    return index < OpenHeaders_Count() ? &s_entries[index] : NULL;
}

const OpenHeadersEntry* OpenHeaders_Find(const char* name)
{
    size_t i;
    if (!name || !*name)
    {
        return NULL;
    }
    for (i = 0; i < OpenHeaders_Count(); ++i)
    {
        if (strcmp(s_entries[i].requested, name) == 0 || strcmp(s_entries[i].header, name) == 0)
        {
            return &s_entries[i];
        }
    }
    return NULL;
}
'''

FILES['OpenCryBridge/Code/Source/World/World.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "World.h"

#include <AzCore/Component/Entity.h>
#include <AzCore/Component/TransformBus.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/Math/Aabb.h>
#include <AzCore/Math/Color.h>
#include <AzCore/Math/Transform.h>
#include <AzFramework/Entity/EntityDebugDisplayBus.h>
#include <AzFramework/Entity/GameEntityContextBus.h>
#include <AzFramework/Physics/Common/PhysicsSceneQueries.h>
#include <AzFramework/Physics/Common/PhysicsSimulatedBody.h>
#include <AzFramework/Physics/PhysicsScene.h>
#include <AzFramework/Physics/Shape.h>
#include <AzFramework/Physics/ShapeConfiguration.h>

namespace OpenCryBridge::World
{
    namespace
    {
        AZ::Vector3 ToAz(const OcbVec3& v)
        {
            return AZ::Vector3(v.x, v.y, v.z);
        }

        //! Appends the shape as triangles in world space, counter-clockwise from outside.
        void AppendShape(const Physics::Shape& shape, const AzPhysics::SimulatedBody& body, const AZ::Aabb& bounds, AZStd::vector<AZ::Vector3>& out)
        {
            const auto configuration = shape.GetShapeConfiguration();
            const bool terrain = configuration && configuration->GetShapeType() == Physics::ShapeType::Heightfield;
            const auto [offset, rotation] = shape.GetLocalPose();
            // Heightfields come back upright already, so their local rotation, which only suits PhysX, is left out.
            const AZ::Transform world = AZ::Transform::CreateFromQuaternionAndTranslation(body.GetOrientation(), body.GetPosition()) *
                AZ::Transform::CreateFromQuaternionAndTranslation(terrain ? AZ::Quaternion::CreateIdentity() : rotation, offset);
            const AZ::Aabb local = bounds.GetTransformedAabb(world.GetInverse());

            AZStd::vector<AZ::Vector3> vertices;
            AZStd::vector<AZ::u32> indices;
            shape.GetGeometry(vertices, indices, &local);

            // Shapes without indices, which are terrain and convex hulls, give no promise about the order of their corners.
            AZ::Vector3 centre = AZ::Vector3::CreateZero();
            for (const AZ::Vector3& vertex : vertices)
            {
                centre += vertex / static_cast<float>(vertices.size());
            }
            const size_t count = indices.empty() ? vertices.size() : indices.size();
            for (size_t i = 0; i + 2 < count; i += 3)
            {
                const auto corner = [&](size_t at)
                {
                    return indices.empty() ? vertices[at] : vertices[indices[at]];
                };
                const AZ::Vector3 a = corner(i);
                AZ::Vector3 b = corner(i + 1);
                AZ::Vector3 c = corner(i + 2);
                if (indices.empty())
                {
                    const AZ::Vector3 outside = terrain ? AZ::Vector3::CreateAxisZ() : a - centre;
                    if ((b - a).Cross(c - a).Dot(outside) < 0.0f)
                    {
                        AZStd::swap(b, c);
                    }
                }
                out.insert(out.end(), { world.TransformPoint(a), world.TransformPoint(b), world.TransformPoint(c) });
            }
        }
    } // namespace

    OcbEntity CreateEntity(void*, const char* name, const OcbTransform* transform)
    {
        AZ::Entity* entity = nullptr;
        AzFramework::GameEntityContextRequestBus::BroadcastResult(entity, &AzFramework::GameEntityContextRequests::CreateGameEntity, name);
        if (!entity)
        {
            return 0;
        }
        entity->CreateComponent(AZ::TransformComponentTypeId);
        if (entity->GetState() == AZ::Entity::State::Constructed)
        {
            entity->Init(); // the entity context has usually done this already
        }
        entity->Activate();
        if (auto* handler = AZ::TransformBus::FindFirstHandler(entity->GetId()))
        {
            const AZ::Quaternion rotation(transform->qx, transform->qy, transform->qz, transform->qw);
            const AZ::Vector3 position = ToAz(transform->position);
            if (position.IsFinite() && rotation.IsFinite() && !rotation.IsZero() && AZ::IsFiniteFloat(transform->scale))
            {
                handler->SetWorldTM(AZ::Transform(position, rotation.GetNormalized(), AZ::GetMax(transform->scale, AZ::MinTransformScale)));
            }
        }
        return static_cast<OcbEntity>(static_cast<AZ::u64>(entity->GetId()));
    }

    int32_t DestroyEntity(void*, OcbEntity entity)
    {
        const AZ::EntityId id(entity);
        if (!AZ::TransformBus::FindFirstHandler(id))
        {
            return 0;
        }
        AzFramework::GameEntityContextRequestBus::Broadcast(&AzFramework::GameEntityContextRequests::DestroyGameEntityAndDescendants, id);
        return 1;
    }

    int32_t SetParent(void*, OcbEntity entity, OcbEntity parent)
    {
        auto* handler = AZ::TransformBus::FindFirstHandler(AZ::EntityId(entity));
        const AZ::EntityId target = parent ? AZ::EntityId(parent) : AZ::EntityId();
        // A loop of parents would never finish updating.
        for (AZ::EntityId ancestor = target; ancestor.IsValid();)
        {
            auto* next = AZ::TransformBus::FindFirstHandler(ancestor);
            if (!next || ancestor == AZ::EntityId(entity))
            {
                return 0;
            }
            ancestor = next->GetParentId();
        }
        if (!handler)
        {
            return 0;
        }
        handler->SetParent(target);
        return 1;
    }

    void DrawLines(void*, const OcbVec3* points, int32_t count, float r, float g, float b, float a)
    {
        using namespace AzFramework;
        DebugDisplayRequestBus::BusPtr bus;
        DebugDisplayRequestBus::Bind(bus, g_defaultSceneEntityDebugDisplayId);
        if (DebugDisplayRequests* display = DebugDisplayRequestBus::FindFirstHandler(bus))
        {
            AZStd::vector<AZ::Vector3> lines;
            lines.reserve(count);
            for (int32_t i = 0; i < count; ++i)
            {
                lines.push_back(ToAz(points[i]));
            }
            display->DrawLines(lines, AZ::Color(r, g, b, a));
        }
    }

    int32_t CollectTriangles(void*, OcbVec3 min, OcbVec3 max, OcbVec3* out, int32_t capacity)
    {
        auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
        const auto scene = scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
        const AZ::Aabb bounds = AZ::Aabb::CreateFromMinMax(ToAz(min), ToAz(max));
        if (scene == AzPhysics::InvalidSceneHandle || !bounds.IsValid() || !bounds.IsFinite())
        {
            return 0;
        }

        AzPhysics::OverlapRequest request =
            AzPhysics::OverlapRequestHelpers::CreateBoxOverlapRequest(bounds.GetExtents(), AZ::Transform::CreateTranslation(bounds.GetCenter()));
        request.m_queryType = AzPhysics::SceneQuery::QueryType::Static;
        // The plain result list stops at the scene's limit, 32 by default.
        AZStd::vector<AzPhysics::SceneQueryHit> hits;
        request.m_unboundedOverlapHitCallback = [&hits](AZStd::optional<AzPhysics::SceneQueryHit>&& hit)
        {
            if (hit && hit->m_shape)
            {
                hits.push_back(*hit);
            }
            return true;
        };
        scenes->QueryScene(scene, &request);

        AZStd::vector<AZ::Vector3> triangles;
        for (const AzPhysics::SceneQueryHit& hit : hits)
        {
            if (const auto* body = scenes->GetSimulatedBodyFromHandle(scene, hit.m_bodyHandle))
            {
                AppendShape(*hit.m_shape, *body, bounds, triangles);
            }
        }
        const int32_t count = static_cast<int32_t>(AZStd::min(triangles.size(), static_cast<size_t>(AZStd::numeric_limits<int32_t>::max())));
        for (int32_t i = 0; i < AZStd::min(count, capacity); ++i)
        {
            out[i] = { triangles[i].GetX(), triangles[i].GetY(), triangles[i].GetZ() };
        }
        return count;
    }
} // namespace OpenCryBridge::World
'''

FILES['OpenCryBridge/Code/Source/World/World.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

//! The parts of the host API that change the world or read its geometry. The first argument is the API context, unused here.
namespace OpenCryBridge::World
{
    OcbEntity CreateEntity(void*, const char* name, const OcbTransform* transform);
    int32_t DestroyEntity(void*, OcbEntity entity);
    int32_t SetParent(void*, OcbEntity entity, OcbEntity parent);
    void DrawLines(void*, const OcbVec3* points, int32_t count, float r, float g, float b, float a);
    int32_t CollectTriangles(void*, OcbVec3 min, OcbVec3 max, OcbVec3* out, int32_t capacity);
} // namespace OpenCryBridge::World
'''

FILES['OpenCryBridge/Code/opencrybridge_api_files.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(FILES
    Include/OpenCryBridge/BridgeAbi.h
    Include/OpenCryBridge/OpenCryBridgeBus.h
    Include/OpenCryBridge/OpenCryBridgeTypeIds.h
    Include/OpenHeaders/Detect.h
    Include/OpenHeaders/OpenHeaders.h
    Include/OpenHeaders/Posix.h
    Include/OpenHeaders/StandardC.h
    Include/OpenHeaders/WindowsApi.h
)
'''

FILES['OpenCryBridge/Code/opencrybridge_files.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(FILES
    Source/Clients/CSharpScriptComponent.cpp
    Source/Clients/CSharpScriptComponent.h
    Source/Clients/Module.cpp
    Source/Clients/SystemComponent.cpp
    Source/Clients/SystemComponent.h
    Source/Cry/CryServices.cpp
    Source/Cry/CryServices.h
    Source/Host/DotNetHost.cpp
    Source/Host/DotNetHost.h
    Source/World/World.cpp
    Source/World/World.h
    Source/OpenHeaders/OpenHeaders.c
    Source/OpenHeaders/Catalog.inl
)

# These include system headers that must not be merged with other sources.
set(SKIP_UNITY_BUILD_INCLUSION_FILES
    Source/Host/DotNetHost.cpp
    Source/Cry/CryServices.cpp
    Source/OpenHeaders/OpenHeaders.c
)
'''

FILES['OpenCryBridge/Headers/catalog.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
#
# requested | real header | license | vcpkg port | Debian/Ubuntu package | note
#
# "real header" is empty when it equals the requested name, and "-" when no such C or C++ header
# exists. Sections set the kind:
#   std     ISO C, always available             posix   POSIX or Unix system header
#   win     Windows SDK                         open    open-source library, permissive or weak copyleft
#   gpl     open source, GPL or AGPL: linking it changes the terms of a game that ships it
#   vendor  closed or registration-only SDK: detected if you already have it, never fetched
#   none    a program, protocol or non-C project: the note says how to reach it instead

[std]
assert.h
complex.h
ctype.h
errno.h
fenv.h
float.h
inttypes.h
iso646.h
limits.h
locale.h
math.h
setjmp.h
signal.h
stdalign.h
stdarg.h
stdatomic.h
stdbool.h
stddef.h
stdint.h
stdio.h
stdlib.h
stdnoreturn.h
string.h
tgmath.h
threads.h
time.h
uchar.h
wchar.h
wctype.h

[posix]
aio.h
alloca.h
argp.h
arpa/inet.h
cpio.h
dirent.h
dlfcn.h
fcntl.h
fmtmsg.h
fnmatch.h
ftw.h
getopt.h
glob.h
grp.h
iconv.h
langinfo.h
libgen.h
malloc.h
memory.h
monetary.h
mqueue.h
ndbm.h | | GPL-3.0 | | libgdbm-compat-dev | provided on Linux by GDBM
net/if.h
netdb.h
netinet/in.h
netinet/tcp.h
nl_types.h
poll.h
pthread.h
pwd.h
regex.h
sched.h
search.h
semaphore.h
spawn.h
strings.h
stropts.h | | | | | removed from glibc 2.30 and later
sys/ipc.h
sys/mman.h
sys/msg.h
sys/resource.h
sys/select.h
sys/sem.h
sys/shm.h
sys/socket.h
sys/stat.h
sys/statvfs.h
sys/time.h
sys/times.h
sys/types.h
sys/uio.h
sys/un.h
sys/utsname.h
sys/wait.h
syslog.h
tar.h
termios.h
trace.h | | | | | POSIX tracing, not implemented by Linux
ulimit.h
unistd.h
utime.h
utmpx.h
wordexp.h
tcp/ip.h | netinet/ip.h | | | | IP header; TCP is netinet/tcp.h

[win]
windows.h
windef.h
winbase.h
winuser.h
wingdi.h
winsock2.h
ws2tcpip.h
shlobj.h
shellapi.h
commdlg.h
mmsystem.h
rpc.h
zmouse.h
xinput.h
dsound.h
audioclient.h
d3d9.h
d3d11.h
dxgi.h
dos.h | | | | | DOS and old Windows compilers only

[open]
# Data formats
yaml.h | | MIT | libyaml | libyaml-dev
expat.h | | MIT | expat | libexpat1-dev
libxml/xml.h | libxml/parser.h | MIT | libxml2 | libxml2-dev
cbor.h | | MIT | libcbor | libcbor-dev
msgpack.h | | BSL-1.0 | msgpack-c | libmsgpack-dev
protobuf-c.h | protobuf-c/protobuf-c.h | BSD-2-Clause | protobuf-c | libprotobuf-c-dev
avro.h | | Apache-2.0 | avro-c | libavro-dev
bson.h | bson/bson.h | Apache-2.0 | libbson | libbson-dev
json-c/json.h | | MIT | json-c | libjson-c-dev
sqlite3.h | | blessing | sqlite3 | libsqlite3-dev
# Text
unicode/utypes.h | | Unicode-3.0 | icu | libicu-dev
pcre.h | pcre2.h | BSD-3-Clause | pcre2 | libpcre2-dev | PCRE2 replaces the retired PCRE
uuid/uuid.h | | BSD-3-Clause | libuuid | uuid-dev
harfbuzz/hb.h | hb.h | MIT | harfbuzz | libharfbuzz-dev
freetype/ft2build.h | ft2build.h | FTL | freetype | libfreetype-dev
# Audio
opus.h | opus/opus.h | BSD-3-Clause | opus | libopus-dev
vorbis/codec.h | | BSD-3-Clause | libvorbis | libvorbis-dev
flac.h | FLAC/all.h | BSD-3-Clause | libflac | libflac-dev
mpg123.h | | LGPL-2.1 | mpg123 | libmpg123-dev
alsa/asoundlib.h | | LGPL-2.1 | alsa | libasound2-dev
pulse/simple.h | | LGPL-2.1 | | libpulse-dev
al.h | AL/al.h | LGPL-2.0 | openal-soft | libopenal-dev
alc.h | AL/alc.h | LGPL-2.0 | openal-soft | libopenal-dev
opensl/sl.h | SLES/OpenSLES.h | Khronos | | | part of the Android NDK
sndfile.h | | LGPL-2.1 | libsndfile | libsndfile1-dev
samplerate.h | | BSD-2-Clause | libsamplerate | libsamplerate0-dev
soundtouch/SoundTouch.h | | LGPL-2.1 | soundtouch | libsoundtouch-dev
ladspa.h | | LGPL-2.1 | | ladspa-sdk
lv2/lv2plug.in/ns/lv2core/lv2.h | lv2/core/lv2.h | ISC | lv2 | lv2-dev
jack/jack.h | | LGPL-2.1 | jack2 | libjack-jackd2-dev
portaudio.h | | MIT | portaudio | portaudio19-dev
gsm.h | gsm/gsm.h | ISC | libgsm | libgsm1-dev
speex/speex.h | | BSD-3-Clause | speex | libspeex-dev
codec2.h | codec2/codec2.h | LGPL-2.1 | | libcodec2-dev
# Video and images
avcodec.h | libavcodec/avcodec.h | LGPL-2.1 | ffmpeg | libavcodec-dev | some build options make it GPL
avformat.h | libavformat/avformat.h | LGPL-2.1 | ffmpeg | libavformat-dev | some build options make it GPL
swscale.h | libswscale/swscale.h | LGPL-2.1 | ffmpeg | libswscale-dev | some build options make it GPL
stb_image.h | | MIT | stb | libstb-dev
stb_image_write.h | | MIT | stb | libstb-dev
png.h | | libpng-2.0 | libpng | libpng-dev
jpeglib.h | | IJG | libjpeg-turbo | libjpeg-dev
tiff.h | | libtiff | tiff | libtiff-dev
leptonica/allheaders.h | | BSD-2-Clause | leptonica | libleptonica-dev
tesseract/capi.h | | Apache-2.0 | tesseract | libtesseract-dev
libraw/libraw.h | | LGPL-2.1 | libraw | libraw-dev
libvips/header.h | vips/vips.h | LGPL-2.1 | libvips | libvips-dev
gd.h | | GD | libgd | libgd-dev
cairo.h | cairo/cairo.h | LGPL-2.1 | cairo | libcairo2-dev
cairo-pdf.h | cairo/cairo-pdf.h | LGPL-2.1 | cairo | libcairo2-dev
ImageMagick/magick.h | MagickWand/MagickWand.h | ImageMagick | imagemagick | libmagickwand-dev
opencv2/core.h | opencv2/core.hpp | Apache-2.0 | opencv4 | libopencv-dev
opencv2/imgproc.h | opencv2/imgproc.hpp | Apache-2.0 | opencv4 | libopencv-dev
opencv2/highgui.h | opencv2/highgui.hpp | Apache-2.0 | opencv4 | libopencv-dev
podofo.h | podofo/podofo.h | LGPL-2.0 | podofo | libpodofo-dev
cups/cups.h | | Apache-2.0 | | libcups2-dev
# Graphics, windows, interface
GL/gl.h | | MIT | opengl | libgl-dev
opengl/gl.h | GL/gl.h | MIT | opengl | libgl-dev
GL/glu.h | | SGI-B-2.0 | glu | libglu1-mesa-dev
GL/glext.h | | MIT | opengl-registry | libgl-dev
vulkan/vulkan.h | | Apache-2.0 | vulkan-headers | libvulkan-dev
opencl.h | CL/cl.h | Apache-2.0 | opencl | opencl-headers
opencl/cl.h | CL/cl.h | Apache-2.0 | opencl | opencl-headers
X11/Xlib.h | | MIT | libx11 | libx11-dev
glib.h | | LGPL-2.1 | glib | libglib2.0-dev
gtk/gtk.h | | LGPL-2.1 | gtk | libgtk-4-dev
SDL2/SDL.h | | Zlib | sdl2 | libsdl2-dev
GLFW/glfw3.h | | Zlib | glfw3 | libglfw3-dev
imgui.h | | MIT | imgui | libimgui-dev | O3DE has an ImGui Gem
imgui_impl_win32.h | | MIT | imgui | libimgui-dev
imgui_impl_opengl3.h | | MIT | imgui | libimgui-dev
nuklear.h | | MIT | nuklear |
# Physics, robotics, assets
box2d/box2d.h | | MIT | box2d | libbox2d-dev
bullet/btBulletCollisionCommon.h | btBulletCollisionCommon.h | Zlib | bullet3 | libbullet-dev
bullet/btBulletDynamicsCommon.h | btBulletDynamicsCommon.h | Zlib | bullet3 | libbullet-dev
ode/ode.h | | BSD-3-Clause | ode | libode-dev
chipmunk/chipmunk.h | | MIT | chipmunk | chipmunk-dev
mujoco/mjdata.h | | Apache-2.0 | mujoco |
gazebo/gazebo.h | gz/sim/Server.hh | Apache-2.0 | | | Gazebo Classic is retired; O3DE has ROS 2 Gems
ros/ros.h | rclcpp/rclcpp.hpp | Apache-2.0 | | | ROS 2 replaces ROS 1; O3DE has a ROS 2 Gem
ompl/base/StateSpace.h | | BSD-3-Clause | ompl | libompl-dev
assimp/Importer.h | assimp/Importer.hpp | BSD-3-Clause | assimp | libassimp-dev
assimp/scene.h | | BSD-3-Clause | assimp | libassimp-dev
assimp/assimp.h | assimp/cimport.h | BSD-3-Clause | assimp | libassimp-dev
lib3mf.h | | BSD-2-Clause | lib3mf | lib3mf-dev
physfs.h | | Zlib | physfs | libphysfs-dev
physicsfs.h | physfs.h | Zlib | physfs | libphysfs-dev | same library as physfs.h
# Scripting
lua.h | | MIT | lua | liblua5.4-dev | O3DE already embeds Lua
lualib.h | | MIT | lua | liblua5.4-dev
lauxlib.h | | MIT | lua | liblua5.4-dev
python.h | Python.h | PSF-2.0 | python3 | python3-dev | O3DE already embeds Python
mono/metadata/assembly.h | | MIT | | libmono-2.0-dev | this Gem hosts modern .NET instead
# Compression, network, security
zlib.h | | Zlib | zlib | zlib1g-dev
miniz.h | | MIT | miniz | libminiz-dev
archive.h | | BSD-2-Clause | libarchive | libarchive-dev
curl/curl.h | | curl | curl | libcurl4-openssl-dev
openssl/ssl.h | | Apache-2.0 | openssl | libssl-dev
net/enet.h | enet/enet.h | MIT | enet | libenet-dev
secp256k1.h | | MIT | secp256k1 | libsecp256k1-dev
ed25519.h | sodium.h | ISC | libsodium | libsodium-dev | libsodium provides Ed25519
sofia-sip/sip.h | | LGPL-2.1 | | libsofia-sip-ua-dev
bitcoin/block.h | | MIT | | | Bitcoin Core source tree, not an installed library
# Maps, science, medicine
gdal.h | | MIT | gdal | libgdal-dev
ogr_api.h | | MIT | gdal | libgdal-dev
proj_api.h | proj.h | MIT | proj | libproj-dev | proj_api.h was removed in PROJ 8
geos_c.h | | LGPL-2.1 | geos | libgeos-dev
liblas/capi/liblas.h | | BSD-3-Clause | liblas | liblas-c-dev | PDAL is the maintained successor
shapefil.h | | MIT | shapelib | libshp-dev
mapserver.h | mapserver/mapserver.h | MIT | | libmapserver-dev
sosi.h | | MIT | | | FYBA
dcmtk/dcmdata/dctk.h | | BSD-3-Clause | dcmtk | libdcmtk-dev
itkImage.h | | Apache-2.0 | itk | libinsighttoolkit5-dev
vtk.h | vtkVersion.h | BSD-3-Clause | vtk | libvtk9-dev
openslide.h | openslide/openslide.h | LGPL-2.1 | openslide | libopenslide-dev
htslib/sam.h | | MIT | htslib | libhts-dev | also reads BAM
bam.h | htslib/sam.h | MIT | htslib | libhts-dev
vcf.h | htslib/vcf.h | MIT | htslib | libhts-dev
fasta.h | htslib/faidx.h | MIT | htslib | libhts-dev
gromacs/trajectory.h | gromacs/trajectory/trajectoryframe.h | LGPL-2.1 | | libgromacs-dev
SoapySDR/Device.h | | BSL-1.0 | | libsoapysdr-dev
# Machine learning and quantum
tensorflow/c/c_api.h | | Apache-2.0 | |
onnxruntime_c_api.h | | MIT | onnxruntime | libonnxruntime-dev
tvm/runtime/c_runtime_api.h | | Apache-2.0 | |
libtorch/torch.h | torch/torch.h | BSD-3-Clause | libtorch | libtorch-dev
mxnet/c_api.h | | Apache-2.0 | | | the project is retired
QuEST.h | quest.h | MIT | |
# Embedded and industrial
freertos/FreeRTOS.h | FreeRTOS.h | MIT | |
freertos/task.h | task.h | MIT | |
freertos/queue.h | queue.h | MIT | |
freertos/semphr.h | semphr.h | MIT | |
rtems.h | | BSD-2-Clause | |
zephyr/kernel.h | | Apache-2.0 | |
contiki.h | | BSD-3-Clause | |
ucos_ii.h | | Apache-2.0 | |
xenomai/rtdm.h | rtdm/rtdm.h | LGPL-2.1 | | libxenomai-dev
dnp3.h | opendnp3/DNP3Manager.h | Apache-2.0 | | | archived upstream
mbmaster.h | modbus/modbus.h | LGPL-2.1 | libmodbus | libmodbus-dev | libmodbus covers the master role
mb_slave.h | modbus/modbus.h | LGPL-2.1 | libmodbus | libmodbus-dev | libmodbus covers the slave role
modbus_solar.h | modbus/modbus.h | LGPL-2.1 | libmodbus | libmodbus-dev | SunSpec registers over Modbus
opcua.h | open62541/server.h | MPL-2.0 | open62541 | libopen62541-dev
csp/csp.h | | MIT | |
libsgp4/sgp4.h | SGP4.h | Apache-2.0 | |
energyplus/api.h | EnergyPlus/api/runtime.h | BSD-3-Clause | |
# Systems
fuse.h | fuse3/fuse.h | LGPL-2.1 | libfuse | libfuse3-dev
libvirt/libvirt.h | | LGPL-2.1 | libvirt | libvirt-dev
xen/xen.h | | MIT | | libxen-dev
libsolv/solver.h | solv/solver.h | BSD-3-Clause | | libsolv-dev
ostree.h | ostree-1/ostree.h | LGPL-2.0 | | libostree-dev
snapd-glib.h | snapd-glib/snapd-glib.h | LGPL-2.0 | | libsnapd-glib-dev
flatpak.h | flatpak/flatpak.h | LGPL-2.1 | | libflatpak-dev
libpaper.h | paper.h | LGPL-2.1 | | libpaper-dev
# Consoles, from community toolchains
ogc/gx.h | | Zlib | | | devkitPro libogc: GameCube and Wii
nds.h | | Zlib | | | devkitPro libnds: Nintendo DS
3ds.h | | Zlib | | | devkitPro libctru: Nintendo 3DS
switch.h | | ISC | | | devkitPro libnx: Nintendo Switch homebrew
libdragon.h | | Unlicense | | | Nintendo 64
ps2sdk.h | kernel.h | AFL-2.0 | | | ps2dev: PlayStation 2
z88dk.h | | Clarified Artistic | | | Z80 machines
nova/nova.h | libnova/libnova.h | LGPL-2.0 | | libnova-dev
freeswitch.h | switch.h | MPL-1.1 | | | MPL
zfs.h | libzfs.h | CDDL-1.0 | | libzfslinux-dev | CDDL
immintrin.h | | | | | compiler intrinsics, x86 only

[gpl]
ao/ao.h | | GPL-2.0 | | libao-dev
rubberband/RubberBandStretcher.h | | GPL-2.0 | rubberband | librubberband-dev
gnuradio/fft/fft.h | | GPL-3.0 | | gnuradio-dev
gnss-sdr.h | - | GPL-3.0 | | gnss-sdr | a program; it streams results over UDP
gpredict.h | - | GPL-2.0 | | gpredict | a program; it has a TCP control port
pHash.h | | GPL-3.0 | | libphash0-dev
ch.h | | GPL-3.0 | | | ChibiOS/RT
rtai.h | | GPL-2.0 | |
libiec61850.h | iec61850_client.h | GPL-3.0 | |
lib60870.h | cs104_connection.h | GPL-3.0 | |
ethercat.h | | GPL-2.0 | | | SOEM
profinet.h | pnet_api.h | GPL-3.0 | | | p-net
gbdk.h | gb/gb.h | GPL-2.0 | | | GBDK-2020, with a linking exception
qemu/qemu-common.h | qemu-plugin.h | GPL-2.0 | | | QEMU has no library; its plugin header is public
ntfs-3g/ntfs.h | ntfs-3g/volume.h | GPL-2.0 | | ntfs-3g-dev
ext2fs/ext2fs.h | | GPL-2.0 | | libext2fs-dev
asterisk.h | | GPL-2.0 | | asterisk-dev
ortp/ortp.h | | AGPL-3.0 | | libortp-dev
poppler.h | poppler/cpp/poppler-document.h | GPL-2.0 | poppler | libpoppler-cpp-dev
mupdf/fitz.h | | AGPL-3.0 | libmupdf | libmupdf-dev
rpm/rpmlib.h | | GPL-2.0 | | librpm-dev
dpkg/dpkg.h | | GPL-2.0 | | libdpkg-dev
dcraw.h | libraw/libraw.h | GPL-2.0 | libraw | libraw-dev | dcraw is one C file; LibRaw is its library form
openscad.h | - | GPL-2.0 | | openscad | a program: call it and import the STL or 3MF result

[vendor]
FMOD/fmod.h | fmod.h | proprietary | | | O3DE has a MiniAudio Gem as an open choice
cuda_runtime.h | | proprietary | | | OpenCL and Vulkan compute are open
vxworks.h | vxWorks.h | proprietary | |
vmware.h | - | proprietary | | | open-vm-tools covers the guest side
psxsdk.h | - | mixed | | | use PSn00bSDK (MPL-2.0)
libultra.h | ultra64.h | proprietary | | | use libdragon

[none]
hstl.h | - | | | | STL files: import through Assimp
gcode.h | - | | | | a text format, one command per line
sdlang.h | - | | | | a text format
ilbc.h | - | BSD-3-Clause | | | part of the WebRTC source tree
vbox.h | - | GPL-3.0 | | | VirtualBox offers a web service and COM interface
darknet.h | - | public domain | | | source tree only; ONNX Runtime is packaged
satnogs.h | - | AGPL-3.0 | | | REST API
libgreenstar.h | - | | | | no public project found
sunspec.h | - | | | | register maps read over Modbus
openadr.h | - | | | | XML or JSON over HTTPS
plc.h | - | | | | IEC 61131-3: use Modbus or OPC UA
scada.h | - | | | | a kind of system: use OPC UA, Modbus or DNP3
projectq.h | - | Apache-2.0 | | | a Python package
cirq.h | - | Apache-2.0 | | | a Python package
qiskit/qasm.h | - | Apache-2.0 | | | OpenQASM is a text format
qsharp.h | - | MIT | | | a language with a Python package
monero/crypto.h | - | BSD-3-Clause | | | JSON-RPC to a wallet daemon
web3.h | - | | | | JSON-RPC to an Ethereum node
solana.h | - | Apache-2.0 | | | JSON-RPC to a node
ripple/ledger.h | - | ISC | | | JSON-RPC or WebSocket to rippled
hyperledger/fabric.h | - | Apache-2.0 | | | gRPC gateway
BlockEmulator.h | - | | | | a research program in Go
GeoChain.h | - | | | | no public C interface found
NeuChain.h | - | | | | a research program
OpenSimulator.h | - | BSD-3-Clause | | | C# server: use the libremetaverse NuGet package
Aurora-Sim.h | - | BSD-3-Clause | | | C# OpenSimulator fork
Halcyon.h | - | BSD-3-Clause | | | C# OpenSimulator fork
libopenmetaverse.h | - | BSD-3-Clause | | | C#: reference it from a script project
libremetaverse.h | - | BSD-3-Clause | | | C#: NuGet package LibreMetaverse
VOS.h | - | | | | no public C interface found
PyOGP.h | - | Apache-2.0 | | | a Python package
Corrade.h | - | | | | HTTP and MQTT interface; the C++ library of this name is unrelated
XMPP.h | strophe.h | MIT | | libstrophe-dev | libstrophe is a C client for XMPP
Subway.h | - | GPL-3.0 | | | a chat program: speak XMPP or IRC to it
Empathy.h | - | GPL-2.0 | | | a chat program: speak XMPP or IRC to it
Instantbird.h | - | MPL-2.0 | | | a chat program: speak XMPP or IRC to it
Matrioshka.h | - | | | | no public C interface found
irc.h | libircclient.h | LGPL-3.0 | | libircclient-dev | a line-based text protocol
bbs.h | - | | | | Telnet or SSH with ANSI text
tor.h | - | BSD-3-Clause | | tor | SOCKS5 on 9050 and a control port on 9051
Tor/Browser.h | - | MPL-2.0 | | | a program
i2p.h | - | BSD-3-Clause | | i2pd | SAM bridge on port 7656
Freenet.h | - | | | | FCP on port 9481
ZeroNet.h | - | GPL-3.0 | | | WebSocket on port 43110
GNUnet.h | gnunet/gnunet_util_lib.h | AGPL-3.0 | | libgnunet-dev
Tribler.h | - | GPL-3.0 | | | local REST API
Riffle.h | - | | | | a research design
Ahmia.h | - | | | | a web search site
OnionScan.h | - | | | | a command-line program
TorBot.h | - | GPL-3.0 | | | a command-line program
MISP.h | - | AGPL-3.0 | | | REST API
yacy.h | - | GPL-2.0 | | | HTTP API on port 8090
Spectre.h | - | | | | several unrelated projects use this name
Phantom.h | - | | | | several unrelated projects use this name
Coral.h | - | | | | several unrelated projects use this name
IPFS.h | - | MIT | | | Kubo HTTP API on port 5001
LBRY.h | - | MIT | | | JSON-RPC on port 5279
openclaw.h | - | | | | no C interface; use its own network interface
protocol.h | - | | | | not one specific header
'''

FILES['OpenCryBridge/LICENSE.txt'] = '''
OpenCryBridge is available under either of these licenses, at your choice:

  * Apache License, Version 2.0   https://www.apache.org/licenses/LICENSE-2.0
  * MIT License                   (text below)

This matches Open 3D Engine. SPDX-License-Identifier: Apache-2.0 OR MIT

Scripts/import_sbox.py downloads s&box sources, Copyright (c) 2025 Facepunch Studios Ltd, which are
MIT-licensed, and stores their license beside them in External/sbox. They are not part of this
repository. If you distribute a build that contains them, include External/sbox/LICENSE.md and the
notices in External/sbox/thirdpartylegalnotices.

----------------------------------------------------------------------------------------------------
MIT License

Copyright (c) 2026 OpenCryBridge contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/Abi.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Mirror of Code/Include/OpenCryBridge/BridgeAbi.h. Field order and types must match exactly.
using System.Numerics;
using System.Runtime.InteropServices;

namespace OpenCry;

[StructLayout(LayoutKind.Sequential)]
public struct NativeTransform
{
    public Vector3 Position;
    public Quaternion Rotation;
    public float Scale;
}

[StructLayout(LayoutKind.Sequential)]
internal struct NativeRayHit
{
    public ulong Entity;
    public Vector3 Position;
    public Vector3 Normal;
    public float Distance;
}

/// <summary>Size in pixels and cursor position from 0 to 1.</summary>
[StructLayout(LayoutKind.Sequential)]
public struct ScreenInfo
{
    public int Width, Height;
    public float CursorX, CursorY;
}

[StructLayout(LayoutKind.Sequential)]
internal unsafe struct HostApi
{
    public const uint CurrentVersion = 3;

    public uint Version;
    public uint Size;
    public void* Context;

    public delegate* unmanaged<void*, int, byte*, void> Log;
    public delegate* unmanaged<void*, byte*, int> ExecuteCommand;
    public delegate* unmanaged<void*, byte*, byte*, int, int> GetCVar;

    public delegate* unmanaged<void*, ulong, int> EntityExists;
    public delegate* unmanaged<void*, ulong, byte*, int, int> EntityName;
    public delegate* unmanaged<void*, byte*, ulong> EntityFind;
    public delegate* unmanaged<void*, ulong, ulong> EntityParent;

    public delegate* unmanaged<void*, ulong*, NativeTransform*, int, int> GetTransforms;
    public delegate* unmanaged<void*, ulong*, NativeTransform*, int, int> SetTransforms;

    public delegate* unmanaged<void*, Vector3, Vector3, float, ulong, NativeRayHit*, int> Raycast;
    public delegate* unmanaged<void*, ulong, Vector3*, int> GetVelocity;
    public delegate* unmanaged<void*, ulong, Vector3, int> SetVelocity;
    public delegate* unmanaged<void*, ulong, Vector3, int> ApplyImpulse;

    public delegate* unmanaged<void*, byte*, float> GetInput;

    public delegate* unmanaged<void*, byte*, NativeTransform*, ulong> EntityCreate;
    public delegate* unmanaged<void*, ulong, int> EntityDestroy;
    public delegate* unmanaged<void*, ulong, ulong, int> EntitySetParent;

    public delegate* unmanaged<void*, Vector3*, int, float, float, float, float, void> DrawLines;
    public delegate* unmanaged<void*, Vector3, Vector3, Vector3*, int, int> CollectTriangles;

    public delegate* unmanaged<void*, byte*, byte*, int> RegisterCommand;

    public delegate* unmanaged<void*, ScreenInfo*, int> GetScreen;
    public delegate* unmanaged<void*, byte*, int, int, int> ShowOverlay;
    public delegate* unmanaged<void*, int, void> CaptureInput;
}

[StructLayout(LayoutKind.Sequential)]
internal unsafe struct ManagedApi
{
    public uint Version;
    public uint Size;

    public delegate* unmanaged<byte*, int> LoadScripts;
    public delegate* unmanaged<ulong, byte*, byte*, ulong> Create;
    public delegate* unmanaged<ulong, void> Destroy;
    public delegate* unmanaged<ulong, int, int> SetEnabled;
    public delegate* unmanaged<ulong, byte*, byte*, int> SetProperty;
    public delegate* unmanaged<ulong, byte*, byte*, int, int> GetProperty;
    public delegate* unmanaged<byte*, int, int> DescribeTypes;
    public delegate* unmanaged<double, float, void> Tick;
    public delegate* unmanaged<float, void> FixedTick;
    public delegate* unmanaged<void> Shutdown;

    public delegate* unmanaged<byte*, int> RunCommand;
    public delegate* unmanaged<byte*, float, void> InputEvent;
    public delegate* unmanaged<byte*, void> TextInput;
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/Behaviour.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
namespace OpenCry;

/// <summary>Makes a field or property editable in the O3DE Inspector.</summary>
[AttributeUsage(AttributeTargets.Field | AttributeTargets.Property)]
public sealed class ExposedAttribute : Attribute;

/// <summary>Base class for C# scripts attached to an O3DE entity.</summary>
public abstract class Behaviour
{
    internal ulong InstanceId;
    internal bool Started;
    internal bool Active;
    internal bool WantsEnabled = true;
    internal bool Faulted;

    public Entity Entity { get; internal set; }

    /// <summary>False after the script or its entity was destroyed.</summary>
    public bool IsAlive => InstanceId != 0;

    /// <summary>Can be set like any other property in the Inspector, so a script can start switched off.</summary>
    [Exposed]
    public bool Enabled
    {
        get => WantsEnabled;
        set
        {
            WantsEnabled = value;
            ScriptRuntime.SetEnabled(InstanceId, value);
        }
    }

    // For engine-side base classes, so a script that forgets base.OnEnabled() still works.
    // After a reload both run on the new instance, the second one first.
    internal virtual void EnabledByHost() { }
    internal virtual void DisabledByHost() { }

    /// <summary>Runs once, right after properties are set.</summary>
    protected internal virtual void OnAwake() { }
    protected internal virtual void OnEnabled() { }
    /// <summary>Runs once, before the first update.</summary>
    protected internal virtual void OnStart() { }
    protected internal virtual void OnUpdate() { }
    /// <summary>Runs once per physics step.</summary>
    protected internal virtual void OnFixedUpdate() { }
    protected internal virtual void OnDisabled() { }
    protected internal virtual void OnDestroy() { }
    /// <summary>Runs on the new instance after a code change was applied.</summary>
    protected internal virtual void OnReloaded() { }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/Bridge.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Runtime.InteropServices;
using System.Runtime.Loader;
using System.Text;

namespace OpenCry;

/// <summary>Entry points called by the native host. No exception may leave this class.</summary>
internal static unsafe class Bridge
{
    [UnmanagedCallersOnly]
    public static int Initialize(HostApi* host, ManagedApi* managed)
    {
        if (host->Version != HostApi.CurrentVersion || host->Size != sizeof(HostApi) || managed->Size != sizeof(ManagedApi))
            return 0;

        Engine.Attach(*host);
        // Companion assemblies such as OpenCry.Sandbox sit beside this one but are not in its deps.json.
        var context = AssemblyLoadContext.GetLoadContext(typeof(Bridge).Assembly)!;
        context.Resolving -= ResolveBeside;
        context.Resolving += ResolveBeside;

        managed->Version = HostApi.CurrentVersion;
        managed->LoadScripts = &LoadScripts;
        managed->Create = &Create;
        managed->Destroy = &Destroy;
        managed->SetEnabled = &SetEnabled;
        managed->SetProperty = &SetProperty;
        managed->GetProperty = &GetProperty;
        managed->DescribeTypes = &DescribeTypes;
        managed->Tick = &Tick;
        managed->FixedTick = &FixedTick;
        managed->Shutdown = &Shutdown;
        managed->RunCommand = &RunCommand;
        managed->InputEvent = &InputEvent;
        managed->TextInput = &TextInput;
        return 1;
    }

    private static System.Reflection.Assembly? ResolveBeside(AssemblyLoadContext context, System.Reflection.AssemblyName name)
    {
        var path = Path.Combine(ScriptRuntime.RuntimeDirectory, name.Name + ".dll");
        return File.Exists(path) ? context.LoadFromAssemblyPath(path) : null;
    }

    [UnmanagedCallersOnly]
    private static int LoadScripts(byte* path) => Guard(() => ScriptRuntime.Load(Utf8(path)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static ulong Create(ulong entity, byte* type, byte* json) =>
        Guard(() => ScriptRuntime.Create(new Entity(entity), Utf8(type), json == null ? null : Utf8(json)));

    [UnmanagedCallersOnly]
    private static void Destroy(ulong id) => Guard(() => { ScriptRuntime.Destroy(id); return 0; });

    [UnmanagedCallersOnly]
    private static int SetEnabled(ulong id, int enabled) => Guard(() => ScriptRuntime.SetEnabled(id, enabled != 0) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static int SetProperty(ulong id, byte* name, byte* value) =>
        Guard(() => ScriptRuntime.SetProperty(id, Utf8(name), Utf8(value)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static int GetProperty(ulong id, byte* name, byte* buffer, int capacity) =>
        Guard(() => CopyOut(ScriptRuntime.GetProperty(id, Utf8(name)), buffer, capacity), -1);

    [UnmanagedCallersOnly]
    private static int DescribeTypes(byte* buffer, int capacity) =>
        Guard(() => CopyOut(ScriptRuntime.DescribeTypes(), buffer, capacity), -1);

    [UnmanagedCallersOnly]
    private static void Tick(double now, float delta) => Guard(() => { ScriptRuntime.Tick(now, delta); return 0; });

    [UnmanagedCallersOnly]
    private static void FixedTick(float delta) => Guard(() => { ScriptRuntime.FixedTick(delta); return 0; });

    [UnmanagedCallersOnly]
    private static void Shutdown() => Guard(() => { ScriptRuntime.Shutdown(); return 0; });

    [UnmanagedCallersOnly]
    private static int RunCommand(byte* line) => Guard(() => ConsoleCommands.Run(Utf8(line)) ? 1 : 0);

    [UnmanagedCallersOnly]
    private static void InputEvent(byte* channel, float value) => Guard(() => { Engine.RaiseInput(Utf8(channel), value); return 0; });

    [UnmanagedCallersOnly]
    private static void TextInput(byte* text) => Guard(() => { Engine.RaiseText(Utf8(text)); return 0; });

    private static string Utf8(byte* text) => Marshal.PtrToStringUTF8((nint)text) ?? "";

    private static int CopyOut(string? text, byte* buffer, int capacity)
    {
        if (text is null) return -1;
        var bytes = Encoding.UTF8.GetBytes(text);
        if (buffer != null && capacity > 0)
        {
            var count = Math.Min(bytes.Length, capacity - 1);
            bytes.AsSpan(0, count).CopyTo(new Span<byte>(buffer, count));
            buffer[count] = 0;
        }
        return bytes.Length;
    }

    private static T Guard<T>(Func<T> call, T failure = default!)
    {
        try { return call(); }
        catch (Exception e)
        {
            Log.Error(e.ToString());
            return failure;
        }
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/ConsoleCommands.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Text;

namespace OpenCry;

/// <summary>Adds a static method to the engine console, or a static property as a variable.</summary>
[AttributeUsage(AttributeTargets.Method | AttributeTargets.Property)]
public sealed class ConsoleCommandAttribute(string? name = null) : Attribute
{
    public string? Name { get; } = name;
    public string? Help { get; init; }
}

/// <summary>Commands of the current scripts. s&amp;box's ConCmd and ConVar attributes work as well.</summary>
internal static class ConsoleCommands
{
    private static readonly string[] Attributes = [nameof(ConsoleCommandAttribute), "ConCmdAttribute", "ConVarAttribute"];
    private static Dictionary<string, MemberInfo> _commands = new(StringComparer.OrdinalIgnoreCase);

    internal static void Load(IEnumerable<Type> types)
    {
        const BindingFlags Statics = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
        var found = new Dictionary<string, MemberInfo>(StringComparer.OrdinalIgnoreCase);
        foreach (var member in types.Where(t => !t.ContainsGenericParameters).SelectMany(t => t.GetMembers(Statics)))
        {
            if (member is not (MethodInfo or PropertyInfo)) continue;
            if (member.GetCustomAttributes().FirstOrDefault(a => Attributes.Contains(a.GetType().Name)) is not { } attribute) continue;
            var name = Text(attribute, "Name") is { Length: > 0 } given ? given : member.Name.ToLowerInvariant();
            if (!found.TryAdd(name, member)) { Log.Warning($"Two C# console commands are named '{name}'. The first one is used."); continue; }
            Engine.RegisterCommand(name, Text(attribute, "Help") ?? "");
        }
        _commands = found;
    }

    internal static void Clear() => _commands = new(StringComparer.OrdinalIgnoreCase);

    internal static bool Run(string line)
    {
        var words = Split(line);
        if (words.Count == 0 || !_commands.TryGetValue(words[0], out var member))
        {
            Log.Warning($"C# console command '{words.FirstOrDefault()}' no longer exists.");
            return false;
        }
        try
        {
            if (member is PropertyInfo property)
            {
                if (words.Count > 1) property.SetValue(null, PropertyText.Parse(property.PropertyType, words[1]));
                Log.Info($"{words[0]} = {PropertyText.Format(property.GetValue(null))}");
                return true;
            }
            var method = (MethodInfo)member;
            var parameters = method.GetParameters();
            var arguments = new object?[parameters.Length];
            for (var i = 0; i < parameters.Length; i++)
            {
                if (i + 1 < words.Count)
                {
                    // The last text parameter takes the rest of the line, so chat needs no quotes.
                    var last = i == parameters.Length - 1 && parameters[i].ParameterType == typeof(string);
                    arguments[i] = PropertyText.Parse(parameters[i].ParameterType, last ? string.Join(' ', words.Skip(i + 1)) : words[i + 1]);
                }
                else if (parameters[i].HasDefaultValue) arguments[i] = parameters[i].DefaultValue;
                else throw new ArgumentException($"usage: {words[0]} {string.Join(' ', parameters.Select(p => $"<{p.Name}>"))}");
            }
            method.Invoke(null, arguments);
            return true;
        }
        catch (Exception e)
        {
            Log.Error($"{words[0]}: {(e is TargetInvocationException { InnerException: { } inner } ? inner.ToString() : e.Message)}");
            return false;
        }
    }

    private static string? Text(Attribute attribute, string property) =>
        attribute.GetType().GetProperty(property)?.GetValue(attribute) as string;

    private static List<string> Split(string line)
    {
        var words = new List<string>();
        var word = new StringBuilder();
        bool quoted = false, any = false;
        foreach (var c in line)
        {
            if (c == '"') { quoted = !quoted; any = true; }
            else if (char.IsWhiteSpace(c) && !quoted) { if (any) words.Add(word.ToString()); word.Clear(); any = false; }
            else { word.Append(c); any = true; }
        }
        if (any) words.Add(word.ToString());
        return words;
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/Engine.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text;

namespace OpenCry;

/// <summary>Calls from C# into O3DE. Values here are in O3DE units: metres, Z up, Y forward.</summary>
public static unsafe class Engine
{
    private static HostApi _api;
    private static bool _attached;

    internal static void Attach(in HostApi api) { _api = api; _attached = true; }
    internal static void Detach() { _attached = false; InputChanged = null; TextEntered = null; }

    private static ref readonly HostApi Api
    {
        get
        {
            if (!_attached) throw new InvalidOperationException("The engine is not attached.");
            return ref _api;
        }
    }

    internal static void WriteLog(int level, string message)
    {
        if (!_attached) { Console.Error.WriteLine(message); return; }
        fixed (byte* text = Encode(message)) _api.Log(_api.Context, level, text);
    }

    /// <summary>Runs a console command through the engine console.</summary>
    public static bool Execute(string command)
    {
        fixed (byte* text = Encode(command)) return Api.ExecuteCommand(_api.Context, text) != 0;
    }

    public static string? GetCVar(string name)
    {
        fixed (byte* text = Encode(name))
        {
            var pinned = text;
            return ReadString((buffer, capacity) => _api.GetCVar(_api.Context, pinned, buffer, capacity));
        }
    }

    internal static bool Exists(ulong id) => _attached && _api.EntityExists(_api.Context, id) != 0;
    internal static string? Name(ulong id) => ReadString((buffer, capacity) => Api.EntityName(_api.Context, id, buffer, capacity));
    internal static ulong Parent(ulong id) => Api.EntityParent(_api.Context, id);
    internal static ulong Find(string name)
    {
        fixed (byte* text = Encode(name)) return Api.EntityFind(_api.Context, text);
    }

    /// <summary>Reads many world transforms in one call. Returns how many entities had one.</summary>
    public static int GetTransforms(ReadOnlySpan<Entity> entities, Span<NativeTransform> results)
    {
        if (results.Length < entities.Length) throw new ArgumentException("Too small.", nameof(results));
        fixed (Entity* ids = entities)
        fixed (NativeTransform* output = results)
            return Api.GetTransforms(_api.Context, (ulong*)ids, output, entities.Length);
    }

    /// <summary>Writes many world transforms in one call. Returns how many were applied.</summary>
    public static int SetTransforms(ReadOnlySpan<Entity> entities, ReadOnlySpan<NativeTransform> values)
    {
        if (values.Length < entities.Length) throw new ArgumentException("Too small.", nameof(values));
        fixed (Entity* ids = entities)
        fixed (NativeTransform* input = values)
            return Api.SetTransforms(_api.Context, (ulong*)ids, input, entities.Length);
    }

    /// <summary>Casts a ray through the default physics scene. Returns null when nothing is hit.</summary>
    public static RayHit? Raycast(Vector3 start, Vector3 direction, float distance, Entity ignore = default)
    {
        if (direction == Vector3.Zero || distance <= 0) return null;
        NativeRayHit hit;
        return Api.Raycast(_api.Context, start, Vector3.Normalize(direction), distance, ignore.Id, &hit) != 0
            ? new RayHit(new Entity(hit.Entity), hit.Position, hit.Normal, hit.Distance)
            : null;
    }

    internal static Vector3 GetVelocity(ulong id)
    {
        Vector3 value;
        return Api.GetVelocity(_api.Context, id, &value) != 0 ? value : Vector3.Zero;
    }

    internal static bool SetVelocity(ulong id, Vector3 value) => Api.SetVelocity(_api.Context, id, value) != 0;
    internal static bool ApplyImpulse(ulong id, Vector3 value) => Api.ApplyImpulse(_api.Context, id, value) != 0;

    /// <summary>Value of an O3DE input channel, for example "keyboard_key_alphanumeric_W". Zero while a panel has it.</summary>
    public static float GetInput(string channel)
    {
        fixed (byte* text = Encode(channel)) return Api.GetInput(_api.Context, text);
    }

    /// <summary>Input channel changes, in order. The value is 0 on release.</summary>
    public static event Action<string, float>? InputChanged;
    /// <summary>Typed text, after the keyboard layout and dead keys.</summary>
    public static event Action<string>? TextEntered;
    internal static void RaiseInput(string channel, float value) => InputChanged?.Invoke(channel, value);
    internal static void RaiseText(string text) => TextEntered?.Invoke(text);

    /// <summary>Creates an entity with a transform. The result is not valid when no game is running.</summary>
    public static Entity CreateEntity(string name, in NativeTransform transform)
    {
        fixed (byte* text = Encode(name))
        fixed (NativeTransform* value = &transform)
            return new Entity(Api.EntityCreate(_api.Context, text, value));
    }

    internal static bool Destroy(ulong id) => Api.EntityDestroy(_api.Context, id) != 0;
    internal static bool SetParent(ulong id, ulong parent) => Api.EntitySetParent(_api.Context, id, parent) != 0;

    /// <summary>Debug lines for this frame. Every two points make one line. The colour is RGBA.</summary>
    public static void DrawLines(ReadOnlySpan<Vector3> points, Vector4 color)
    {
        fixed (Vector3* input = points)
            Api.DrawLines(_api.Context, input, points.Length & ~1, color.X, color.Y, color.Z, color.W);
    }

    /// <summary>Collision triangles of static bodies in a box, three points each.</summary>
    public static Vector3[] CollectTriangles(Vector3 min, Vector3 max)
    {
        var points = Array.Empty<Vector3>();
        while (true)
        {
            int count;
            fixed (Vector3* output = points) count = Api.CollectTriangles(_api.Context, min, max, output, points.Length);
            if (count <= points.Length) return points[..count];
            points = new Vector3[count];
        }
    }

    internal static bool RegisterCommand(string name, string help)
    {
        fixed (byte* text = Encode(name))
        fixed (byte* description = Encode(help))
            return Api.RegisterCommand(_api.Context, text, description) != 0;
    }

    /// <summary>Null when there is no screen to draw on.</summary>
    public static ScreenInfo? Screen
    {
        get
        {
            ScreenInfo info;
            return Api.GetScreen(_api.Context, &info) != 0 && info is { Width: > 0, Height: > 0 } ? info : null;
        }
    }

    /// <summary>Shows an RGBA image with straight alpha over the game until the next call. An empty image hides it.</summary>
    public static bool ShowOverlay(ReadOnlySpan<byte> pixels, int width, int height)
    {
        if (pixels.IsEmpty) return Api.ShowOverlay(_api.Context, null, 0, 0) != 0;
        if (width <= 0 || height <= 0 || pixels.Length != (long)width * height * 4) throw new ArgumentException("Wrong size.", nameof(pixels));
        fixed (byte* input = pixels) return Api.ShowOverlay(_api.Context, input, width, height) != 0;
    }

    /// <summary>Takes input away from the game, O3DE's own components included, until the next call.</summary>
    public static void CaptureInput(InputCapture input) => Api.CaptureInput(_api.Context, (int)input);

    private static byte[] Encode(string text)
    {
        var bytes = new byte[Encoding.UTF8.GetByteCount(text) + 1];
        Encoding.UTF8.GetBytes(text, bytes);
        return bytes;
    }

    private delegate int Reader(byte* buffer, int capacity);

    private static string? ReadString(Reader read)
    {
        var buffer = new byte[256];
        while (true)
        {
            int length;
            fixed (byte* pointer = buffer) length = read(pointer, buffer.Length);
            if (length < 0) return null;
            if (length < buffer.Length) return Encoding.UTF8.GetString(buffer, 0, length);
            buffer = new byte[length + 1];
        }
    }
}

public readonly record struct RayHit(Entity Entity, Vector3 Position, Vector3 Normal, float Distance);

/// <summary>What panels take from the game.</summary>
[Flags]
public enum InputCapture
{
    None = 0,
    /// <summary>Shows the cursor. Mouse movement no longer turns the player.</summary>
    Cursor = 1,
    /// <summary>The cursor is over a panel, which gets the buttons and the wheel.</summary>
    Mouse = 2,
    /// <summary>A panel has the keyboard, for example a text field.</summary>
    Keyboard = 4,
}

public static class Log
{
    public static void Info(object? message) => Engine.WriteLog(0, message?.ToString() ?? "null");
    public static void Warning(object? message) => Engine.WriteLog(1, message?.ToString() ?? "null");
    public static void Error(object? message) => Engine.WriteLog(2, message?.ToString() ?? "null");
}

/// <summary>Refers to an O3DE entity. O3DE owns it; this stays safe to hold after it is destroyed.</summary>
[StructLayout(LayoutKind.Sequential)]
public readonly record struct Entity(ulong Id)
{
    public bool IsValid => Id != 0 && Engine.Exists(Id);
    public string Name => Engine.Name(Id) ?? "";
    public Entity Parent => new(Engine.Parent(Id));

    public static Entity Find(string name) => new(Engine.Find(name));

    /// <summary>Removes the entity, its children and their scripts at the end of the frame.</summary>
    public bool Destroy() => ScriptRuntime.DestroyEntity(this);
    /// <summary>Keeps the world transform. The default entity detaches.</summary>
    public bool SetParent(Entity parent) => Engine.SetParent(Id, parent.Id);
    /// <summary>Adds a script while the game runs. It lives as long as the entity.</summary>
    public T AddBehaviour<T>(bool enabled = true) where T : Behaviour => (T)ScriptRuntime.Add(this, typeof(T), enabled);

    /// <summary>World transform, or identity when the entity is gone.</summary>
    public NativeTransform Transform
    {
        get
        {
            Span<NativeTransform> result = [new() { Rotation = Quaternion.Identity, Scale = 1 }];
            Engine.GetTransforms([this], result);
            return result[0];
        }
    }

    /// <summary>Returns false when the entity is gone.</summary>
    public bool SetTransform(in NativeTransform value) => Engine.SetTransforms([this], [value]) == 1;

    /// <summary>Rigid body velocity, or zero without a rigid body.</summary>
    public Vector3 Velocity => Engine.GetVelocity(Id);
    public bool SetVelocity(Vector3 value) => Engine.SetVelocity(Id, value);

    public bool ApplyImpulse(Vector3 impulse) => Engine.ApplyImpulse(Id, impulse);

    public T? GetBehaviour<T>() where T : class => ScriptRuntime.BehavioursOn(this).OfType<T>().FirstOrDefault();
    public IEnumerable<T> GetBehaviours<T>() where T : class => ScriptRuntime.BehavioursOn(this).OfType<T>();
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/OpenCry.Managed.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <RootNamespace>OpenCry</RootNamespace>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
    <!-- Produces the runtimeconfig.json that the native host starts from. -->
    <EnableDynamicLoading>true</EnableDynamicLoading>
    <RollForward>LatestMajor</RollForward>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Microsoft.CodeAnalysis.CSharp" Version="5.0.0" />
  </ItemGroup>
  <ItemGroup>
    <InternalsVisibleTo Include="OpenCry.UI" />
  </ItemGroup>
</Project>
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/Properties.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Collections.Concurrent;
using System.Globalization;
using System.Numerics;
using System.Reflection;

namespace OpenCry;

/// <summary>A script member shown in the Inspector: [Exposed], or any attribute named PropertyAttribute.</summary>
internal sealed class ExposedMember
{
    private readonly MemberInfo _member;
    private ExposedMember(MemberInfo member) => _member = member;

    public string Name => _member.Name;
    public Type Type => _member is PropertyInfo p ? p.PropertyType : ((FieldInfo)_member).FieldType;
    public object? Get(object target) => _member is PropertyInfo p ? p.GetValue(target) : ((FieldInfo)_member).GetValue(target);

    public void Set(object target, object? value)
    {
        if (_member is PropertyInfo p) p.SetValue(target, value);
        else ((FieldInfo)_member).SetValue(target, value);
    }

    public static ExposedMember? Find(Type type, string name) => All(type).FirstOrDefault(m => m.Name == name);

    public static IEnumerable<ExposedMember> All(Type type)
    {
        for (var t = type; t is not null; t = t.BaseType)
        {
            const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
            foreach (var member in t.GetMembers(flags))
            {
                if (member is not FieldInfo && member is not PropertyInfo { CanRead: true, CanWrite: true }) continue;
                if (member.CustomAttributes.Any(a => a.AttributeType == typeof(ExposedAttribute) || a.AttributeType.Name == "PropertyAttribute"))
                    yield return new ExposedMember(member);
            }
        }
    }
}

/// <summary>Converts property values to and from the text stored in O3DE prefabs.</summary>
public static class PropertyText
{
    private static readonly CultureInfo Culture = CultureInfo.InvariantCulture;
    private static readonly ConcurrentDictionary<Type, (Func<string, object> Parse, Func<object, string> Format)> Custom = [];

    public static void Register<T>(Func<string, T> parse, Func<T, string> format) where T : notnull =>
        Custom[typeof(T)] = (text => parse(text), value => format((T)value));

    public static object? Parse(Type type, string text)
    {
        if (Nullable.GetUnderlyingType(type) is { } inner) return text.Length == 0 ? null : Parse(inner, text);
        if (Custom.TryGetValue(type, out var custom)) return custom.Parse(text);
        if (type == typeof(string)) return text;
        if (type.IsEnum) return Enum.Parse(type, text, ignoreCase: true);
        if (type == typeof(Entity)) return new Entity(ulong.Parse(text, Culture));
        if (type == typeof(Guid)) return Guid.Parse(text);
        if (type == typeof(Vector2)) { var f = Floats(text, 2); return new Vector2(f[0], f[1]); }
        if (type == typeof(Vector3)) { var f = Floats(text, 3); return new Vector3(f[0], f[1], f[2]); }
        if (type == typeof(Quaternion)) { var f = Floats(text, 4); return new Quaternion(f[0], f[1], f[2], f[3]); }
        if (typeof(IConvertible).IsAssignableFrom(type)) return Convert.ChangeType(text, type, Culture);
        throw new NotSupportedException($"{type.Name} cannot be edited as text.");
    }

    public static string Format(object? value) => value switch
    {
        null => "",
        _ when Custom.TryGetValue(value.GetType(), out var custom) => custom.Format(value),
        Entity e => e.Id.ToString(Culture),
        Vector2 v => Join(v.X, v.Y),
        Vector3 v => Join(v.X, v.Y, v.Z),
        Quaternion q => Join(q.X, q.Y, q.Z, q.W),
        IFormattable f => f.ToString(null, Culture),
        _ => value.ToString() ?? "",
    };

    public static string Join(params ReadOnlySpan<float> values)
    {
        var parts = new string[values.Length];
        for (var i = 0; i < parts.Length; i++) parts[i] = values[i].ToString("R", Culture);
        return string.Join(',', parts);
    }

    public static float[] Floats(string text, int count)
    {
        var values = text.Split([',', ' '], StringSplitOptions.RemoveEmptyEntries).Select(p => float.Parse(p, Culture)).ToArray();
        return values.Length == count ? values : throw new FormatException($"Expected {count} numbers in '{text}'.");
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/ScriptRuntime.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Text.Json;

namespace OpenCry;

/// <summary>Owns loaded scripts and their instances, and runs their lifecycle.</summary>
public static class ScriptRuntime
{
    private static readonly SortedDictionary<ulong, Behaviour> Instances = [];
    private static readonly Dictionary<Entity, List<Behaviour>> ByEntity = [];
    private static ulong _nextId = 1;
    private static ScriptAssembly? _scripts;
    private static ScriptSource? _source;

    public static string RuntimeDirectory { get; } = Path.GetDirectoryName(typeof(ScriptRuntime).Assembly.Location)!;

    /// <summary>Raised before updates with the current time and the frame or step length.</summary>
    public static event Action<double, float>? BeforeUpdate;

    /// <summary>Raised after every script has had its frame update.</summary>
    public static event Action<double, float>? AfterUpdate;
    /// <summary>Raised after new script code took over, and with null when scripts shut down.</summary>
    public static event Action<Assembly?>? ScriptsChanged;
    /// <summary>The loaded script assembly, and the folder its files are in.</summary>
    public static Assembly? Scripts => _scripts?.Assembly;
    public static string? ScriptDirectory => _source?.Directory;

    private static readonly HashSet<ulong> Added = []; // made by scripts, so no component owns them

    public static double Now { get; private set; }
    public static float Delta { get; private set; }

    public static IReadOnlyList<Behaviour> BehavioursOn(Entity entity) =>
        ByEntity.TryGetValue(entity, out var list) ? list.ToArray() : [];

    // ---- Loading -------------------------------------------------------------------------

    internal static bool Load(string path)
    {
        _source = new ScriptSource(path);
        return _source.Build() is { } image && Apply(image);
    }

    /// <summary>Swaps in new code. On any failure the old code keeps running.</summary>
    internal static bool Apply(ScriptImage image)
    {
        ScriptAssembly next;
        try { next = new ScriptAssembly(image); }
        catch (Exception e)
        {
            Log.Error($"C# scripts could not be loaded, keeping the previous version. {e.Message}");
            return false;
        }

        var replacements = new Dictionary<Behaviour, Behaviour>(ReferenceEqualityComparer.Instance);
        try
        {
            foreach (var old in Instances.Values)
            {
                var type = next.Find(old.GetType().FullName!)
                    ?? throw new InvalidOperationException($"{old.GetType().FullName} is in use and no longer exists.");
                replacements[old] = (Behaviour)Activator.CreateInstance(type)!;
            }
            foreach (var (old, fresh) in replacements) StateTransfer.Copy(old, fresh, replacements);
        }
        catch (Exception e)
        {
            Log.Error($"C# reload was cancelled, keeping the previous version. {(e.InnerException ?? e).Message}");
            next.Unload();
            return false;
        }

        foreach (var id in Instances.Keys.ToArray()) Instances[id] = replacements[Instances[id]];
        foreach (var list in ByEntity.Values)
            for (var i = 0; i < list.Count; i++) list[i] = replacements[list[i]];

        var previous = _scripts;
        _scripts = next;
        foreach (var old in replacements.Keys) old.InstanceId = 0;
        previous?.Unload();
        ConsoleCommands.Load(next.Assembly.GetTypes());
        Notify(next.Assembly);
        foreach (var fresh in replacements.Values)
        {
            if (fresh.Active) Run(fresh, () => { fresh.DisabledByHost(); fresh.EnabledByHost(); });
            Run(fresh, fresh.OnReloaded);
        }
        Log.Info($"C# scripts loaded: {next.Types.Count} types, {replacements.Count} live instances kept.");
        return true;
    }

    // ---- Instances -----------------------------------------------------------------------

    internal static ulong Create(Entity entity, string typeName, string? json)
    {
        var type = _scripts?.Find(typeName);
        if (type is null)
        {
            Log.Error($"C# script type '{typeName}' was not found.");
            return 0;
        }
        return Create(entity, type, json).InstanceId;
    }

    private static Behaviour Create(Entity entity, Type type, string? json)
    {
        var behaviour = (Behaviour)Activator.CreateInstance(type)!;
        behaviour.Entity = entity;
        behaviour.InstanceId = _nextId++;
        if (!string.IsNullOrEmpty(json))
        {
            var values = JsonSerializer.Deserialize<Dictionary<string, string>>(json) ?? [];
            foreach (var (name, value) in values) Assign(behaviour, name, value);
        }

        Instances.Add(behaviour.InstanceId, behaviour);
        if (!ByEntity.TryGetValue(entity, out var list)) ByEntity[entity] = list = [];
        list.Add(behaviour);
        var id = behaviour.InstanceId;
        Run(behaviour, behaviour.OnAwake);
        if (behaviour is { IsAlive: true, WantsEnabled: true }) SetEnabled(id, true);
        return behaviour;
    }

    internal static Behaviour Add(Entity entity, Type type, bool enabled)
    {
        if (!entity.IsValid) throw new InvalidOperationException("The entity does not exist.");
        var behaviour = Create(entity, type, enabled ? null : """{"Enabled":"false"}""");
        if (behaviour.IsAlive) Added.Add(behaviour.InstanceId);
        return behaviour;
    }

    internal static bool DestroyEntity(Entity entity)
    {
        if (!Engine.Destroy(entity.Id)) return false;
        foreach (var behaviour in BehavioursOn(entity))
            if (Added.Contains(behaviour.InstanceId)) Destroy(behaviour.InstanceId);
        return true;
    }

    /// <summary>One listener's failure must not stop the scripts or the other listeners.</summary>
    private static void Notify(Assembly? scripts)
    {
        foreach (var listener in ScriptsChanged?.GetInvocationList() ?? [])
        {
            try { ((Action<Assembly?>)listener)(scripts); }
            catch (Exception e) { Log.Error(e); }
        }
    }

    internal static void Destroy(ulong id)
    {
        if (!Instances.TryGetValue(id, out var behaviour)) return;
        SetEnabled(id, false);
        Added.Remove(id);
        Instances.Remove(id);
        if (ByEntity.TryGetValue(behaviour.Entity, out var list))
        {
            list.Remove(behaviour);
            if (list.Count == 0) ByEntity.Remove(behaviour.Entity);
        }
        Run(behaviour, behaviour.OnDestroy);
        behaviour.InstanceId = 0;
    }

    internal static bool SetEnabled(ulong id, bool enabled)
    {
        if (!Instances.TryGetValue(id, out var behaviour)) return false;
        behaviour.WantsEnabled = enabled;
        if (behaviour.Active == enabled) return true;
        behaviour.Active = enabled;
        if (enabled) behaviour.Faulted = false;
        Run(behaviour, enabled ? behaviour.EnabledByHost : behaviour.OnDisabled);
        // The first call may have thrown, disabled the script or destroyed it.
        if (enabled && behaviour is { IsAlive: true, Active: true, Faulted: false }) Run(behaviour, behaviour.OnEnabled);
        if (!enabled) Run(behaviour, behaviour.DisabledByHost);
        return true;
    }

    internal static bool SetProperty(ulong id, string name, string value) =>
        Instances.TryGetValue(id, out var behaviour) && Assign(behaviour, name, value);

    internal static string? GetProperty(ulong id, string name) =>
        Instances.TryGetValue(id, out var behaviour) && ExposedMember.Find(behaviour.GetType(), name) is { } member
            ? PropertyText.Format(member.Get(behaviour))
            : null;

    private static bool Assign(Behaviour behaviour, string name, string value)
    {
        if (ExposedMember.Find(behaviour.GetType(), name) is not { } member)
        {
            Log.Warning($"{behaviour.GetType().Name} has no exposed property '{name}'.");
            return false;
        }
        try
        {
            member.Set(behaviour, PropertyText.Parse(member.Type, value));
            return true;
        }
        catch (Exception e)
        {
            Log.Error($"{behaviour.GetType().Name}.{name} = '{value}' failed: {(e.InnerException ?? e).Message}");
            return false;
        }
    }

    internal static string DescribeTypes()
    {
        var types = _scripts?.Types.Values.OrderBy(t => t.FullName, StringComparer.Ordinal).Select(type => new
        {
            name = type.FullName,
            properties = ExposedMember.All(type).Select(m => new { name = m.Name, type = m.Type.Name }).ToArray(),
        });
        return JsonSerializer.Serialize(types?.ToArray() ?? []);
    }

    // ---- Frame ---------------------------------------------------------------------------

    internal static void Tick(double now, float delta)
    {
        if (_source?.TakeRebuilt() is { } image) Apply(image);
        (Now, Delta) = (now, delta);
        // Entities can also go away with their level.
        foreach (var id in Added.Where(id => !Instances[id].Entity.IsValid).ToArray()) Destroy(id);
        BeforeUpdate?.Invoke(now, delta);
        Step(behaviour => behaviour.OnUpdate);
        AfterUpdate?.Invoke(now, delta);
    }

    internal static void FixedTick(float delta)
    {
        var frameDelta = Delta;
        Delta = delta;
        BeforeUpdate?.Invoke(Now, delta);
        Step(behaviour => behaviour.OnFixedUpdate);
        Delta = frameDelta;
        BeforeUpdate?.Invoke(Now, frameDelta);
    }

    private static void Step(Func<Behaviour, Action> callback)
    {
        // Scripts may create or destroy others while this runs, so walk a snapshot.
        foreach (var behaviour in Instances.Values.ToArray())
        {
            if (!behaviour.IsAlive || !behaviour.Active || behaviour.Faulted) continue;
            if (!behaviour.Started)
            {
                behaviour.Started = true;
                Run(behaviour, behaviour.OnStart);
                if (!behaviour.IsAlive || !behaviour.Active || behaviour.Faulted) continue;
            }
            Run(behaviour, callback(behaviour));
        }
    }

    /// <summary>A script that throws is paused, so one bad script cannot flood the log or stop the rest.</summary>
    private static void Run(Behaviour behaviour, Action callback)
    {
        try { callback(); }
        catch (Exception e)
        {
            behaviour.Faulted = true;
            Log.Error($"{behaviour.GetType().Name} on '{behaviour.Entity.Name}' was paused after an error in {callback.Method.Name}: {e}");
        }
    }

    internal static void Shutdown()
    {
        foreach (var id in Instances.Keys.Reverse().ToArray()) Destroy(id);
        Notify(null);
        ConsoleCommands.Clear();
        _source = null;
        _scripts?.Unload();
        _scripts = null;
        BeforeUpdate = AfterUpdate = null;
        ScriptsChanged = null;
        Engine.Detach();
    }
}

/// <summary>One loaded version of the game's scripts, in a context that can be unloaded.</summary>
internal sealed class ScriptAssembly
{
    private readonly Context _context = new();
    public Assembly Assembly { get; }
    public IReadOnlyDictionary<string, Type> Types { get; }

    public ScriptAssembly(ScriptImage image)
    {
        // Loading from memory leaves the file free for the next build.
        using var code = new MemoryStream(image.Code);
        using var symbols = image.Symbols is null ? null : new MemoryStream(image.Symbols);
        _context.Directory = image.Directory;
        Assembly = _context.LoadFromStream(code, symbols);
        Types = Assembly.GetTypes()
            .Where(t => !t.IsAbstract && !t.ContainsGenericParameters && typeof(Behaviour).IsAssignableFrom(t))
            .ToDictionary(t => t.FullName!);
    }

    public Type? Find(string name) =>
        Types.GetValueOrDefault(name) ?? Types.Values.FirstOrDefault(t => t.Name == name);

    [MethodImpl(MethodImplOptions.NoInlining)]
    public void Unload() => _context.Unload();

    private sealed class Context() : AssemblyLoadContext("OpenCry scripts", isCollectible: true)
    {
        public string? Directory;

        protected override Assembly? Load(AssemblyName name)
        {
            // Engine-side assemblies must be shared, or a script's base class would be a different type.
            var shared = Path.Combine(ScriptRuntime.RuntimeDirectory, name.Name + ".dll");
            if (File.Exists(shared)) return GetLoadContext(typeof(ScriptRuntime).Assembly)!.LoadFromAssemblyName(name);
            var local = Directory is null ? null : Path.Combine(Directory, name.Name + ".dll");
            if (!File.Exists(local)) return null;
            using var stream = new MemoryStream(File.ReadAllBytes(local));
            return LoadFromStream(stream);
        }
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/ScriptSource.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Emit;
using Microsoft.CodeAnalysis.Text;
using System.Text;

namespace OpenCry;

internal sealed record ScriptImage(byte[] Code, byte[]? Symbols, string? Directory);

/// <summary>A compiled script assembly, or a directory of .cs files that is rebuilt when it changes.</summary>
internal sealed class ScriptSource(string path)
{
    private const int PollMilliseconds = 500;
    private const string DefaultUsings =
        "global using System; global using System.Collections.Generic; global using System.Linq; global using OpenCry;";

    // The alias settles the one short name that both layers could provide.
    private const string SandboxUsings = " global using Sandbox; global using Log = OpenCry.Log;";

    // Razor files need the panel system. Each one becomes a class that knows where its stylesheet is.
    private static readonly Lazy<Func<string, string, string>?> Razor = new(() =>
    {
        var file = Path.Combine(ScriptRuntime.RuntimeDirectory, "Sandbox.Razor.dll");
        if (!File.Exists(file)) return null;
        var context = System.Runtime.Loader.AssemblyLoadContext.GetLoadContext(typeof(ScriptSource).Assembly)!;
        var method = context.LoadFromAssemblyPath(file).GetType("Sandbox.Razor.RazorProcessor")?.GetMethod("GenerateFromSource");
        return method is null ? null : (text, name) => (string)method.Invoke(null, [text, name, "Game", false])!;
    });

    private static int _builds;
    private readonly string _path = Path.GetFullPath(path);
    private string _stamp = "";
    private long _nextPoll;
    private Task<ScriptImage?>? _build;

    public string? Directory => System.IO.Directory.Exists(_path) ? _path : Path.GetDirectoryName(_path);

    /// <summary>Builds now, on the calling thread.</summary>
    public ScriptImage? Build()
    {
        _stamp = Stamp();
        return Read();
    }

    /// <summary>Returns a new build once, when files changed and compiled. Never blocks the frame.</summary>
    public ScriptImage? TakeRebuilt()
    {
        if (_build is { IsCompleted: true })
        {
            var finished = _build;
            _build = null;
            if (finished.Exception is { } error) Log.Error($"C# rebuild failed: {error.InnerException?.Message}");
            return finished.IsCompletedSuccessfully ? finished.Result : null;
        }
        if (_build is not null || Environment.TickCount64 < _nextPoll) return null;
        _nextPoll = Environment.TickCount64 + PollMilliseconds;
        var stamp = Stamp();
        if (stamp == _stamp) return null;
        _stamp = stamp;
        _build = Task.Run(() => Read(collectOnly: true));
        return null;
    }

    private IEnumerable<string> Files() => System.IO.Directory.Exists(_path)
        ? System.IO.Directory.EnumerateFiles(_path, "*", SearchOption.AllDirectories)
            .Where(f => Path.GetExtension(f) is ".cs" or ".razor")
            .Where(f => !Path.GetRelativePath(_path, f).Split(Path.DirectorySeparatorChar).Any(p => p is "bin" or "obj"))
            .Order(StringComparer.Ordinal)
        : File.Exists(_path) ? [_path] : [];

    private string Stamp() => string.Join('|', Files().Select(f => $"{f}:{File.GetLastWriteTimeUtc(f).Ticks}:{new FileInfo(f).Length}"));

    private ScriptImage? Read(bool collectOnly = false)
    {
        if (!System.IO.Directory.Exists(_path))
        {
            if (!File.Exists(_path)) { Log.Error($"C# scripts were not found at {_path}"); return null; }
            var symbols = Path.ChangeExtension(_path, ".pdb");
            return new ScriptImage(File.ReadAllBytes(_path), File.Exists(symbols) ? File.ReadAllBytes(symbols) : null, Path.GetDirectoryName(_path));
        }

        var options = new CSharpParseOptions(LanguageVersion.Preview);
        var sandbox = File.Exists(Path.Combine(ScriptRuntime.RuntimeDirectory, "OpenCry.Sandbox.dll"));
        var usings = sandbox ? DefaultUsings + SandboxUsings : DefaultUsings;
        if (File.Exists(Path.Combine(ScriptRuntime.RuntimeDirectory, "OpenCry.UI.dll"))) usings += " global using Sandbox.UI; global using Microsoft.AspNetCore.Components; global using Microsoft.AspNetCore.Components.Rendering;";
        var trees = Files()
            .SelectMany(f => Parse(f, options))
            .Append(CSharpSyntaxTree.ParseText(SourceText.From(usings, Encoding.UTF8), options, "GlobalUsings.cs"));

        var platform = ((string?)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES") ?? "").Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries);
        var known = platform.Select(Path.GetFileName).ToHashSet();
        var beside = System.IO.Directory.EnumerateFiles(ScriptRuntime.RuntimeDirectory, "*.dll").Where(f => !known.Contains(Path.GetFileName(f)));

        var compilation = CSharpCompilation.Create($"Scripts.{Interlocked.Increment(ref _builds)}", trees,
            platform.Concat(beside).Where(IsManaged).Select(f => MetadataReference.CreateFromFile(f)),
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Debug));

        using var code = new MemoryStream();
        using var pdb = new MemoryStream();
        var result = compilation.Emit(code, pdb, options: new EmitOptions(debugInformationFormat: DebugInformationFormat.PortablePdb));
        if (result.Success) return new ScriptImage(code.ToArray(), pdb.ToArray(), null);

        var errors = string.Join('\\n', result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error).Take(20));
        if (collectOnly) throw new InvalidOperationException(errors); // reported on the main thread
        Log.Error($"C# scripts did not compile:\\n{errors}");
        return null;
    }

    private IEnumerable<SyntaxTree> Parse(string file, CSharpParseOptions options)
    {
        var text = File.ReadAllText(file);
        if (Path.GetExtension(file) == ".cs")
        {
            yield return CSharpSyntaxTree.ParseText(SourceText.From(text, Encoding.UTF8), options, file);
            yield break;
        }
        if (Razor.Value is not { } razor) throw new InvalidOperationException($"{file} needs the s&box libraries. Run Scripts/setup.py.");

        var generated = CSharpSyntaxTree.ParseText(SourceText.From(razor(text, file), Encoding.UTF8), options, file + ".g.cs");
        yield return generated;
        var type = generated.GetRoot().DescendantNodes().OfType<Microsoft.CodeAnalysis.CSharp.Syntax.ClassDeclarationSyntax>().First();
        var space = type.Ancestors().OfType<Microsoft.CodeAnalysis.CSharp.Syntax.BaseNamespaceDeclarationSyntax>().FirstOrDefault()?.Name.ToString();
        var path = "/" + Path.GetRelativePath(_path, file).Replace('\\\\', '/');
        var location = $$"""
            {{(space is null ? "" : $"namespace {space};")}}
            [global::Sandbox.Internal.ClassFileLocation({{SymbolDisplay.FormatLiteral(path, true)}})]
            partial class {{type.Identifier.Text}};
            """;
        yield return CSharpSyntaxTree.ParseText(SourceText.From(location, Encoding.UTF8), options, file + ".location.cs");
    }

    private static bool IsManaged(string file)
    {
        try { System.Reflection.AssemblyName.GetAssemblyName(file); return true; }
        catch (BadImageFormatException) { return false; }
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Managed/StateTransfer.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;

namespace OpenCry;

/// <summary>
/// Moves the state of a live script onto a new version of its class. Fields are matched by declaring
/// class, name and type. A value that belongs to the old code (its types or delegates) is dropped,
/// because keeping it would run old code and stop the old assembly from unloading.
/// </summary>
internal static class StateTransfer
{
    private const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;

    public static void Copy(Behaviour old, Behaviour fresh, IReadOnlyDictionary<Behaviour, Behaviour> replacements)
    {
        for (var target = fresh.GetType(); target is not null && target != typeof(object); target = target.BaseType)
        {
            var source = old.GetType();
            while (source is not null && source.FullName != target.FullName) source = source.BaseType;
            if (source is null) continue;

            foreach (var field in target.GetFields(Flags))
            {
                if (source.GetField(field.Name, Flags) is not { } from) continue;
                var value = from.GetValue(old);
                if (value is Behaviour other)
                {
                    if (!replacements.TryGetValue(other, out var mapped)) continue;
                    value = mapped;
                }
                else if (value is Enum && value.GetType().IsCollectible && field.FieldType.IsEnum)
                {
                    if (value.GetType().FullName != field.FieldType.FullName || !Enum.TryParse(field.FieldType, value.ToString(), out value)) continue;
                }
                else if (value is Delegate || value is not null && HoldsOldCode(value))
                {
                    continue;
                }
                if (value is null ? !field.FieldType.IsValueType : field.FieldType.IsInstanceOfType(value)) field.SetValue(fresh, value);
            }
        }
    }

    private static bool HoldsOldCode(object value)
    {
        if (value.GetType().IsCollectible) return true;
        // A collection typed as object or an interface can still contain old instances.
        return value is System.Collections.IEnumerable items and not string && !IsPlain(value.GetType())
            && items.Cast<object?>().Any(item => item is Behaviour or Delegate || item is not null && item.GetType().IsCollectible);
    }

    private static bool IsPlain(Type type) => type.IsArray && type.GetElementType()!.IsPrimitive;
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Net11/Net11.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Buffers;
using ZstdSharp;

namespace System.IO
{
    /// <summary>A seekable stream over memory that is never written to.</summary>
    public sealed class ReadOnlyMemoryStream(ReadOnlyMemory<byte> memory) : Stream
    {
        private int _position;

        public override bool CanRead => true;
        public override bool CanSeek => true;
        public override bool CanWrite => false;
        public override long Length => memory.Length;

        public override long Position
        {
            get => _position;
            set
            {
                ArgumentOutOfRangeException.ThrowIfNegative(value);
                ArgumentOutOfRangeException.ThrowIfGreaterThan(value, int.MaxValue);
                _position = (int)value;
            }
        }

        public override int Read(Span<byte> buffer)
        {
            var count = Math.Min(buffer.Length, Math.Max(0, memory.Length - _position));
            if (count == 0) return 0;
            memory.Span.Slice(_position, count).CopyTo(buffer);
            _position += count;
            return count;
        }

        public override int Read(byte[] buffer, int offset, int count) => Read(buffer.AsSpan(offset, count));

        public override long Seek(long offset, SeekOrigin origin)
        {
            var target = offset + origin switch
            {
                SeekOrigin.Begin => 0,
                SeekOrigin.Current => _position,
                SeekOrigin.End => memory.Length,
                _ => throw new ArgumentException("Unknown origin.", nameof(origin)),
            };
            if (target < 0) throw new IOException("Cannot seek before the start.");
            return Position = target;
        }

        public override void Flush() { }
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }
}

namespace System.IO.Compression
{
    /// <summary>Collects a zlib stream that arrives in pieces and inflates it once.</summary>
    public sealed class DeferredZLibDecoder : IDisposable
    {
        private readonly MemoryStream _input = new();

        public void Append(ReadOnlySpan<byte> data) => _input.Write(data);

        /// <summary>DestinationTooSmall means the stream filled the destination and may hold more.</summary>
        public OperationStatus Finish(Span<byte> destination, out int written)
        {
            written = 0;
            if (_input.Length == 0) return OperationStatus.NeedMoreData;
            _input.Position = 0;
            try
            {
                using var stream = new ZLibStream(_input, CompressionMode.Decompress, leaveOpen: true);
                while (written < destination.Length)
                {
                    var count = stream.Read(destination[written..]);
                    if (count == 0) return OperationStatus.Done;
                    written += count;
                }
                return OperationStatus.DestinationTooSmall;
            }
            catch (InvalidDataException) { return OperationStatus.InvalidData; }
        }

        public void Dispose() => _input.Dispose();
    }

    public sealed class ZstandardDictionary
    {
        internal byte[] Data { get; }
        private ZstandardDictionary(byte[] data) => Data = data;
        public static ZstandardDictionary Create(ReadOnlySpan<byte> buffer) => new(buffer.ToArray());
    }

    public static class ZstandardDecoder
    {
        public static bool TryDecompress(ReadOnlySpan<byte> source, Span<byte> destination, out int bytesWritten) =>
            TryDecompress(source, destination, out bytesWritten, null);

        /// <summary>False when the data is corrupt, truncated or does not fit.</summary>
        public static bool TryDecompress(
            ReadOnlySpan<byte> source, Span<byte> destination, out int bytesWritten, ZstandardDictionary? dictionary)
        {
            bytesWritten = 0;
            using var decoder = new Decompressor();
            if (dictionary is not null) decoder.LoadDictionary(dictionary.Data);
            try { return decoder.TryUnwrap(source, destination, out bytesWritten); }
            catch (ZstdException) { return false; }
        }
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Net11/OpenCry.Net11.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <!-- .NET 11 library types that the imported renderer uses, for builds on .NET 10. -->
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="ZstdSharp.Port" Version="0.8.7" /> <!-- MIT -->
  </ItemGroup>
</Project>
'''

FILES['OpenCryBridge/Managed/OpenCry.Sandbox/Component.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
//
// An independent, small implementation of the component style that s&box scripts are written in,
// backed by O3DE entities. It covers lifecycle, objects, transforms, lookup, traces, input and rigid
// body velocity. Navigation.cs and DebugDraw.cs add paths and debug lines, and OpenCry.UI adds panels. It is not the s&box scene system: networking, prefabs and rendering calls are absent.
using OpenCry;

namespace Sandbox;

/// <summary>An O3DE entity seen from s&amp;box style code. Positions are in inches, X forward.</summary>
public sealed record GameObject(Entity Entity) : IValid
{
    public bool IsValid => Entity.IsValid;
    public string Name => Entity.Name;
    public GameObject Parent => new(Entity.Parent);

    public Transform WorldTransform
    {
        get => Units.FromO3de(Entity.Transform);
        set => Entity.SetTransform(Units.ToO3de(value));
    }

    public Vector3 WorldPosition
    {
        get => WorldTransform.Position;
        set => WorldTransform = WorldTransform with { Position = value };
    }

    public Rotation WorldRotation
    {
        get => WorldTransform.Rotation;
        set => WorldTransform = WorldTransform with { Rotation = value };
    }

    public Vector3 WorldScale
    {
        get => WorldTransform.Scale;
        set => WorldTransform = WorldTransform with { Scale = value };
    }

    public Transform LocalTransform
    {
        get => Parent is { IsValid: true } parent ? parent.WorldTransform.ToLocal(WorldTransform) : WorldTransform;
        set => WorldTransform = Parent is { IsValid: true } parent ? parent.WorldTransform.ToWorld(value) : value;
    }

    public Vector3 LocalPosition
    {
        get => LocalTransform.Position;
        set => LocalTransform = LocalTransform with { Position = value };
    }

    public Rotation LocalRotation
    {
        get => LocalTransform.Rotation;
        set => LocalTransform = LocalTransform with { Rotation = value };
    }

    /// <summary>Creates an empty O3DE entity. It has a transform and can hold scripts.</summary>
    public static GameObject Create(string name, Vector3 position) => Create(name, new Transform(position));

    public static GameObject Create(string name, Transform? transform = null) =>
        new(Engine.CreateEntity(name, Units.ToO3de(transform ?? Transform.Zero)));

    /// <summary>Removes the object and its children at the end of the frame.</summary>
    public void Destroy() => Entity.Destroy();

    /// <summary>Keeps the world transform. Null detaches.</summary>
    public void SetParent(GameObject? parent) => Entity.SetParent(parent?.Entity ?? default);

    public T AddComponent<T>(bool startEnabled = true) where T : Component => Entity.AddBehaviour<T>(startEnabled);
    public T GetOrAddComponent<T>(bool startEnabled = true) where T : Component => GetComponent<T>(true) ?? AddComponent<T>(startEnabled);

    public T? GetComponent<T>(bool includeDisabled = false) where T : class => GetComponents<T>(includeDisabled).FirstOrDefault();
    public IEnumerable<T> GetComponents<T>(bool includeDisabled = false) where T : class =>
        Entity.GetBehaviours<T>().Where(c => includeDisabled || c is Behaviour { Enabled: true });

    public static GameObject Find(string name) => new(Entity.Find(name));
}

/// <summary>Base class for s&amp;box style scripts. Mark editable members with [Property].</summary>
public abstract class Component : Behaviour, IValid
{
    static Component()
    {
        ScriptRuntime.BeforeUpdate += (now, delta) => (Time.NowDouble, Time.Now, Time.Delta) = (now, (float)now, delta);
        PropertyText.Register(Vector3.Parse, v => PropertyText.Join(v.x, v.y, v.z));
        PropertyText.Register(Vector2.Parse, v => PropertyText.Join(v.x, v.y));
        PropertyText.Register(Rotation.Parse, r => PropertyText.Join(r.x, r.y, r.z, r.w));
        PropertyText.Register(Angles.Parse, a => PropertyText.Join(a.pitch, a.yaw, a.roll));
        PropertyText.Register(text => Color.Parse(text) ?? throw new FormatException($"'{text}' is not a colour."),
            c => PropertyText.Join(c.r, c.g, c.b, c.a));
        PropertyText.Register(text => new GameObject(new Entity(ulong.Parse(text))), o => o.Entity.Id.ToString());
    }

    public GameObject GameObject => new(Entity);
    public bool IsValid => IsAlive && Entity.IsValid;

    public Transform WorldTransform { get => GameObject.WorldTransform; set => Entity.SetTransform(Units.ToO3de(value)); }
    public Vector3 WorldPosition { get => GameObject.WorldPosition; set => WorldTransform = WorldTransform with { Position = value }; }
    public Rotation WorldRotation { get => GameObject.WorldRotation; set => WorldTransform = WorldTransform with { Rotation = value }; }
    public Vector3 WorldScale { get => GameObject.WorldScale; set => WorldTransform = WorldTransform with { Scale = value }; }

    public Transform LocalTransform { get => GameObject.LocalTransform; set => GameObject.LocalTransform = value; }
    public Vector3 LocalPosition { get => LocalTransform.Position; set => LocalTransform = LocalTransform with { Position = value }; }
    public Rotation LocalRotation { get => LocalTransform.Rotation; set => LocalTransform = LocalTransform with { Rotation = value }; }

    /// <summary>Rigid body velocity in inches per second. Zero without a rigid body.</summary>
    public Vector3 Velocity { get => Units.FromO3de(Entity.Velocity); set => Entity.SetVelocity(Units.ToO3de(value)); }

    public T AddComponent<T>(bool startEnabled = true) where T : Component => GameObject.AddComponent<T>(startEnabled);
    public T GetOrAddComponent<T>(bool startEnabled = true) where T : Component => GameObject.GetOrAddComponent<T>(startEnabled);
    public T? GetComponent<T>(bool includeDisabled = false) where T : class => GameObject.GetComponent<T>(includeDisabled);
    public IEnumerable<T> GetComponents<T>(bool includeDisabled = false) where T : class => GameObject.GetComponents<T>(includeDisabled);

    /// <summary>First surface between two points, ignoring this object.</summary>
    protected TraceHit? Trace(Vector3 from, Vector3 to)
    {
        var path = Units.ToO3de(to - from);
        return Engine.Raycast(Units.ToO3de(from), path, path.Length(), Entity) is { } hit
            ? new TraceHit(new GameObject(hit.Entity), Units.FromO3de(hit.Position), Units.DirectionFromO3de(hit.Normal), hit.Distance / Units.MetresPerInch)
            : null;
    }
}

public readonly record struct TraceHit(GameObject GameObject, Vector3 Position, Vector3 Normal, float Distance);

/// <summary>Input by action name, mapped onto O3DE input channels.</summary>
public static class Input
{
    private static readonly Dictionary<string, string> Actions = new(StringComparer.OrdinalIgnoreCase)
    {
        ["forward"] = "keyboard_key_alphanumeric_W",
        ["backward"] = "keyboard_key_alphanumeric_S",
        ["left"] = "keyboard_key_alphanumeric_A",
        ["right"] = "keyboard_key_alphanumeric_D",
        ["use"] = "keyboard_key_alphanumeric_E",
        ["jump"] = "keyboard_key_edit_space",
        ["run"] = "keyboard_key_modifier_shift_l",
        ["duck"] = "keyboard_key_modifier_ctrl_l",
        ["attack1"] = "mouse_button_left",
        ["attack2"] = "mouse_button_right",
    };

    public static void Bind(string action, string channel) => Actions[action] = channel;

    public static bool Down(string action) => Engine.GetInput(Actions.GetValueOrDefault(action, action)) > 0.5f;

    /// <summary>Movement from the four direction actions: X forward, Y left.</summary>
    public static Vector3 AnalogMove => new(Axis("forward", "backward"), Axis("left", "right"), 0);

    private static float Axis(string positive, string negative) => (Down(positive) ? 1 : 0) - (Down(negative) ? 1 : 0);
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Sandbox/DebugDraw.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using OpenCry;

namespace Sandbox;

/// <summary>Lines that last one frame, in inches. O3DE draws them, so they show wherever its debug lines do.</summary>
public static class DebugDraw
{
    public static void Line(Vector3 from, Vector3 to, Color color) => Lines([from, to], color);

    public static void Box(BBox box, Color color)
    {
        Span<Vector3> points = stackalloc Vector3[24];
        var next = 0;
        for (var axis = 0; axis < 3; axis++)
            for (var corner = 0; corner < 4; corner++)
            {
                // The two other axes pick the edge. This axis runs along it.
                var (a, b) = ((axis + 1) % 3, (axis + 2) % 3);
                var from = box.Mins;
                if ((corner & 1) != 0) from[a] = box.Maxs[a];
                if ((corner & 2) != 0) from[b] = box.Maxs[b];
                var to = from;
                to[axis] = box.Maxs[axis];
                (points[next++], points[next++]) = (from, to);
            }
        Lines(points, color);
    }

    public static void Sphere(Vector3 centre, float radius, Color color, int segments = 24)
    {
        var points = new Vector3[segments * 6];
        for (var i = 0; i < segments; i++)
        {
            var (s0, c0) = MathF.SinCos(MathF.Tau * i / segments);
            var (s1, c1) = MathF.SinCos(MathF.Tau * (i + 1) / segments);
            (points[i * 6], points[i * 6 + 1]) = (new(c0, s0, 0), new(c1, s1, 0));
            (points[i * 6 + 2], points[i * 6 + 3]) = (new(c0, 0, s0), new(c1, 0, s1));
            (points[i * 6 + 4], points[i * 6 + 5]) = (new(0, c0, s0), new(0, c1, s1));
        }
        for (var i = 0; i < points.Length; i++) points[i] = centre + points[i] * radius;
        Lines(points, color);
    }

    /// <summary>One line through all points.</summary>
    public static void Path(IReadOnlyList<Vector3> points, Color color)
    {
        if (points.Count < 2) return;
        var lines = new Vector3[(points.Count - 1) * 2];
        for (var i = 0; i + 1 < points.Count; i++) (lines[i * 2], lines[i * 2 + 1]) = (points[i], points[i + 1]);
        Lines(lines, color);
    }

    /// <summary>Every two points make one line.</summary>
    public static void Lines(ReadOnlySpan<Vector3> points, Color color)
    {
        var converted = new System.Numerics.Vector3[points.Length];
        for (var i = 0; i < points.Length; i++) converted[i] = Units.ToO3de(points[i]);
        Engine.DrawLines(converted, new System.Numerics.Vector4(color.r, color.g, color.b, color.a));
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Sandbox/Navigation.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using Nav;
using OpenCry;

namespace Sandbox;

/// <summary>
/// Path finding with the s&amp;box navigation library on O3DE's static collision. Distances are in inches.
/// Build reads the collision on the main thread and can take a moment on a large area, so call it when a level starts.
/// </summary>
public sealed class Navigation
{
    public float AgentHeight { get; init; } = 72;
    public float AgentRadius { get; init; } = 16;
    public float AgentStep { get; init; } = 18;
    public float AgentMaxSlope { get; init; } = 45;
    public float CellSize { get; init; } = 4;

    private NavMesh? _mesh;
    private NavQuery? _query;
    private readonly NavPath _path = new();

    public bool IsBuilt => _query is not null;

    /// <summary>Returns false when there is nothing to walk on in the box.</summary>
    public bool Build(BBox area)
    {
        // The axis swap can flip which corner is smaller.
        var (a, b) = (Units.ToO3de(area.Mins), Units.ToO3de(area.Maxs));
        return Build(Engine.CollectTriangles(System.Numerics.Vector3.Min(a, b), System.Numerics.Vector3.Max(a, b)));
    }

    /// <summary>Builds from triangles in O3DE coordinates, counter-clockwise from outside.</summary>
    internal bool Build(System.Numerics.Vector3[] triangles)
    {
        var vertices = Array.ConvertAll(triangles, v => (System.Numerics.Vector3)Units.FromO3de(v));
        var indices = Enumerable.Range(0, vertices.Length).ToArray();
        var settings = NavSettings.Create(new NavSettingsDesc
        {
            AgentHeight = AgentHeight, AgentRadius = AgentRadius, AgentClimb = AgentStep, AgentMaxSlope = AgentMaxSlope,
            CellSize = CellSize, CellHeight = CellSize / 2, TileSize = 128,
        });
        var mesh = new NavMesh(settings, NavMeshOptions.Create(settings));
        var failures = new List<(int X, int Y, string Error)>();
        mesh.Build(new NavBuilder(), vertices, indices, failures);
        foreach (var (x, y, error) in failures.Take(3)) Log.Warning($"Navigation tile {x},{y} was left out: {error}");

        var found = mesh.GetStats().Polygons > 0;
        (_mesh, _query) = found ? (mesh, new NavQuery(mesh)) : (null, null);
        return found;
    }

    /// <summary>The corners of the way, start and end included. When the end cannot be reached it goes as near as
    /// possible, and complete is false. Empty when a point is not near walkable ground.</summary>
    public IReadOnlyList<Vector3> FindPath(Vector3 from, Vector3 to, out bool complete)
    {
        complete = false;
        if (_query is null) return [];
        var status = _query.FindPath(from, to, Reach, NavFilter.Create(), _path);
        complete = status == PathStatus.Complete;
        if (status < PathStatus.Partial) return [];
        return Array.ConvertAll(_path.Corners.ToArray(), v => (Vector3)v);
    }

    public IReadOnlyList<Vector3> FindPath(Vector3 from, Vector3 to) => FindPath(from, to, out _);

    /// <summary>The closest walkable point, or null when there is none nearby.</summary>
    public Vector3? ClosestPoint(Vector3 point) =>
        _query is not null && _query.FindNearest(point, Reach, NavFilter.Create(), out _, out var nearest) ? (Vector3)nearest : null;

    /// <summary>Outlines the walkable polygons for this frame.</summary>
    public void DebugDraw(Color color)
    {
        if (_mesh is null) return;
        var tiles = new (int X, int Y)[_mesh.GetTiles([])];
        _mesh.GetTiles(tiles);
        var (vertices, counts, areas) = (new List<System.Numerics.Vector3>(), new List<int>(), new List<byte>());
        foreach (var (x, y) in tiles) _mesh.GetPolygons(x, y, vertices, counts, areas);
        var lines = new List<Vector3>();
        var first = 0;
        foreach (var count in counts)
        {
            for (var i = 0; i < count; i++) lines.AddRange([vertices[first + i], vertices[first + (i + 1) % count]]);
            first += count;
        }
        Sandbox.DebugDraw.Lines(lines.ToArray(), color);
    }

    private System.Numerics.Vector3 Reach => new(AgentRadius * 2.1f, AgentRadius * 2.1f, AgentHeight * 1.5f);
}
'''

FILES['OpenCryBridge/Managed/OpenCry.Sandbox/OpenCry.Sandbox.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <!-- Needs the libraries that Scripts/import_sbox.py fetches and builds. -->
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <RootNamespace>Sandbox</RootNamespace>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
    <CopyLocalLockFileAssemblies>true</CopyLocalLockFileAssemblies>
    <SboxEngine>$(MSBuildThisFileDirectory)../../External/sbox/engine</SboxEngine>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../OpenCry.Managed/OpenCry.Managed.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.System/Sandbox.System.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.Layout/Sandbox.Layout.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.Navigation/Sandbox.Navigation.csproj" />
  </ItemGroup>
</Project>
'''

FILES['OpenCryBridge/Managed/OpenCry.Sandbox/Units.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using OpenCry;

namespace Sandbox;

/// <summary>
/// The only place where the two coordinate systems meet. Both are right-handed with Z up.
/// s&amp;box uses inches with X forward and Y left. O3DE uses metres with Y forward and X right.
/// </summary>
public static class Units
{
    public const float MetresPerInch = 0.0254f;

    public static System.Numerics.Vector3 DirectionToO3de(Vector3 v) => new(-v.y, v.x, v.z);
    public static Vector3 DirectionFromO3de(System.Numerics.Vector3 v) => new(v.Y, -v.X, v.Z);

    public static System.Numerics.Vector3 ToO3de(Vector3 v) => DirectionToO3de(v) * MetresPerInch;
    public static Vector3 FromO3de(System.Numerics.Vector3 v) => DirectionFromO3de(v / MetresPerInch);

    // The axis swap is itself a rotation, so a quaternion's axis moves like any direction.
    public static System.Numerics.Quaternion ToO3de(Rotation r) => new(-r.y, r.x, r.z, r.w);
    public static Rotation FromO3de(System.Numerics.Quaternion q) => new(q.Y, -q.X, q.Z, q.W);

    public static Transform FromO3de(in NativeTransform t) => new(FromO3de(t.Position), FromO3de(t.Rotation), t.Scale);

    public static NativeTransform ToO3de(in Transform t) => new()
    {
        Position = ToO3de(t.Position),
        Rotation = ToO3de(t.Rotation),
        // O3DE has one scale per entity. A non-uniform scale becomes its average.
        Scale = (t.Scale.x + t.Scale.y + t.Scale.z) / 3f,
    };
}
'''

FILES['OpenCryBridge/Managed/OpenCry.UI/Channels.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using NativeEngine;

namespace OpenCry.UI;

/// <summary>O3DE input channel names as s&amp;box key codes.</summary>
internal static class Channels
{
    private static readonly Dictionary<string, ButtonCode> Codes = Build();

    public static ButtonCode? Find(string channel) => Codes.TryGetValue(channel, out var code) ? code : null;

    private static Dictionary<string, ButtonCode> Build()
    {
        var codes = new Dictionary<string, ButtonCode>
        {
            ["mouse_button_left"] = ButtonCode.MouseLeft,
            ["mouse_button_right"] = ButtonCode.MouseRight,
            ["mouse_button_middle"] = ButtonCode.MouseMiddle,
            ["mouse_button_other1"] = ButtonCode.MouseBack,
            ["mouse_button_other2"] = ButtonCode.MouseForward,
            ["keyboard_key_escape"] = ButtonCode.KEY_ESCAPE,
            ["keyboard_key_edit_backspace"] = ButtonCode.KEY_BACKSPACE,
            ["keyboard_key_edit_capslock"] = ButtonCode.KEY_CAPSLOCK,
            ["keyboard_key_edit_enter"] = ButtonCode.KEY_ENTER,
            ["keyboard_key_edit_space"] = ButtonCode.KEY_SPACE,
            ["keyboard_key_edit_tab"] = ButtonCode.KEY_TAB,
            ["keyboard_key_modifier_alt_l"] = ButtonCode.KEY_LALT,
            ["keyboard_key_modifier_alt_r"] = ButtonCode.KEY_RALT,
            ["keyboard_key_modifier_ctrl_l"] = ButtonCode.KEY_LCONTROL,
            ["keyboard_key_modifier_ctrl_r"] = ButtonCode.KEY_RCONTROL,
            ["keyboard_key_modifier_shift_l"] = ButtonCode.KEY_LSHIFT,
            ["keyboard_key_modifier_shift_r"] = ButtonCode.KEY_RSHIFT,
            ["keyboard_key_navigation_arrow_down"] = ButtonCode.KEY_DOWN,
            ["keyboard_key_navigation_arrow_left"] = ButtonCode.KEY_LEFT,
            ["keyboard_key_navigation_arrow_right"] = ButtonCode.KEY_RIGHT,
            ["keyboard_key_navigation_arrow_up"] = ButtonCode.KEY_UP,
            ["keyboard_key_navigation_delete"] = ButtonCode.KEY_DELETE,
            ["keyboard_key_navigation_end"] = ButtonCode.KEY_END,
            ["keyboard_key_navigation_home"] = ButtonCode.KEY_HOME,
            ["keyboard_key_navigation_insert"] = ButtonCode.KEY_INSERT,
            ["keyboard_key_navigation_page_down"] = ButtonCode.KEY_PAGEDOWN,
            ["keyboard_key_navigation_page_up"] = ButtonCode.KEY_PAGEUP,
        };
        for (var c = 'A'; c <= 'Z'; c++) codes[$"keyboard_key_alphanumeric_{c}"] = ButtonCode.KEY_A + (c - 'A');
        for (var c = '0'; c <= '9'; c++) codes[$"keyboard_key_alphanumeric_{c}"] = ButtonCode.KEY_0 + (c - '0');
        for (var i = 1; i <= 12; i++) codes[$"keyboard_key_function_F{i:00}"] = ButtonCode.KEY_F1 + (i - 1);
        return codes;
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.UI/NullCommands.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using Sandbox;
using Sandbox.Rendering;
using Sandbox.UI;

namespace OpenCry.UI;

/// <summary>Panels ask for a GPU command list when they are made. PanelPainter draws them, so nothing is recorded.</summary>
internal sealed class NullCommands : PaintCommandList
{
    private readonly Lock _lock = new();
    public override bool Enabled { get; set; }
    public override PaintAttributes Attributes => throw Unsupported();
    internal override Lock SyncRoot => _lock;

    public override void Reset() { }
    public override void InsertList(PaintCommandList list) { }
    public override void ReleaseRenderTarget(RenderTargetHandle target) { }
    internal override void Execute() { }
    internal override void ExecuteOnRenderThread() { }
    internal override int GetCheckpoint() => 0;
    internal override void Rewind(int checkpoint) { }
    internal override T FindResource<T>() => null!;
    internal override void RegisterResource(IResource resource) { }

    public override void Clear(Color color, bool clearColor, bool clearDepth, bool clearStencil) => throw Unsupported();
    public override void DrawQuad(Rect rect, Material material, Color color) => throw Unsupported();
    public override void SetRenderTarget(RenderTargetHandle target) => throw Unsupported();
    internal override void PushRenderTarget() => throw Unsupported();
    internal override void PopRenderTarget() => throw Unsupported();
    internal override RenderTargetHandle GetRenderTarget(string name, int width, int height, ImageFormat colorFormat, ImageFormat depthFormat, MultisampleAmount msaa, int numMips, bool engineOwned) => throw Unsupported();
    internal override PaintAttributes BeginDrawAttributes() => throw Unsupported();
    internal override void DrawQuad(Rect rect, Material material, Color color, PaintAttributes attributes) => throw Unsupported();
    internal override void DrawIndexedInstanced(GpuBuffer indices, Material material, int count, PaintAttributes attributes) => throw Unsupported();
    internal override void DrawText(TextRendering.TextBlock block, Rect rect, TextFlag flags, float angleDegrees) => throw Unsupported();
    internal override void GenerateMipMaps(RenderTargetHandle target, PaintMipmapFilter filter) => throw Unsupported();
    internal override void AddAction(Action action) => throw Unsupported();

    private static NotSupportedException Unsupported() => new("Custom GPU drawing is not available in O3DE panels.");
}
'''

FILES['OpenCryBridge/Managed/OpenCry.UI/OpenCry.UI.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <!-- Runs the s&box panel system inside O3DE. The assembly name matters: the importer opens the panel system's host hooks to it. -->
  <PropertyGroup>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
    <TargetFramework>net10.0</TargetFramework>
    <AssemblyName>OpenCry.UI</AssemblyName>
    <RootNamespace>OpenCry.UI</RootNamespace>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <SatelliteResourceLanguages>en</SatelliteResourceLanguages>
    <CopyLocalLockFileAssemblies>true</CopyLocalLockFileAssemblies>
    <SboxEngine>$(MSBuildThisFileDirectory)../../External/sbox/engine</SboxEngine>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../OpenCry.Sandbox/OpenCry.Sandbox.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.UI/Sandbox.UI.csproj" />
    <ProjectReference Include="$(SboxEngine)/Sandbox.Razor/Sandbox.Razor.csproj" />
    <PackageReference Include="SkiaSharp" Version="4.157.2" />
    <None Include="$(SboxEngine)/../game/core/**" LinkBase="ui" CopyToOutputDirectory="PreserveNewest" />
    <!-- The Linux builds of Skia (BSD-3) and HarfBuzz (MIT). The Windows ones come with the main packages. -->
    <PackageReference Include="SkiaSharp.NativeAssets.Linux.NoDependencies" Version="4.157.2" />
    <PackageReference Include="HarfBuzzSharp.NativeAssets.Linux" Version="14.4.0.202" />
  </ItemGroup>
</Project>
'''

FILES['OpenCryBridge/Managed/OpenCry.UI/PanelComponent.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using Microsoft.AspNetCore.Components.Rendering;
using OpenCry;
using OpenCry.UI;
using Sandbox.Internal;
using Sandbox.UI;

namespace Sandbox;

/// <summary>
/// A panel on the game screen that lives with a script. Write it as a .razor file with
/// "@inherits PanelComponent" and an optional .razor.scss beside it, or override BuildRenderTree.
/// Panel is null until the screen is ready, which can be after OnStart. On a server the script runs and Panel stays null.
/// </summary>
public abstract class PanelComponent : Component
{
    private Panel? _panel;

    public Panel? Panel => _panel;

    internal override void EnabledByHost()
    {
        if (!CreatePanel()) ScriptRuntime.AfterUpdate += WaitForScreen;
    }

    // Levels can start their scripts before the renderer has a screen.
    private void WaitForScreen(double now, float delta)
    {
        if (CreatePanel()) ScriptRuntime.AfterUpdate -= WaitForScreen;
    }

    private bool CreatePanel()
    {
        if (UiHost.Start() is not { } host) return false;
        var panel = new TreePanel(this) { ElementName = GetType().Name.ToLowerInvariant(), Parent = host.Root };
        // The shortest path is the class's own file when it is split over several.
        var file = GetType().GetCustomAttributes(typeof(ClassFileLocationAttribute), true).Cast<ClassFileLocationAttribute>().MinBy(l => l.Path.Length);
        if (file is not null) panel.StyleSheet.Load(BaseFileSystem.NormalizeFilename(file.Path + ".scss"), failSilently: true);
        _panel = panel;
        return true;
    }

    internal override void DisabledByHost()
    {
        ScriptRuntime.AfterUpdate -= WaitForScreen;
        _panel?.Delete(immediate: true);
        _panel = null;
    }

    /// <summary>Redraws the tree now. Needed only for changes that BuildHash does not cover.</summary>
    public void StateHasChanged() => _panel?.StateHasChanged();

    /// <summary>The tree is built again whenever this value changes. Combine what the markup shows.</summary>
    protected virtual int BuildHash() => 0;
    protected virtual void BuildRenderTree(RenderTreeBuilder tree) { }
    protected virtual string GetRenderTreeChecksum() => "";
    protected virtual void OnTreeFirstBuilt() { }
    protected virtual void OnTreeBuilt() { }

    public void SetClass(string name, bool enabled) => _panel?.SetClass(name, enabled);
    public bool HasClass(string name) => _panel?.HasClass(name) == true;

    private sealed class TreePanel(PanelComponent owner) : Panel
    {
        protected override void BuildRenderTree(RenderTreeBuilder tree) => owner?.BuildRenderTree(tree);
        protected override string GetRenderTreeChecksum() => owner?.GetRenderTreeChecksum() ?? "";
        protected override int BuildHash() => owner?.BuildHash() ?? 0;
        protected override void OnAfterTreeRender(bool firstTime)
        {
            if (firstTime) owner.OnTreeFirstBuilt();
            owner.OnTreeBuilt();
        }
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.UI/PanelPainter.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Runtime.CompilerServices;
using Sandbox;
using Sandbox.UI;
using SkiaSharp;
using Topten.RichTextKit;
using RichText = Topten.RichTextKit.TextBlock;
using TextBlock = Sandbox.UI.TextBlock;

namespace OpenCry.UI;

/// <summary>
/// Draws a laid out panel tree with Skia. Covers backgrounds, gradients, images, borders, rounded corners,
/// box shadows, outlines, text with effects, selection, carets, clipping, opacity and transforms.
/// Filters, masks, border images and OnDraw overrides in game code need the GPU painter and are skipped.
/// </summary>
internal sealed class PanelPainter : IDisposable
{
    private SKSurface? _surface;
    private byte[] _pixels = [];
    private byte[] _shown = [];
    private readonly ConditionalWeakTable<byte[], SKImage> _images = [];
    private readonly SKPaint _paint = new() { IsAntialias = true };

    public int Width { get; private set; }
    public int Height { get; private set; }
    public ReadOnlySpan<byte> Pixels => _pixels;

    /// <summary>Returns true when the picture differs from the last one.</summary>
    public bool Paint(RootPanel root, int width, int height)
    {
        if (_surface is null || width != Width || height != Height)
        {
            _surface?.Dispose();
            _surface = SKSurface.Create(new SKImageInfo(width, height, SKColorType.Rgba8888, SKAlphaType.Premul))
                ?? throw new InvalidOperationException($"Could not make a {width}x{height} surface.");
            (Width, Height) = (width, height);
            _pixels = new byte[width * height * 4];
            _shown = [];
        }

        _surface.Canvas.Clear(SKColors.Transparent);
        Draw(_surface.Canvas, root);
        foreach (var overlay in root.FixedOverlays) Draw(_surface.Canvas, overlay);

        var info = new SKImageInfo(width, height, SKColorType.Rgba8888, SKAlphaType.Unpremul);
        unsafe
        {
            fixed (byte* pixels = _pixels)
                if (!_surface.ReadPixels(info, (nint)pixels, info.RowBytes, 0, 0)) throw new InvalidOperationException("Could not read the panels.");
        }
        if (_pixels.AsSpan().SequenceEqual(_shown)) return false;
        if (_shown.Length != _pixels.Length) _shown = new byte[_pixels.Length];
        _pixels.CopyTo(_shown, 0);
        return true;
    }

    private void Draw(SKCanvas canvas, Panel panel)
    {
        if (panel.ComputedStyle is not { } style || !panel.IsVisible) return;
        // A fixed panel is drawn apart from its parents, so it needs their opacity as well.
        var opacity = Math.Clamp(panel.IsFixed ? panel.Opacity : style.Opacity ?? 1, 0, 1);
        if (opacity <= 0) return;

        var saved = canvas.Save();
        // The global matrix takes the screen to the panel, which is what hit tests need. Drawing goes the other way.
        canvas.SetMatrix(panel.GlobalMatrixInverted is { } matrix ? ToSkia(matrix) : SKMatrix.Identity);
        // Opacity covers the panel and everything in it as one picture.
        if (opacity < 1)
        {
            using var layer = new SKPaint { Color = SKColors.White.WithAlpha((byte)(opacity * 255 + 0.5f)) };
            canvas.SaveLayer(layer);
        }

        var box = panel.Box.Rect;
        if (panel.LayoutTree?.IsInlineParticipant != true && box.Width > 0 && box.Height > 0)
        {
            var radii = style.GetBorderRadii(box);
            var outer = Rounded(box, radii);
            Shadows(canvas, style, box, outer, inset: false);
            Background(canvas, panel, style, box, outer);
            Border(canvas, style, box, radii);
            Content(canvas, panel, style);
            var padding = panel.Box.ClipRect;
            Shadows(canvas, style, padding, Rounded(padding, radii.Inner(style.GetBorderWidths(1))), inset: true);
            Outline(canvas, panel, style, box, radii);
        }

        if (panel.HasChildren)
        {
            var clipped = style.Overflow is { } overflow && overflow != OverflowMode.Visible;
            var clip = canvas.Save();
            if (clipped)
                canvas.ClipRoundRect(Rounded(panel.Box.ClipRect, style.GetBorderRadii(box).Inner(style.GetBorderWidths(1))), antialias: true);
            panel.SortRenderChildren();
            foreach (var child in panel._renderChildren ?? [])
                if (!child.IsFixed) Draw(canvas, child);
            canvas.RestoreToCount(clip);
        }
        canvas.RestoreToCount(saved);
    }

    // ---- Boxes ---------------------------------------------------------------------------

    private void Background(SKCanvas canvas, Panel panel, Styles style, Rect box, SKRoundRect shape)
    {
        if (style.BackgroundColor is { a: > 0 } color) canvas.DrawRoundRect(shape, Fill(color));

        var gradient = style.BackgroundGradient;
        if (!gradient.ColorOffsets.IsDefaultOrEmpty)
        {
            using var shader = Gradient(gradient, box);
            var paint = Fill(style.BackgroundTint ?? Color.White);
            paint.Shader = shader;
            canvas.DrawRoundRect(shape, paint);
            paint.Shader = null;
        }
        else if (style.BackgroundImage is { } texture && texture != Texture.Invalid) Image(canvas, panel, style, texture, box, shape, Length.Auto);
    }

    private void Image(SKCanvas canvas, Panel panel, Styles style, Texture texture, Rect box, SKRoundRect shape, Length fit)
    {
        if (!texture.IsValid() || Load(texture) is not { } image) return;
        static Length Or(Length? value, Length other) => value is { } v && v.Unit != LengthUnit.Undefined ? v : other;
        var tile = ImageRect.Calculate(new ImageRect.Input
        {
            Image = texture,
            PanelRect = new Rect(Vector2.Zero, box.Size),
            ScaleToScreen = panel.ScaleToScreen,
            DefaultSize = fit,
            ImageSizeX = Or(style.BackgroundSizeX, fit),
            ImageSizeY = Or(style.BackgroundSizeY, fit),
            ImagePositionX = style.BackgroundPositionX,
            ImagePositionY = style.BackgroundPositionY,
        }).Rect;
        if (tile.z <= 0 || tile.w <= 0) return;

        var saved = canvas.Save();
        canvas.ClipRoundRect(shape, antialias: true);
        var sampling = style.ImageRendering == ImageRendering.Point
            ? new SKSamplingOptions(SKFilterMode.Nearest)
            : new SKSamplingOptions(SKFilterMode.Linear, SKMipmapMode.Linear);
        var tint = style.BackgroundTint ?? Color.White;
        using var filter = tint == Color.White ? null : SKColorFilter.CreateBlendMode(ToSkia(tint), SKBlendMode.Modulate);
        var paint = Fill(Color.White);
        paint.ColorFilter = filter;

        var repeat = style.BackgroundRepeat ?? BackgroundRepeat.Repeat;
        var (acrossX, acrossY) = (repeat is BackgroundRepeat.Repeat or BackgroundRepeat.RepeatX, repeat is BackgroundRepeat.Repeat or BackgroundRepeat.RepeatY);
        var matrix = SKMatrix.CreateScale(tile.z / image.Width, tile.w / image.Height)
            .PostConcat(SKMatrix.CreateTranslation(box.Left + tile.x, box.Top + tile.y));
        using var shader = image.ToShader(acrossX ? SKShaderTileMode.Repeat : SKShaderTileMode.Decal,
            acrossY ? SKShaderTileMode.Repeat : SKShaderTileMode.Decal, sampling, matrix);
        paint.Shader = shader;
        canvas.DrawRect(ToSkia(box), paint);
        (paint.Shader, paint.ColorFilter) = (null, null);
        canvas.RestoreToCount(saved);
    }

    /// <summary>Pixels are decoded once and kept as long as the texture keeps them.</summary>
    private SKImage? Load(Texture texture)
    {
        if (texture.InitialPixels is not { } pixels) return null;
        if (_images.TryGetValue(pixels, out var known)) return known;
        var type = texture.ImageFormat switch
        {
            ImageFormat.RGBA8888 => SKColorType.Rgba8888,
            ImageFormat.BGRA8888 => SKColorType.Bgra8888,
            _ => SKColorType.Unknown,
        };
        var info = new SKImageInfo(texture.Width, texture.Height, type, SKAlphaType.Unpremul);
        if (type == SKColorType.Unknown || pixels.Length < info.BytesSize) return null;
        var image = SKImage.FromPixelCopy(info, pixels);
        _images.Add(pixels, image);
        return image;
    }

    private void Border(SKCanvas canvas, Styles style, Rect box, in BorderRadii radii)
    {
        var width = style.GetBorderWidths(1); // left, top, right, bottom
        if (width.x <= 0 && width.y <= 0 && width.z <= 0 && width.w <= 0) return;
        Color left = style.BorderLeftColor ?? default, top = style.BorderTopColor ?? default;
        Color right = style.BorderRightColor ?? default, bottom = style.BorderBottomColor ?? default;
        var inside = new Rect(box.Left + width.x, box.Top + width.y, MathF.Max(0, box.Width - width.x - width.z), MathF.Max(0, box.Height - width.y - width.w));
        var (outer, inner) = (Rounded(box, radii), Rounded(inside, radii.Inner(width)));

        if (left == top && top == right && right == bottom)
        {
            if (left.a > 0) canvas.DrawRoundRectDifference(outer, inner, Fill(left));
            return;
        }
        // Each side is the ring cut along the lines that join the outer and inner corners.
        Side(left, box.TopLeft, inside.TopLeft, inside.BottomLeft, box.BottomLeft);
        Side(top, box.TopRight, inside.TopRight, inside.TopLeft, box.TopLeft);
        Side(right, box.BottomRight, inside.BottomRight, inside.TopRight, box.TopRight);
        Side(bottom, box.BottomLeft, inside.BottomLeft, inside.BottomRight, box.BottomRight);

        void Side(Color color, Vector2 a, Vector2 b, Vector2 c, Vector2 d)
        {
            if (color.a <= 0) return;
            using var builder = new SKPathBuilder();
            builder.MoveTo(a.x, a.y);
            builder.LineTo(b.x, b.y);
            builder.LineTo(c.x, c.y);
            builder.LineTo(d.x, d.y);
            builder.Close();
            using var part = builder.Detach();
            var saved = canvas.Save();
            canvas.ClipPath(part, antialias: true);
            canvas.DrawRoundRectDifference(outer, inner, Fill(color));
            canvas.RestoreToCount(saved);
        }
    }

    private void Outline(SKCanvas canvas, Panel panel, Styles style, Rect box, in BorderRadii radii)
    {
        var width = style.OutlineWidth?.GetPixels(1) ?? 0;
        if (width <= 0 || style.OutlineColor is not { a: > 0 } color) return;
        var offset = style.OutlineOffset?.GetPixels(1) ?? 0;
        canvas.DrawRoundRectDifference(Rounded(box.Grow(offset + width), radii.Grow(offset + width)), Rounded(box.Grow(offset), radii.Grow(offset)), Fill(color));
    }

    private void Shadows(SKCanvas canvas, Styles style, Rect box, SKRoundRect shape, bool inset)
    {
        if (style.BoxShadow is not { Count: > 0 } shadows) return;
        // The first shadow in the list is on top.
        for (var i = shadows.Count - 1; i >= 0; i--)
        {
            var shadow = shadows[i];
            if (shadow.Inset != inset || shadow.Color.a <= 0) continue;
            var saved = canvas.Save();
            canvas.ClipRoundRect(shape, inset ? SKClipOperation.Intersect : SKClipOperation.Difference, antialias: true);
            using var blur = shadow.Blur > 0 ? SKMaskFilter.CreateBlur(SKBlurStyle.Normal, shadow.Blur * 0.5f) : null;
            var paint = Fill(shadow.Color);
            paint.MaskFilter = blur;
            using var moved = new SKRoundRect(shape);
            var grow = inset ? -shadow.Spread : shadow.Spread;
            moved.Inflate(grow, grow);
            moved.Offset(shadow.OffsetX, shadow.OffsetY);
            if (inset)
            {
                // The shadow comes from a frame around the box that is larger than any blur or offset.
                var reach = shadow.Blur * 2 + MathF.Abs(shadow.OffsetX) + MathF.Abs(shadow.OffsetY) + MathF.Abs(shadow.Spread) + 1;
                using var frame = new SKRoundRect(ToSkia(box.Grow(reach)));
                canvas.DrawRoundRectDifference(frame, moved, paint);
            }
            else canvas.DrawRoundRect(moved, paint);
            paint.MaskFilter = null;
            canvas.RestoreToCount(saved);
        }
    }

    // ---- Content -------------------------------------------------------------------------

    private void Content(SKCanvas canvas, Panel panel, Styles style)
    {
        if (panel is Label words && words._textBlock is { } text)
        {
            if (text.BlockSize == default && !string.IsNullOrEmpty(text.Text)) text.SizeFinalized(words.Box.RectInner.Width, words.Box.RectInner.Height);
            if (BlockOf(text) is { } block && !string.IsNullOrEmpty(text.Text))
                Text(canvas, text, block, BlockOrigin(text, style, TextLayoutRect(words)));
        }
        else if (panel is Sandbox.UI.Image { Texture: { } texture })
        {
            var fit = style.ObjectFit switch
            {
                ObjectFit.Contain => Length.Contain,
                ObjectFit.Cover => Length.Cover,
                ObjectFit.Fill => Length.Percent(100)!.Value,
                _ => Length.Auto,
            };
            Image(canvas, panel, style, texture, panel.Box.Rect, Rounded(panel.Box.Rect, style.GetBorderRadii(panel.Box.Rect)), fit);
        }
        else if (panel is TextEntry { HasFocus: true } entry)
        {
            var label = LabelOf(entry);
            label.ShouldDrawSelection = true;
            if (label.HasSelection() || RealTime.NowDouble % 1.0 > 0.5) return;
            var caret = Rect.Intersect(label.GetCaretRect(entry.CaretPosition), entry.Box.RectInner);
            if (caret.Height > 0)
                canvas.DrawRect(MathF.Floor(caret.Left), caret.Top, MathF.Max(1, panel.ScaleToScreen), caret.Height, Fill(style.CaretColor ?? style.FontColor ?? Color.White));
        }
    }

    private void Text(SKCanvas canvas, TextBlock text, RichText block, Vector2 origin)
    {
        foreach (var line in block.Lines)
            foreach (var run in line.Runs)
            {
                if (run.RunKind == FontRunKind.TrailingWhitespace) continue;
                if (run.Style.BackgroundColor.Alpha > 0 && run.RunKind == FontRunKind.Normal)
                    canvas.DrawRect(origin.x + run.XCoord, origin.y + line.YCoord, run.Width, line.Height, Fill(run.Style.BackgroundColor));
                foreach (var effect in run.Style.TextEffects ?? [])
                {
                    var paint = Fill(effect.Color);
                    using var blur = effect.BlurSize > 0 ? SKMaskFilter.CreateBlur(SKBlurStyle.Normal, effect.BlurSize) : null;
                    paint.MaskFilter = blur;
                    if (effect.Width > 0) (paint.Style, paint.StrokeWidth, paint.StrokeJoin) = (SKPaintStyle.StrokeAndFill, effect.Width, SKStrokeJoin.Round);
                    Glyphs(canvas, run, origin + new Vector2(effect.Offset.X, effect.Offset.Y), paint);
                    (paint.MaskFilter, paint.Style) = (null, SKPaintStyle.Fill);
                }
            }

        if (text.ShouldDrawSelection && text.SelectionStart != text.SelectionEnd)
        {
            var (from, to) = (Math.Min(text.SelectionStart, text.SelectionEnd), Math.Max(text.SelectionStart, text.SelectionEnd));
            for (var i = from; i < to; i++)
            {
                Rect a = text.CaretRect(i), b = text.CaretRect(i + 1);
                if (b.Left > a.Left && b.Top == a.Top)
                    canvas.DrawRect(origin.x + block.MeasuredPadding.Left + a.Left, origin.y + a.Top, b.Left - a.Left, a.Height, Fill(text.SelectionColor));
            }
        }

        foreach (var line in block.Lines)
            foreach (var run in line.Runs)
            {
                if (run.RunKind == FontRunKind.TrailingWhitespace) continue;
                var paint = Fill(run.Style.TextColor);
                Glyphs(canvas, run, origin, paint);
                Decorations(canvas, run, line, origin);
            }
    }

    private static void Glyphs(SKCanvas canvas, FontRun run, Vector2 origin, SKPaint paint)
    {
        if (run.RunKind == FontRunKind.Tabs || run.Glyphs.Length == 0 || run.Typeface is null) return;
        using var font = new SKFont(run.Typeface, run.Style.FontSize) { Subpixel = true, Edging = SKFontEdging.Antialias, Hinting = SKFontHinting.None };
        using var builder = new SKTextBlobBuilder();
        builder.AddPositionedRun(run.Glyphs.AsSpan(), font, run.GlyphPositions.AsSpan());
        using var blob = builder.Build();
        if (blob is not null) canvas.DrawText(blob, origin.x, origin.y, paint);
    }

    private void Decorations(SKCanvas canvas, FontRun run, TextLine line, Vector2 origin)
    {
        var baseline = origin.y + line.YCoord + line.BaseLine;
        var thickness = MathF.Max(1, run.Style.FontSize / 14);
        var paint = Fill(run.Style.UnderlineColor ?? run.Style.TextColor);
        if (run.Style.Underline != UnderlineStyle.None)
            canvas.DrawRect(origin.x + run.XCoord, baseline + thickness * 1.5f, run.Width, thickness, paint);
        if (run.Style.StrikeThrough != StrikeThroughStyle.None)
            canvas.DrawRect(origin.x + run.XCoord, baseline - run.Style.FontSize * 0.3f, run.Width, thickness, paint);
    }

    // The panel system keeps these to itself, since its own painter is the only expected reader.
    [UnsafeAccessor(UnsafeAccessorKind.Field, Name = "Block")] private static extern ref RichText? BlockOf(TextBlock text);
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_Label")] private static extern Label LabelOf(TextEntry entry);
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "GetBlockOrigin")] private static extern Vector2 BlockOrigin(TextBlock text, Styles style, Rect rect);
    [UnsafeAccessor(UnsafeAccessorKind.Method, Name = "get_TextLayoutRect")] private static extern Rect TextLayoutRect(Label label);

    // ---- Conversions ---------------------------------------------------------------------

    private static SKShader Gradient(in GradientInfo info, Rect box)
    {
        var count = info.ColorOffsets.Length;
        var (colors, stops) = (new SKColorF[count], new float[count]);
        var size = box.Size;
        var centre = new SKPoint(box.Left + info.OffsetX.GetPixels(size.x), box.Top + info.OffsetY.GetPixels(size.y));

        SKPoint start = default, end = default;
        var length = 1f;
        var radius = Vector2.One;
        if (info.GradientType == GradientInfo.GradientTypes.Linear)
        {
            // CSS: the line runs through the centre and is long enough for the corners to get the end colours.
            var direction = info.Corner switch
            {
                GradientInfo.Corners.TopLeft => new Vector2(-size.y, -size.x),
                GradientInfo.Corners.TopRight => new Vector2(size.y, -size.x),
                GradientInfo.Corners.BottomLeft => new Vector2(-size.y, size.x),
                GradientInfo.Corners.BottomRight => new Vector2(size.y, size.x),
                _ => new Vector2(MathF.Sin(info.Angle), MathF.Cos(info.Angle)),
            };
            direction = direction.Normal;
            length = MathF.Abs(direction.x) * size.x + MathF.Abs(direction.y) * size.y;
            var middle = box.Center;
            (start, end) = (ToPoint(middle - direction * length / 2), ToPoint(middle + direction * length / 2));
        }
        else if (info.GradientType != GradientInfo.GradientTypes.Conic)
        {
            radius = Radius(info, new Vector2(centre.X - box.Left, centre.Y - box.Top), size);
            length = radius.x;
        }

        for (var i = 0; i < count; i++)
        {
            var stop = info.ColorOffsets[i];
            colors[i] = new SKColorF(stop.color.r, stop.color.g, stop.color.b, stop.color.a);
            stops[i] = stop.offset is { } offset ? stop.offsetIsPixels ? offset / MathF.Max(length, 1e-3f) : offset : float.NaN;
        }
        FillStops(stops);

        return info.GradientType switch
        {
            GradientInfo.GradientTypes.Linear => SKShader.CreateLinearGradient(start, end, colors, SKColorSpace.CreateSrgb(), stops, SKShaderTileMode.Clamp),
            GradientInfo.GradientTypes.Conic => SKShader.CreateSweepGradient(centre, colors, SKColorSpace.CreateSrgb(), stops,
                SKMatrix.CreateRotation(info.Angle - MathF.PI / 2, centre.X, centre.Y)),
            _ => SKShader.CreateRadialGradient(centre, MathF.Max(radius.x, 1e-3f), colors, SKColorSpace.CreateSrgb(), stops, SKShaderTileMode.Clamp,
                SKMatrix.CreateScale(1, radius.y / MathF.Max(radius.x, 1e-3f), centre.X, centre.Y)),
        };
    }

    private static Vector2 Radius(in GradientInfo info, Vector2 at, Vector2 size)
    {
        var far = new Vector2(MathF.Max(at.x, size.x - at.x), MathF.Max(at.y, size.y - at.y));
        var near = new Vector2(MathF.Min(at.x, size.x - at.x), MathF.Min(at.y, size.y - at.y));
        var closest = info.SizeMode is GradientInfo.RadialSizeMode.ClosestSide or GradientInfo.RadialSizeMode.ClosestCorner;
        var side = closest ? near : far;
        var corner = info.SizeMode is GradientInfo.RadialSizeMode.ClosestCorner or GradientInfo.RadialSizeMode.FarthestCorner;
        if (info.Circle) return new Vector2(corner ? side.Length : closest ? MathF.Min(side.x, side.y) : MathF.Max(side.x, side.y));
        return corner ? side * MathF.Sqrt(2) : side;
    }

    /// <summary>Stops without a position are spread between their neighbours, and none goes backwards.</summary>
    internal static void FillStops(float[] stops)
    {
        if (stops.Length == 0) return;
        if (float.IsNaN(stops[0])) stops[0] = 0;
        if (float.IsNaN(stops[^1])) stops[^1] = 1;
        for (var i = 1; i < stops.Length; i++)
        {
            if (float.IsNaN(stops[i]))
            {
                var next = i;
                while (float.IsNaN(stops[next])) next++;
                stops[i] = stops[i - 1] + (stops[next] - stops[i - 1]) / (next - i + 1);
            }
            stops[i] = MathF.Max(stops[i], stops[i - 1]);
        }
    }

    private SKPaint Fill(Color color) { _paint.Color = ToSkia(color); return _paint; }
    private SKPaint Fill(SKColorF color) { _paint.ColorF = color; return _paint; }

    private static SKRoundRect Rounded(Rect rect, in BorderRadii radii)
    {
        var shape = new SKRoundRect();
        shape.SetRectRadii(ToSkia(rect), [ToPoint(radii.TopLeft), ToPoint(radii.TopRight), ToPoint(radii.BottomRight), ToPoint(radii.BottomLeft)]);
        return shape;
    }

    private static SKMatrix ToSkia(Matrix matrix)
    {
        System.Numerics.Matrix4x4 m = matrix; // row vectors, so translation is in the last row
        return new SKMatrix(m.M11, m.M21, m.M41, m.M12, m.M22, m.M42, m.M14, m.M24, m.M44);
    }

    private static SKRect ToSkia(Rect rect) => new(rect.Left, rect.Top, rect.Right, rect.Bottom);
    private static SKPoint ToPoint(Vector2 v) => new(v.x, v.y);
    private static SKColor ToSkia(Color color)
    {
        static byte Byte(float v) => (byte)(Math.Clamp(v, 0, 1) * 255 + 0.5f);
        return new SKColor(Byte(color.r), Byte(color.g), Byte(color.b), Byte(color.a));
    }

    public void Dispose()
    {
        _surface?.Dispose();
        _paint.Dispose();
    }
}
'''

FILES['OpenCryBridge/Managed/OpenCry.UI/UiHost.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
using System.Reflection;
using System.Text.Json;
using System.Text.Json.Serialization;
using NativeEngine;
using Sandbox;
using Sandbox.Internal;
using Sandbox.Tasks;
using Sandbox.UI;
using SkiaSharp;

namespace OpenCry.UI;

/// <summary>
/// Runs the s&amp;box panel system for the game screen. It starts with the first panel, feeds it O3DE input and
/// time, and hands the finished picture to the engine, which shows it through LyShine.
/// </summary>
internal sealed class UiHost : IUIContext, IDisposable
{
    private const double PaintInterval = 1 / 30.0;
    private const float DesignHeight = 1080; // panel sizes are written for this height, as in s&box

    private static UiHost? _current;

    private readonly AggregateFileSystem _files = new();
    private readonly Dictionary<(string, DateTime), WeakReference<Texture>> _textures = [];
    private readonly PanelPainter _painter = new();
    private readonly UISurface _surface;
    private readonly HashSet<string> _held = [], _repeating = [];
    private Assembly? _scripts;
    private string? _mounted;
    private double _painted = double.NegativeInfinity;
    private long _paintClock;
    private ulong _frame;
    private bool _shown;
    private InputCapture _captured;
    private Panel? _focus;
    private (double Time, Vector2 Position, int Count) _click;

    public TypeLibrary TypeLibrary { get; }
    public BaseFileSystem FileMount => _files;
    public UISystem UISystem => _surface.System;
    public Panel Root => _surface.Root;

    /// <summary>Null when there is no screen.</summary>
    public static UiHost? Start() => _current ??= Engine.Screen is { } screen ? new UiHost(screen) : null;

    private UiHost(in ScreenInfo screen)
    {
        ThreadSafe.MarkMainThread();
        SyncContext.Init();
        var json = new JsonSerializerOptions { NumberHandling = JsonNumberHandling.AllowReadingFromString, PropertyNameCaseInsensitive = true, ReadCommentHandling = JsonCommentHandling.Skip };
        BaseFileSystem.JsonSerializerOptions = json;
        UIContext.GetCurrent = UIContext.GetGame = UIContext.GetMenu = () => this;
        UIHost.CreateCommands = _ => new NullCommands();
        UIHost.FrameCount = () => _frame;
        UIHost.JsonOptions = () => json;
        UIHost.ScreenSize = () => _surface?.Size ?? new Vector2(1920, 1080);
        UIHost.MousePosition = () => _surface?.MousePosition ?? default;
        TextureServices.FileSystem = () => _files;
        TextureServices.Load = TextureServices.TryLoad = Load;
        TextureServices.LoadResource = (id, warn) => Load(_files, id.Path, warn);
        TextureServices.LoadCompiled = (path, _) => Load(_files, path, true);

        _files.Mount(new LocalFileSystem(Path.Combine(ScriptRuntime.RuntimeDirectory, "ui")));
        TypeLibrary = new TypeLibrary(typeof(Panel));
        SetScripts(ScriptRuntime.Scripts);
        FontManager.Instance.LoadAll(_files, isMenu: true);

        _surface = new UISurface { Size = new Vector2(screen.Width, screen.Height), MouseInside = false };
        _surface.Root.ElementName = "rootpanel"; // the name the default styles are written for
        Sandbox.Diagnostics.Logging.OnMessage += Forward;
        ScriptRuntime.ScriptsChanged += ScriptsChanged;
        ScriptRuntime.AfterUpdate += Frame;
        Engine.InputChanged += Input;
        Engine.TextEntered += Text;
    }

    private void ScriptsChanged(Assembly? scripts)
    {
        if (scripts is null) Dispose();
        else SetScripts(scripts);
    }

    /// <summary>Panels are found by tag name, so the library follows the script code.</summary>
    private void SetScripts(Assembly? scripts)
    {
        if (_scripts is not null) TypeLibrary.RemoveAssembly(_scripts);
        _scripts = scripts;
        if (scripts is not null) TypeLibrary.AddAssembly(scripts, true);
        if (ScriptRuntime.ScriptDirectory is { } directory && directory != _mounted)
        {
            _files.Mount(new LocalFileSystem(directory));
            _mounted = directory;
        }
    }

    /// <summary>What the panel system reports, such as a mistake in a stylesheet, belongs in the engine log.</summary>
    private static void Forward(LogEvent message)
    {
        if (message.Level == LogLevel.Error) Log.Error(message.Message);
        else if (message.Level == LogLevel.Warn) Log.Warning(message.Message);
        else if (message.Level == LogLevel.Info) Log.Info(message.Message);
    }

    // ---- Frame ---------------------------------------------------------------------------

    private void Frame(double now, float delta)
    {
        if (Engine.Screen is not { } screen) return;
        _frame++;
        Panel.PaintClock++;
        RealTime.Update(now);
        Time.Update(now, delta);
        PanelRealTime.Update();
        FileWatch.Tick();
        SyncContext.MainThread?.ProcessQueue();
        MainThread.RunQueues();
        Sandbox.Diagnostics.Logging.PushQueuedMessages();
        TextRendering.Tick();

        var size = new Vector2(screen.Width, screen.Height);
        var resized = _surface.Size != size;
        _surface.Size = size;
        _surface.Scale = screen.Height / DesignHeight;
        _surface.MouseMoved(new Vector2(screen.CursorX, screen.CursorY) * size);

        var system = _surface.System;
        system.TickPanels();
        system.TickSurfaceInput(_surface.MouseInside);
        system.PreLayout();
        system.RunDeferredDeletion();
        system.Layout();
        system.PostLayout();
        system.RunDeferredDeletion();

        Capture(system.CurrentFocus);

        if (!resized && now >= _painted && now - _painted < PaintInterval) return;
        var changed = _surface.Root.PaintChangedAt;
        // Carets and moving pictures change without a new layout.
        if (!resized && changed == _paintClock && _focus is null && _shown) return;
        (_painted, _paintClock) = (now, changed);
        if (_surface.Root.ChildrenCount == 0)
        {
            Hide();
            return;
        }
        if (_painter.Paint(_surface.Root, screen.Width, screen.Height) || !_shown)
            _shown = Engine.ShowOverlay(_painter.Pixels, screen.Width, screen.Height);
    }

    private void Hide()
    {
        if (_shown) Engine.ShowOverlay([], 0, 0);
        _shown = false;
    }

    // ---- Input ---------------------------------------------------------------------------

    /// <summary>
    /// The rules of s&amp;box. A panel that takes clicks brings the cursor. A press goes to the panel under the cursor, or
    /// to the game when there is none. Keys go to the panel that has the focus, or to the game.
    /// </summary>
    private void Capture(Panel? focus)
    {
        if (focus is not { AcceptsFocus: true, IsVisible: true, ButtonInput: not PanelInputType.Game }) focus = null;
        if (focus != _focus)
        {
            // A key that is still down from before repeats, and its text is not meant for the new panel.
            _repeating.Clear();
            _repeating.UnionWith(_held.Where(channel => !channel.StartsWith("mouse_")));
            _focus = focus;
        }
        var captured = focus is null ? InputCapture.None : InputCapture.Keyboard;
        if (_surface.MouseInside = _surface.Root.WantsMouseInput())
        {
            captured |= InputCapture.Cursor;
            if (_surface.Hovered is IPanel { WantsPointerEvents: true, ButtonInput: not PanelInputType.Game }) captured |= InputCapture.Mouse;
        }
        if (captured != _captured) Engine.CaptureInput(_captured = captured);
    }

    private void Input(string channel, float value)
    {
        var down = value > 0;
        if (channel == "mouse_delta_z")
        {
            if (value != 0) _surface.SetMouseWheel(new Vector2(0, -Math.Sign(value)), Modifiers);
            return;
        }
        if (Channels.Find(channel) is not { } code) return;
        if (down ? !_held.Add(channel) : !_held.Remove(channel)) return;
        // Releases always go through, so nothing stays pressed after the focus or the cursor went away.
        if (!channel.StartsWith("mouse_"))
        {
            if (!down) _repeating.Remove(channel);
            else if (!channel.StartsWith("keyboard_key_modifier_")) _repeating.Clear(); // only the last key repeats
            if (!down || _focus is not null) _surface.SetKey(code, down, Modifiers);
            return;
        }
        if (down && !_surface.MouseInside) return;
        if (down)
        {
            BasePopup.CloseAll(_surface.Hovered);
            var again = ScriptRuntime.Now - _click.Time is >= 0 and < 0.4 && _click.Position.Distance(_surface.MousePosition) < 6;
            _click = (ScriptRuntime.Now, _surface.MousePosition, again ? _click.Count + 1 : 1);
        }
        _surface.SetMouseButton(code, down, Modifiers, _click.Count);
        if (down && code == ButtonCode.MouseLeft)
        {
            if (_click.Count == 2) _surface.SetDoubleClick(MouseButtons.Left);
            if (_click.Count == 3) _surface.SetTripleClick(MouseButtons.Left);
        }
    }

    private void Text(string text)
    {
        // Control characters arrive as keys.
        if (_focus is not null && _repeating.Count == 0) _surface.TypeText(string.Concat(text.Where(c => !char.IsControl(c))));
    }

    private KeyboardModifiers Modifiers
    {
        get
        {
            bool Either(string key) => _held.Contains($"keyboard_key_modifier_{key}_l") || _held.Contains($"keyboard_key_modifier_{key}_r");
            return (Either("ctrl") ? KeyboardModifiers.Ctrl : 0) | (Either("shift") ? KeyboardModifiers.Shift : 0) | (Either("alt") ? KeyboardModifiers.Alt : 0);
        }
    }

    // ---- Images --------------------------------------------------------------------------

    /// <summary>PNG, JPEG, WebP, GIF (first frame) and SVG files from the script folder. Nothing is fetched from the web.</summary>
    private Texture? Load(BaseFileSystem? files, string path, bool warn)
    {
        files ??= _files;
        var file = path.Split('?')[0].Replace('\\\\', '/').TrimStart('/');
        try
        {
            if (file.Contains("://") || !files.FileExists(file))
            {
                if (warn) Log.Warning($"Panel image not found: {path}");
                return null;
            }
            var key = (path, files.GetFullPath(file) is { } full ? File.GetLastWriteTimeUtc(full) : default);
            if (_textures.TryGetValue(key, out var known) && known.TryGetTarget(out var texture) && texture.IsValid) return texture;
            texture = Decode(files, file);
            if (texture is not null) _textures[key] = new(texture);
            else if (warn) Log.Warning($"Panel image could not be read: {path}");
            return texture;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or FormatException)
        {
            if (warn) Log.Warning($"Panel image could not be read: {path}. {e.Message}");
            return null;
        }
    }

    private static Texture? Decode(BaseFileSystem files, string file)
    {
        if (file.EndsWith(".svg", StringComparison.OrdinalIgnoreCase)) return Texture.RenderSvg(files.ReadAllText(file), null, null, null);
        using var bitmap = SKBitmap.Decode(files.ReadAllBytes(file).ToArray());
        if (bitmap is null) return null;
        using var pixels = new SKBitmap(new SKImageInfo(bitmap.Width, bitmap.Height, SKColorType.Rgba8888, SKAlphaType.Unpremul));
        return bitmap.CopyTo(pixels, SKColorType.Rgba8888) ? Texture.Create(pixels.Width, pixels.Height).WithData(pixels.Bytes).Finish() : null;
    }

    public void Dispose()
    {
        Sandbox.Diagnostics.Logging.OnMessage -= Forward;
        ScriptRuntime.ScriptsChanged -= ScriptsChanged;
        ScriptRuntime.AfterUpdate -= Frame;
        Engine.InputChanged -= Input;
        Engine.TextEntered -= Text;
        Hide();
        if (_captured != InputCapture.None) Engine.CaptureInput(InputCapture.None);
        _surface.Dispose();
        _painter.Dispose();
        _files.Dispose();
        _current = null;
    }
}
'''

FILES['OpenCryBridge/Managed/OpenGraph.Metadata/Metadata.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
//
// Open metadata contracts that let the MIT-licensed s&box sources compile without the
// closed "Facepunch.ActionGraphs" package.
//
// This file was written from the names the public MIT sources refer to. Nothing in it comes
// from the closed package. It carries metadata only: there is no graph compiler or runtime
// here, so visual graphs do not run. In O3DE, Script Canvas is the visual language.
//
// The namespace has to match the "using" lines in the imported sources.
namespace Facepunch.ActionGraphs;

/// <summary>Marks a method without side effects.</summary>
public interface IPureAttribute;

/// <summary>Marks a method with side effects.</summary>
public interface IImpureAttribute;

/// <summary>Marks the parameter that receives the object a graph runs on.</summary>
public interface ITargetAttribute;

/// <summary>Marks a parameter edited in an inspector and never wired as an input.</summary>
public interface IPropertyAttribute;

/// <summary>Marks types whose instances are always serialized separately.</summary>
public interface IExposeWhenCachedAttribute;

/// <summary>Describes a method that can be shown as a node.</summary>
public interface INodeAttribute
{
    string Identifier { get; }
    bool DefaultInputSignal => true;
    bool DefaultOutputSignal => true;
    bool InheritAsync => false;
}

// Display metadata.
public interface ITitleAttribute { string Value { get; } }
public interface IDescriptionAttribute { string Value { get; } }
public interface IGroupAttribute { string Value { get; } }
public interface IIconAttribute { string Value { get; } }

/// <summary>Base for the obsolete node attributes that still appear in the sources.</summary>
[AttributeUsage(AttributeTargets.Method)]
public class NodeAttribute(string identifier) : Attribute, INodeAttribute
{
    public string Identifier { get; } = identifier;
}

/// <summary>Placeholder: type exposure tables name this enum. No values are consumed.</summary>
public enum AssignmentKind { Assign }

/// <summary>Names a parameter type that accepts one of several alternatives.</summary>
public abstract class Either
{
    private protected Either() { }

    public static bool IsEitherType(Type type) => type != typeof(Either) && typeof(Either).IsAssignableFrom(type);

    /// <summary>Lists the alternatives, flattening nested ones.</summary>
    public static IReadOnlyList<Type> Unwrap(Type type) =>
        IsEitherType(type) ? [.. type.GetGenericArguments().SelectMany(Unwrap)] : [type];
}

public sealed class Either<T1, T2> : Either;
'''

FILES['OpenCryBridge/Managed/OpenGraph.Metadata/OpenGraph.Metadata.csproj'] = '''
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <AssemblyName>OpenGraph.Metadata</AssemblyName>
    <RootNamespace>Facepunch.ActionGraphs</RootNamespace>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>
</Project>
'''

FILES['OpenCryBridge/README.md'] = '''
# OpenCryBridge

C# scripting with hot reload for Open 3D Engine, joined to the MIT-licensed s&box libraries.
O3DE owns the world. CryCommon, the CryEngine-derived layer that ships in O3DE, handles logging,
console commands and variables. LyShine, O3DE's CryEngine-derived UI layer, shows the C# panels.
Source 2, CryEngine itself and closed packages are not used.

## Install

You need O3DE, Python 3, Git, and the .NET 10 SDK or newer.

Copy the folders `OpenCryBridge` and `OpenCryBridgeUi` into the `Gems` folder of O3DE, or keep them
side by side anywhere else. No O3DE file is changed. Then:

```bash
cd ~/o3de/Gems/OpenCryBridge
python3 Scripts/setup.py --engine ~/o3de --project ~/MyGame
```

This builds the C# side, registers and enables both Gems, and copies the samples to
`<project>/Scripts/CSharp`. Run it again on each computer: the C# build output is not in Git.

Rebuild your project. In the Editor, add **C# Script** to an entity and set **Class** to one of:

| Class | What it shows |
|---|---|
| `Spinner`, `Door` | movement and input |
| `Guard` | walks to a target around obstacles (needs static PhysX colliders as ground) |
| `Hud` | s&box panel in Razor and SCSS: health bar, menu on Tab, text entry |

Save a script or stylesheet while the game runs and it reloads, keeping its state. If it does not
compile, the old version keeps running and the error is logged.

```csharp
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;
    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
```

```razor
@inherits PanelComponent
<root><button onclick=@(() => Clicks++)>Clicked @Clicks times</button></root>
@code { int Clicks { get; set; }  protected override int BuildHash() => Clicks; }
```

```csharp
var enemy = GameObject.Create("Enemy", new Vector3(100, 0, 0));   // inches, X forward, as in s&box
var navigation = new Navigation();
navigation.Build(BBox.FromPositionAndSize(WorldPosition, 4000));  // reads static PhysX colliders
var path = navigation.FindPath(WorldPosition, enemy.WorldPosition);
DebugDraw.Path(path, Color.Yellow);

[ConsoleCommand("hurt")] static void Hurt(int amount = 10) { }    // in the Editor's console and in the game's (key ~)
```

To start a script switched off, add the property `Enabled` with the value `false`.

Only want C#? `setup.py --without-sbox` leaves the s&box libraries out. Scripts then derive from
`Behaviour`, mark members `[Exposed]`, and use O3DE units directly.

**Scripts are trusted code.** They run with the full rights of the game. Do not load scripts from
people you do not trust.

## What is inside

| Part | Where | State |
|---|---|---|
| C interface between engine and C# | `Code/Include/OpenCryBridge/BridgeAbi.h` | works |
| .NET host, no link-time dependency | `Code/Source/Host` | works |
| Logging, console commands, variables through CryCommon | `Code/Source/Cry` | works in O3DE |
| Creating entities, debug lines, collision geometry | `Code/Source/World` | works in O3DE |
| O3DE system component and C# Script component | `Code/Source/Clients` | works in O3DE |
| Lifecycle, properties, Roslyn builds, hot reload | `Managed/OpenCry.Managed` | works |
| s&box style `Component` and `GameObject`, unit conversion | `Managed/OpenCry.Sandbox` | works |
| `Navigation` on the s&box navigation library | `Managed/OpenCry.Sandbox` | works |
| s&box panels: Razor, SCSS, layout, input, text | `Managed/OpenCry.UI` | works, painted on the CPU with Skia |
| Showing the panels through LyShine | `../OpenCryBridgeUi` | works in O3DE |
| Open stand-in for the closed ActionGraphs metadata | `Managed/OpenGraph.Metadata` | works; graphs do not run |
| s&box sources, pinned commit, and their importer | `External/sbox`, `Scripts/import_sbox.py` | works |
| s&box scene and prefab converter | `Scripts/convert_scene.py` | works, its prefabs open in the Editor |
| Header catalog, detection and installer | `Headers`, `Code/Include/OpenHeaders` | works |

"Works" means covered by the tests in `Tests`, which run the real .NET runtime against a small fake
world. "Works in O3DE" means tried in O3DE itself, **on Linux only** (clang, profile, Vulkan in software):

- **Game launcher:** scripts created and removed objects, hit the ground with a PhysX ray, found their way and drew debug
  lines. A Razor panel took mouse, keyboard and typed text. Commands ran from the console.
- **Editor:** adding scripts, changing their properties with undo, saving and opening again, playing twice, changing code
  while playing, the same panel and commands, and prefabs converted from s&box.

**Not tried yet:** O3DE built on Windows. The .NET host, the C# side and the panels pass their tests as Windows programs,
but under Wine and built with MinGW, not with Visual Studio.

### Panels

Drawn: colors, gradients, images, borders, rounded corners, shadows, outlines, opacity, transforms,
clipping, transitions, text with shadows and outlines, text entry. Not drawn: filters, masks, border images,
`background-clip: text`, gradients on text, and panels that paint themselves with `OnDraw`. Scrollbars are
untested. Images load from the script folder only, never from the web.

Fonts are binary files, so none are included. Put `.ttf` or `.otf` files in
`Scripts/CSharp/fonts`. Otherwise a system font is used.

As in s&box, `position: absolute` panels are painted over their siblings that have no position.

Input also follows s&box. The cursor shows while a panel takes clicks, and the mouse then no longer turns the player. A click
goes to the panel under the cursor, or to the game when there is none. While a text field is in use, keys do not reach the
game. This holds for scripts and for O3DE's own components.

### Scenes and prefabs from s&box

```bash
python3 Scripts/convert_scene.py start.scene ~/MyGame/Prefabs/Start.prefab
```

This keeps the object tree, names, transforms, what starts switched off, and your own C# components with their simple values.
Everything else, such as models and lights, is listed in `Start.report.json`. Copy the game's C# files to
`Scripts/CSharp` too: O3DE logs an error for each class that it does not find.

### Known problems in O3DE

- On Linux, O3DE misses a key that goes down and up within one frame.
- O3DE's Python call `BuildComponentPropertyTreeEditor` crashes the Editor for components that exist only in the game, such as
  C# Script. Use `GetComponentProperty` and `SetComponentProperty` instead.

### s&box libraries

`External/sbox` holds the C# sources of these 32 projects at s&box commit `2f513945c3b7`, moved from .NET 11 to
.NET 10. All of them build without Source 2 and without ActionGraphs. System, Layout, UI, Razor, Filesystem,
Reflection, Compiling and Navigation are in use by the Gem. The rest is there to use and is **not connected to O3DE**.
That includes Borealis, the s&box renderer: it does not draw O3DE scenes.

| Project | What |
|---|---|
| `Sandbox.System` | math, time, attributes, diagnostics, utilities |
| `Sandbox.Bind` | property binding |
| `Sandbox.Filesystem` | virtual file system and file watching |
| `Sandbox.Reflection` | type library |
| `Sandbox.Hotload` | object migration between assembly versions |
| `Sandbox.Layout` | flexbox and grid layout |
| `Sandbox.Navigation` | navigation mesh, path queries, crowds |
| `Sandbox.Mounting` | content mounting interfaces |
| `Sandbox.Projects` | project file model |
| `Sandbox.CodeUpgrader` | Roslyn analyzers that migrate old API use |
| `Sandbox.Generator` | source generators |
| `Sandbox.Razor` | Razor UI compiler |
| `Sandbox.Compiling` | runtime C# compilation |
| `Sandbox.Services.Public` | service data models |
| `Microsoft.AspNetCore.Components` | Razor component contracts |
| `Sandbox.Services` | service clients and serializers |
| `Sandbox.SolutionGenerator` | IDE project files for scripts |
| `Sandbox.ContentBuild` | content dependency tracking |
| `ThirdParty/Topten.RichTextKit` | text shaping and layout |
| `Borealis` | managed scene renderer: visibility, lighting, frame recording |
| `Borealis.Vulkan` | Vulkan device layer |
| `Borealis.Content` | render content interfaces |
| `Borealis.Shaders` | shader descriptions |
| `Borealis.ShaderRuntime` | shader loading at run time |
| `Borealis.Drawing` | 2D drawing |
| `Borealis.Sdl` | SDL windows and input |
| `Borealis.Slang` | Slang shader compilation |
| `Borealis.Source2` | file format readers |
| `Sandbox.Graphics` | images, text, SVG and 2D painting |
| `Sandbox.UI` | panels, stylesheets, Razor interface |
| `Sandbox.Desktop` | desktop windows for panels |
| `Borealis.Backend` | joins the renderer to the Vulkan device |

Upstream's own tests pass on this version for Borealis (389, 1 skipped by them), Navigation (336) and text (28).
`IMPORT.json` lists every file with its original hash and the 2 source files that were patched. Project files
were adapted too, and `NodeLibrary.cs`, the adapter for the closed graph runtime, is left out.
`Sandbox.Compiling` and `Sandbox.System` reference the MIT-licensed Sentry package. Nothing in this
Gem starts it, so no reports are sent.

### Not included, and why

- Source 2 binaries, the ActionGraphs package, and the generated calls into them: closed.
- `Sandbox.Engine` and the editor: open C#, but they call native Source 2 in hundreds of files. Each call needs an
  O3DE replacement.
- Models, sounds, textures and fonts: this is a text-only copy, and their licenses vary.

Suggested order for what comes next:

1. Build and try it on Windows with Visual Studio. Fix what that shows.
2. Inspector: list classes and typed properties using `DescribeScripts`.
3. Audio, animation, and spawning prefabs from C#.
4. Networked properties over the Multiplayer Gem.
5. Borealis as an optional renderer.

## Header library

`Headers/catalog.txt` lists every header you may look for, with its real name, license and package.

```c
#include <OpenHeaders/StandardC.h>  /* all of ISO C */
#include <OpenHeaders/Posix.h>      /* all Unix headers present */
#include <OpenHeaders/WindowsApi.h> /* Windows headers, in a working order */
#include <OpenHeaders/Detect.h>
#if OPENHEADERS_HAS_PNG_H
#include <png.h>
#endif
```

```bash
python3 Scripts/install_headers.py --list
python3 Scripts/install_headers.py --all --apt --run   # Ubuntu and Debian
python3 Scripts/install_headers.py png.h --vcpkg       # any platform
```

Libraries come from package managers because a header is useless without its matching library. GPL
libraries are skipped unless you ask, since linking them affects the license of your game. Closed SDKs
are detected but never fetched. Names that are programs or protocols, such as Tor or IPFS, have a note
on how to reach them. License and package columns are a guide: check them before you ship.

## One-file text version

`python3 Scripts/pack_text.py OpenCryBridge.onefile.py` writes all three Gems, without `External/sbox`, as one text file.
Paste it anywhere, save it, and run `python3 OpenCryBridge.onefile.py ~/o3de/Gems`. `setup.py` then fetches the s&box
sources from GitHub.

## Tests

```bash
python3 Scripts/setup.py
cmake -B build && cmake --build build && ctest --test-dir build --output-on-failure
```

## License

Apache-2.0 or MIT, like O3DE. See `LICENSE.txt`. The sources in `External/sbox` are MIT, copyright Facepunch Studios.
Keep `External/sbox/LICENSE.md` and `External/sbox/thirdpartylegalnotices` when you copy them.
'''

FILES['OpenCryBridge/Registry/opencrybridge.setreg'] = '''
{
    "O3DE": {
        "OpenCryBridge": {
            "RuntimeDirectory": "@gemroot:OpenCryBridge@/Managed/bin/runtime",
            "ScriptPath": "@projectroot@/Scripts/CSharp"
        }
    }
}
'''

FILES['OpenCryBridge/Samples/Scripts/Door.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Copy this folder to <project>/Scripts/CSharp. Edit it while the game runs to see it reload.

/// <summary>Swings open around its own Z axis when the player presses "use" nearby.</summary>
public sealed class Door : Component
{
    [Property] public float OpenAngle { get; set; } = 90f;
    [Property] public float DegreesPerSecond { get; set; } = 120f;
    [Property] public float ReachInches { get; set; } = 100f;
    [Property] public string PlayerName { get; set; } = "Player";

    private Rotation _closed;
    private float _angle;
    private bool _open;
    private bool _wasPressed;

    protected override void OnStart() => _closed = LocalRotation;

    protected override void OnUpdate()
    {
        var pressed = Input.Down("use");
        if (pressed && !_wasPressed && PlayerIsNear()) _open = !_open;
        _wasPressed = pressed;

        var target = _open ? OpenAngle : 0f;
        if (_angle == target) return;
        var step = DegreesPerSecond * Time.Delta;
        _angle = Math.Abs(target - _angle) <= step ? target : _angle + Math.Sign(target - _angle) * step;
        LocalRotation = _closed * Rotation.FromYaw(_angle);
    }

    private bool PlayerIsNear()
    {
        var player = GameObject.Find(PlayerName);
        return player.IsValid && player.WorldPosition.Distance(WorldPosition) <= ReachInches;
    }
}
'''

FILES['OpenCryBridge/Samples/Scripts/Guard.cs'] = '''
/// <summary>Walks to a target entity around obstacles. Needs static PhysX colliders to walk on.</summary>
public class Guard : Component
{
    [Property] public string Target { get; set; } = "Player";
    [Property] public float Speed { get; set; } = 120; // inches per second
    [Property] public float Reach { get; set; } = 2000; // half the size of the area that is searched for ground
    [Property] public bool ShowPath { get; set; }

    private Navigation _navigation;
    private IReadOnlyList<Vector3> _path = [];
    private float _nextSearch;

    protected override void OnStart()
    {
        _navigation = new Navigation();
        if (!_navigation.Build(BBox.FromPositionAndSize(WorldPosition, Reach * 2)))
            OpenCry.Log.Warning($"{GameObject.Name} found no ground to walk on.");
    }

    protected override void OnUpdate()
    {
        var target = GameObject.Find(Target);
        if (!target.IsValid || !_navigation.IsBuilt) return;

        if (Time.Now >= _nextSearch)
        {
            _path = _navigation.FindPath(WorldPosition, target.WorldPosition);
            _nextSearch = Time.Now + 0.5f;
        }
        if (ShowPath) DebugDraw.Path(_path, Color.Yellow);

        // The first corner is where the search began.
        var next = _path.Skip(1).Select(p => (Vector3?)p).FirstOrDefault(p => p.Value.Distance(WorldPosition) > 8);
        if (next is not { } corner) return;
        var way = corner - WorldPosition;
        var step = Speed * Time.Delta;
        WorldPosition += way.Length <= step ? way : way.Normal * step;
        if (way.WithZ(0).Length > 1) WorldRotation = Rotation.LookAt(way.WithZ(0));
    }

    // Built from the level, so new code builds it again.
    protected override void OnReloaded() => OnStart();
}
'''

FILES['OpenCryBridge/Samples/Scripts/Hud.razor'] = '''
@* A health bar, a pause menu on Tab and a chat line. Put this script on any entity. *@
@inherits PanelComponent
<root>
    <div class="health">
        <div class="fill" style="width: @(Health)%"></div>
        <label>@Health</label>
    </div>
    @if (Open)
    {
        <div class="menu">
            <h1>Paused</h1>
            <TextEntry @ref="Entry" placeholder="Say something" />
            <button onclick=@Say>Say</button>
            <button onclick=@(() => Open = false)>Resume</button>
            <p>@Said</p>
        </div>
    }
</root>

@code
{
    [Property] public int Health { get; set; } = 80;

    bool Open { get; set; }
    string Said { get; set; } = "";
    TextEntry Entry { get; set; }
    bool _held;

    protected override void OnUpdate()
    {
        var pressed = Input.Down("keyboard_key_edit_tab");
        if (pressed && !_held) Open = !Open;
        _held = pressed;
    }

    void Say()
    {
        Said = Entry.Text;
        Entry.Text = "";
    }

    [ConsoleCommand("hurt", Help = "Takes health away")]
    static void Hurt(int amount = 10) => _damage += amount;
    static int _damage;

    // The tree is built again when this changes.
    protected override int BuildHash()
    {
        Health = Math.Clamp(Health - _damage, 0, 100);
        _damage = 0;
        return HashCode.Combine(Health, Open, Said);
    }
}
'''

FILES['OpenCryBridge/Samples/Scripts/Hud.razor.scss'] = '''
Hud
{
    position: absolute;
    width: 100%;
    height: 100%;
    align-items: center;
    justify-content: center;
    font-family: Inter;
    font-size: 22px;
    color: white;

    .health
    {
        position: absolute;
        left: 40px;
        bottom: 40px;
        width: 320px;
        height: 36px;
        padding: 0 12px;
        align-items: center;
        background-color: rgba(0, 0, 0, 0.6);
        border: 2px solid rgba(255, 255, 255, 0.3);
        border-radius: 18px;
        overflow: hidden;
        text-shadow: 0 1px 3px black;

        .fill
        {
            position: absolute;
            left: 0;
            top: 0;
            height: 100%;
            background: linear-gradient(to right, #b3261e, #f2684a);
            transition: width 0.3s ease-out;
        }

        // Without a position it would be painted below the bar, as in a browser.
        label { position: relative; }
    }

    .menu
    {
        flex-direction: column;
        width: 420px;
        padding: 32px;
        gap: 14px;
        background-color: #1d2430;
        border-radius: 16px;
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.6);
        pointer-events: all;

        h1 { font-size: 36px; font-weight: 700; }

        textentry
        {
            height: 44px;
            padding: 0 12px;
            background-color: #0f141c;
            border: 1px solid #3a475c;
            border-radius: 8px;
        }

        button
        {
            height: 44px;
            align-items: center;
            justify-content: center;
            background-color: #2f6fed;
            border-radius: 8px;
            cursor: pointer;
            &:hover { background-color: #4b86ff; }
            &:active { transform: scale(0.97); }
        }
    }
}
'''

FILES['OpenCryBridge/Samples/Scripts/Spinner.cs'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT

/// <summary>Turns at a steady rate.</summary>
public sealed class Spinner : Component
{
    [Property] public float Speed { get; set; } = 90f;

    protected override void OnUpdate() => WorldRotation *= Rotation.FromYaw(Speed * Time.Delta);
}
'''

FILES['OpenCryBridge/Scripts/convert_scene.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Convert an s&box .scene or .prefab source file into an O3DE .prefab.

    python3 Scripts/convert_scene.py start.scene Start.prefab

Kept: the object tree, names, transforms, which objects and scripts start disabled, and your own C#
components with their simple values. Built-in s&box components have no direct match here. They are
listed in <output>.report.json with their original data, so nothing is lost silently. Only convert
content that you may use.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

INCH = 0.0254
TRANSFORM = "{27F1E1A1-8D9D-4C3B-BD3A-AFB9762449C0} TransformComponent"
EDITOR_COMPONENTS = (
    "EditorDisabledCompositionComponent", "EditorEntityIconComponent", "EditorEntitySortComponent",
    "EditorInspectorComponent", "EditorLockComponent", "EditorOnlyEntityComponent",
    "EditorPendingCompositionComponent", "EditorVisibilityComponent",
)
BOOKKEEPING = {"Flags", "OnComponentDestroy", "OnComponentDisabled", "OnComponentEnabled",
               "OnComponentFixedUpdate", "OnComponentStart", "OnComponentUpdate"}
# From s&box's GameObjectFlags.
EDITOR_ONLY, ABSOLUTE = 2048, 4096


def stable_id(*parts) -> int:
    """The same input always gives the same 63-bit id, so converting twice makes no spurious changes."""
    return int.from_bytes(hashlib.sha256("/".join(parts).encode()).digest()[:8], "big") >> 1 or 1


def floats(text, default):
    values = [float(v) for v in text.split(",")] if isinstance(text, str) and text else list(default)
    return values if len(values) == len(default) and all(map(math.isfinite, values)) else list(default)


def position(v):
    """Inches, X forward, Y left -> metres, Y forward, X right."""
    return [-v[1] * INCH, v[0] * INCH, v[2] * INCH]


def euler_degrees(q):
    """Quaternion (already in O3DE axes) to the X, Y, Z degrees O3DE stores: R = Rx * Ry * Rz."""
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    sin_y = max(-1.0, min(1.0, 2 * (x * z + w * y)))
    if abs(sin_y) > 0.999999:  # looking straight along X: only the sum of the other two is defined
        return [math.degrees(math.atan2(2 * (y * z + w * x), 1 - 2 * (x * x + z * z))), math.copysign(90.0, sin_y), 0.0]
    return [
        math.degrees(math.atan2(2 * (w * x - y * z), 1 - 2 * (x * x + y * y))),
        math.degrees(math.asin(sin_y)),
        math.degrees(math.atan2(2 * (w * z - x * y), 1 - 2 * (y * y + z * z))),
    ]


class Converter:
    def __init__(self, script_type: str):
        self.script_type = script_type
        self.entities = {}
        self.unmapped = []

    @staticmethod
    def entity_key(guid):
        return f"Entity_[{stable_id('entity', guid)}]"

    def components(self, key, parent, transform=None, children=(), editor_only=False):
        result = {}

        def add(type_name, **fields):
            number = stable_id(key, type_name, str(len(result)))
            result[f"Component_[{number}]"] = {"$type": type_name, "Id": number, **fields}

        fields = {}
        if children:
            fields["EditorEntitySortComponent"] = {"Child Entity Order": list(children)}
        if editor_only:
            fields["EditorOnlyEntityComponent"] = {"IsEditorOnly": True}
        for name in EDITOR_COMPONENTS:
            add(name, **fields.get(name, {}))
        add(TRANSFORM, **{"Parent Entity": parent}, **({"Transform Data": transform} if transform else {}))
        return result, add

    def convert(self, obj, parent, path, active=True):
        source = obj.get("__Prefab")
        name = obj.get("Name") or Path((source.get("Path") if isinstance(source, dict) else source) or "Object").stem
        path = f"{path}/{name}"
        guid = obj.get("__guid") or path
        key = self.entity_key(guid)
        if key in self.entities:
            key = self.entity_key(f"{guid}#{len(self.entities)}")

        rotation = floats(obj.get("Rotation"), (0, 0, 0, 1))
        scale = floats(obj.get("Scale"), (1, 1, 1))
        transform = {
            "Translate": position(floats(obj.get("Position"), (0, 0, 0))),
            "Rotate": euler_degrees([-rotation[1], rotation[0], rotation[2], rotation[3]]),
            "UniformScale": sum(scale) / 3,
        }
        if max(scale) - min(scale) > 1e-4:
            self.note(path, "non-uniform scale averaged", scale)
        if source:
            self.note(path, "nested prefab instance", {"prefab": source, "changes": obj.get("__PrefabInstancePatch")})
        if obj.get("Tags"):
            self.note(path, "tags", obj["Tags"])
        flags = obj.get("Flags") or 0
        if flags & ABSOLUTE:
            self.note(path, "ignored the transform of its parent", None)
        if obj.get("Enabled") is False:
            active = False
            self.note(path, "starts inactive, with its children", None)

        self.entities[key] = None  # keep parents ahead of children
        children = [self.convert(child, key, path, active) for child in obj.get("Children") or []]
        components, add = self.components(key, parent, transform, children, bool(flags & EDITOR_ONLY))
        for component in obj.get("Components") or []:
            kind = component.get("__type", "")
            if not kind or kind.startswith(("Sandbox.", "Editor.")):
                self.note(path, f"component {kind or 'without a type'}", component)
                continue
            values = {"Enabled": "false"} if component.get("__enabled") is False else {}
            for field, value in component.items():
                if field.startswith("__") or field in BOOKKEEPING or value is None:
                    continue
                if isinstance(value, (str, int, float, bool)):
                    values[field] = str(value).lower() if isinstance(value, bool) else str(value)
                else:
                    self.note(path, f"{kind}.{field}", value)
            # The Editor stores runtime-only components inside this wrapper.
            add("GenericComponentWrapper", m_template={"$type": self.script_type, "Class": kind, "Properties": values})
        self.entities[key] = {"Id": key, "Name": name, **({} if active else {"IsRuntimeActive": False}), "Components": components}
        return key

    def note(self, path, what, data):
        self.unmapped.append({"object": path, "what": what, "data": data})


def script_type() -> str:
    text = (Path(__file__).resolve().parent.parent / "Code/Include/OpenCryBridge/OpenCryBridgeTypeIds.h").read_text()
    return text.split('CSharpScriptComponentTypeId = "')[1].split('"')[0] + " CSharpScriptComponent"


def convert(data: dict, name: str):
    roots = data["GameObjects"] or [] if "GameObjects" in data else [data["RootObject"]] if "RootObject" in data else None
    if roots is None:
        raise ValueError("not an s&box scene or prefab: it has neither GameObjects nor RootObject")
    converter = Converter(script_type())
    container = f"Entity_[{stable_id('container', data.get('__guid') or name)}]"
    children = [converter.convert(root, container, "") for root in roots]
    components, add = converter.components(container, "", children=children)
    add("EditorPrefabComponent")
    prefab = {
        "ContainerEntity": {"Id": container, "Name": name, "Components": components},
        "Entities": converter.entities,
    }
    return prefab, converter.unmapped


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        sys.exit(f"{args.output} already exists.")
    try:
        prefab, unmapped = convert(json.loads(args.source.read_text(encoding="utf-8-sig")), args.output.stem)
    except ValueError as error:
        sys.exit(f"{args.source}: {error}")
    args.output.write_text(json.dumps(prefab, indent=4))
    report = args.output.with_suffix(".report.json")
    report.write_text(json.dumps(unmapped, indent=2))
    print(f"{len(prefab['Entities'])} entities written. {len(unmapped)} items need attention: {report}")


if __name__ == "__main__":
    main()
'''

FILES['OpenCryBridge/Scripts/generate_headers.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Turn Headers/catalog.txt into Detect.h and Catalog.inl. Run it after editing the catalog."""
import re
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
KINDS = ("std", "posix", "win", "open", "gpl", "vendor", "none")
FIELDS = ("requested", "header", "license", "vcpkg", "apt", "note")
NOTICE = "/* SPDX-License-Identifier: Apache-2.0 OR MIT */\\n/* Generated by Scripts/generate_headers.py from Headers/catalog.txt. */\\n"


def read_catalog():
    rows, kind, seen = [], None, set()
    for number, line in enumerate((GEM / "Headers" / "catalog.txt").read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            kind = line.strip("[]")
            if kind not in KINDS:
                sys.exit(f"catalog.txt:{number}: unknown section {kind}")
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) > len(FIELDS) or parts[0] in seen:
            sys.exit(f"catalog.txt:{number}: too many fields or a repeated name")
        seen.add(parts[0])
        row = dict(zip(FIELDS, parts + [""] * (len(FIELDS) - len(parts))), kind=kind)
        row["header"] = "" if row["header"] == "-" else row["header"] or row["requested"]
        rows.append(row)
    return rows


def macro(header):
    return "OPENHEADERS_HAS_" + re.sub(r"\\W", "_", header).upper()


def main():
    rows = read_catalog()
    headers = {}
    for row in rows:
        if row["header"]:
            other = headers.setdefault(macro(row["header"]), row["header"])
            if other != row["header"]:
                sys.exit(f"{other} and {row['header']} need different macro names")

    detect = [NOTICE, "/* OPENHEADERS_HAS_X is 1 when the compiler can find X, else 0. Nothing is included here. */\\n#pragma once\\n"]
    for name, header in sorted(headers.items()):
        detect.append(f"#if __has_include(<{header}>)\\n#define {name} 1\\n#else\\n#define {name} 0\\n#endif")
    (GEM / "Code/Include/OpenHeaders/Detect.h").write_text("\\n".join(detect) + "\\n")

    entries = [NOTICE]
    for row in rows:
        text = ", ".join(f'"{row[f]}"' for f in FIELDS)
        entries.append(f'{{ {text}, OPENHEADERS_KIND_{row["kind"].upper()}, {macro(row["header"]) if row["header"] else 0} }},')
    (GEM / "Code/Source/OpenHeaders/Catalog.inl").write_text("\\n".join(entries) + "\\n")
    print(f"{len(rows)} names, {len(headers)} distinct headers")


if __name__ == "__main__":
    main()
'''

FILES['OpenCryBridge/Scripts/import_sbox.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Fetch the MIT-licensed s&box libraries and build them without Source 2.

The sources come from the official repository at a pinned commit and land in
External/sbox, which git ignores. Only the projects in PROJECTS are taken. Native
binaries, game content, and the closed ActionGraphs package are never fetched into
the result.

    python3 Scripts/import_sbox.py                 # clone, adapt, build
    python3 Scripts/import_sbox.py --source DIR    # use an existing checkout
    python3 Scripts/import_sbox.py --no-build
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

UPSTREAM = "https://github.com/Facepunch/sbox-public"
COMMIT = "2f513945c3b74b7c268329a4bbd220e1c2edd93d"
GEM = Path(__file__).resolve().parent.parent
DEST = GEM / "External" / "sbox"

# Projects that build with no native engine, and what each one gives an O3DE project.
PROJECTS = {
    "Sandbox.System": "math, time, attributes, diagnostics, utilities",
    "Sandbox.Bind": "property binding",
    "Sandbox.Filesystem": "virtual file system and file watching",
    "Sandbox.Reflection": "type library",
    "Sandbox.Hotload": "object migration between assembly versions",
    "Sandbox.Layout": "flexbox and grid layout",
    "Sandbox.Navigation": "navigation mesh, path queries, crowds",
    "Sandbox.Mounting": "content mounting interfaces",
    "Sandbox.Projects": "project file model",
    "Sandbox.CodeUpgrader": "Roslyn analyzers that migrate old API use",
    "Sandbox.Generator": "source generators",
    "Sandbox.Razor": "Razor UI compiler",
    "Sandbox.Compiling": "runtime C# compilation",
    "Sandbox.Services.Public": "service data models",
    "Microsoft.AspNetCore.Components": "Razor component contracts",
    "Sandbox.Services": "service clients and serializers",
    "Sandbox.SolutionGenerator": "IDE project files for scripts",
    "Sandbox.ContentBuild": "content dependency tracking",
    "ThirdParty/Topten.RichTextKit": "text shaping and layout",
    "Borealis": "managed scene renderer: visibility, lighting, frame recording",
    "Borealis.Vulkan": "Vulkan device layer",
    "Borealis.Content": "render content interfaces",
    "Borealis.Shaders": "shader descriptions",
    "Borealis.ShaderRuntime": "shader loading at run time",
    "Borealis.Drawing": "2D drawing",
    "Borealis.Sdl": "SDL windows and input",
    "Borealis.Slang": "Slang shader compilation",
    "Borealis.Source2": "file format readers",
    "Sandbox.Graphics": "images, text, SVG and 2D painting",
    "Sandbox.UI": "panels, stylesheets, Razor interface",
    "Sandbox.Desktop": "desktop windows for panels",
    "Borealis.Backend": "joins the renderer to the Vulkan device",
}
# Binary files that are needed and have a known open origin: Unicode tables of RichTextKit (Apache-2.0).
BINARY_ALLOWED = re.compile(r"^ThirdParty/Topten\\.RichTextKit/Resources/\\w+\\.trie$")
# Embedded files left out because their origin is not documented. Readers that need one report an error.
UNVERIFIED = re.compile(r'^.*<EmbeddedResource Include="[^"]*\\.zdict".*$\\r?\\n?', re.M)
# Edits to imported C#, needed because the code was written for a newer compiler. Each must match exactly once.
PATCHES = {
    "Borealis.Shaders/SpirvReflection.cs": [
        ("MemoryMarshal.Cast<byte, uint>( bytes );", "MemoryMarshal.Cast<byte, uint>( bytes.AsSpan() );"),
    ],
    # .NET 10 has no incremental zlib decoder, so the chunks are joined and inflated at the end.
    "Borealis.Source2/Compression/Png.cs": [
        ("new ZLibDecoder()", "new DeferredZLibDecoder()"),
        ("status = inflater.Decompress( body, filtered.Span.Slice( inflated, expected + 1 - inflated ), out _, out var written );",
         "inflater.Append( body );"),
        ("inflated += written;", ""),
        ("if ( status == OperationStatus.InvalidData ) throw new InvalidDataException( \\"PNG data is corrupt\\" );", ""),
        ("if ( colorType == 3 && palette is null ) throw",
         "if ( !filtered.IsNull ) status = inflater.Finish( filtered.Span[..(expected + 1)], out inflated );\\n"
         "\\t\\tif ( status == OperationStatus.InvalidData ) throw new InvalidDataException( \\"PNG data is corrupt\\" );\\n"
         "\\t\\tif ( colorType == 3 && palette is null ) throw"),
    ],
}
STYLES = "game/core/styles"  # default stylesheets of the panel system
SHARED_FILES = ["Directory.Packages.props", "CompiledUI.Targets"]

TEXT_SUFFIXES = {
    ".cs", ".csproj", ".props", ".targets", ".tt", ".md", ".txt", ".json", ".razor", ".resx",
    ".editorconfig", ".shipped", ".unshipped", ".xml", ".scss",
}
CLOSED_PACKAGES = re.compile(r'^.*PackageReference Include="Facepunch\\.[^"]*".*$\\r?\\n?', re.M)
NET11_REF = "$(OpenCryGem)/Managed/OpenCry.Net11/OpenCry.Net11.csproj"
# The panel system takes its host services through internal hooks, which OpenCry.UI fills in.
OPEN_TO_HOST = {"Sandbox.System", "Sandbox.Filesystem", "Sandbox.Reflection", "Sandbox.Graphics", "Sandbox.UI"}
NEEDS_NET11 = {"Borealis.Slang", "Borealis.Source2"}
METADATA_REF = "$(OpenCryGem)/Managed/OpenGraph.Metadata/OpenGraph.Metadata.csproj"


def project_file(name: str) -> str:
    return f"{name}/{name.split('/')[-1]}.csproj"


def run(*args, cwd=None):
    subprocess.run([str(a) for a in args], cwd=cwd, check=True)


def fetch(into: Path):
    run("git", "init", "-q", into)
    run("git", "remote", "add", "origin", UPSTREAM, cwd=into)
    paths = [f"/engine/{p}/" for p in PROJECTS]
    paths += [f"/engine/{p}" for p in SHARED_FILES]
    paths += ["/LICENSE.md", "/game/thirdpartylegalnotices/", f"/{STYLES}/"]
    run("git", "sparse-checkout", "set", "--no-cone", *paths, cwd=into)
    run("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT, cwd=into)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=into)


def copy_text(src: Path, dst: Path, manifest: dict, skipped: list, root: Path):
    for path in sorted(src.rglob("*")) if src.is_dir() else [src]:
        parts = path.relative_to(root).parts
        if not path.is_file() or path.is_symlink() or {"bin", "obj"} & set(parts):
            continue
        rel = "/".join(parts)
        data = path.read_bytes()
        named = path.name == ".editorconfig"
        text = b"\\0" not in data and (named or path.suffix.lower() in TEXT_SUFFIXES)
        if not text and not BINARY_ALLOWED.match(rel):
            skipped.append(rel)
            continue
        target = dst / Path(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest[rel] = hashlib.sha256(data).hexdigest()


def adapt(engine: Path, framework: str):
    """Retarget project files, cut the closed dependency and apply PATCHES."""
    for name, edits in PATCHES.items():
        source = engine / name
        text = source.read_bytes().decode("utf-8")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{name} no longer matches the patch for: {old}")
            text = text.replace(old, new)
        source.write_bytes(text.encode("utf-8"))
    for name in PROJECTS:
        project = engine / project_file(name)
        text = project.read_text(encoding="utf-8-sig")
        uses_graphs = "Facepunch.ActionGraphs" in text
        text = CLOSED_PACKAGES.sub("", text)
        text = UNVERIFIED.sub("", text)
        text = re.sub(r"net11\\.0", framework, text)
        text = re.sub(r"<LangVersion>(latest|15)</LangVersion>", "<LangVersion>preview</LangVersion>", text)
        # Compiler warnings differ between SDK versions, so they must not stop the import.
        text = re.sub(r"<TreatWarningsAsErrors>\\s*true\\s*</TreatWarningsAsErrors>", "", text, flags=re.I)
        # The interop code generator is a separate tool; these projects do not need its output.
        text = re.sub(r'^.*<Import Project="[^"]*CodeGen\\.Targets"\\s*/>.*$\\r?\\n?', "", text, flags=re.M)
        # Keep every output inside the project folder.
        text = re.sub(r"<OutputPath>[^<]*</OutputPath>", "", text)
        extra = ""
        if uses_graphs:
            extra += f'    <ProjectReference Include="{METADATA_REF}" />\\n'
        if name in NEEDS_NET11 and framework == "net10.0":
            extra += f'    <ProjectReference Include="{NET11_REF}" />\\n'
        if name == "Sandbox.Reflection":
            # The adapter for the closed graph runtime. Script Canvas fills that role here.
            extra += '    <Compile Remove="TypeLibrary/NodeLibrary.cs" />\\n'
        if name in OPEN_TO_HOST:
            extra += '    <InternalsVisibleTo Include="OpenCry.UI" />\\n'
        if extra:
            head, tail = text.rsplit("</Project>", 1)
            text = f"{head}  <ItemGroup>\\n{extra}  </ItemGroup>\\n</Project>{tail}"
        project.write_text(text, encoding="utf-8")
    (engine / "Directory.Build.props").write_text(
        "<Project>\\n  <PropertyGroup>\\n"
        "    <OpenCryGem>$([MSBuild]::NormalizeDirectory('$(MSBuildThisFileDirectory)../../..'))</OpenCryGem>\\n"
        "  </PropertyGroup>\\n</Project>\\n"
    )


def build(engine: Path) -> dict:
    solution = engine / "Imported.proj"
    refs = "".join(f'    <P Include="{project_file(n)}" />\\n' for n in PROJECTS)
    solution.write_text(
        f"<Project>\\n  <ItemGroup>\\n{refs}  </ItemGroup>\\n"
        '  <Target Name="Restore"><MSBuild Projects="@(P)" Targets="Restore" /></Target>\\n'
        '  <Target Name="Build"><MSBuild Projects="@(P)" Targets="Build" BuildInParallel="true"'
        ' Properties="Configuration=Release" ContinueOnError="true" /></Target>\\n</Project>\\n'
    )
    run("dotnet", "msbuild", solution, "-t:Restore", "-v:q", "-nologo")
    result = subprocess.run(
        ["dotnet", "msbuild", str(solution), "-t:Build", "-v:q", "-nologo", "-m"],
        capture_output=True, text=True,
    )
    log = engine / "build.log"
    log.write_text(result.stdout + result.stderr)
    failed = {}
    for line in log.read_text().splitlines():
        found = re.search(r"error (\\w+): (.*?) \\[.*?([\\w.]+)\\.csproj", line)
        if found:
            failed.setdefault(found[3], f"{found[1]}: {found[2]}")
    for name in PROJECTS:
        # MSBuild skips a project silently when something it depends on failed.
        short = name.split("/")[-1]
        if short in failed:
            failed[name] = failed[short]
        elif not list((engine / name / "bin").rglob(f"{short}.dll")):
            failed[name] = f"no output, see {log}"
    return failed


def report(failed: dict):
    for name in PROJECTS:
        print(f"  {'FAILED' if name in failed else 'ok':7}{name}" + (f"  {failed[name]}" if name in failed else ""))
    if failed:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, help="existing sbox-public checkout")
    parser.add_argument("--framework", default="net10.0", help="target framework (default: net10.0)")
    parser.add_argument("--no-build", action="store_true")
    parser.add_argument("--build-only", action="store_true", help="build the sources that are already imported")
    args = parser.parse_args()

    if args.build_only:
        report(build(DEST / "engine"))
        return

    with tempfile.TemporaryDirectory() as tmp:
        source = args.source.resolve() if args.source else Path(tmp) / "sbox"
        if not args.source:
            print(f"Fetching {UPSTREAM} at {COMMIT[:12]}")
            fetch(source)
        license_text = (source / "LICENSE.md").read_text(encoding="utf-8")
        if "Permission is hereby granted, free of charge" not in license_text:
            sys.exit("LICENSE.md is not the expected MIT text. Review it before importing.")
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source, capture_output=True, text=True).stdout.strip()

        if DEST.exists():
            if not (DEST / "IMPORT.json").exists():
                sys.exit(f"{DEST} exists and was not made by this script. Move it first.")
            shutil.rmtree(DEST)
        engine = DEST / "engine"
        manifest, skipped = {}, []
        for item in [*PROJECTS, *SHARED_FILES]:
            copy_text(source / "engine" / item, engine, manifest, skipped, source / "engine")
        copy_text(source / STYLES, DEST, manifest, skipped, source)
        shutil.copy(source / "LICENSE.md", DEST / "LICENSE.md")
        notices = source / "game" / "thirdpartylegalnotices"
        shutil.copytree(notices, DEST / "thirdpartylegalnotices")

    record = {
        "upstream": UPSTREAM, "commit": commit, "license": "MIT", "framework": args.framework,
        "projects": PROJECTS, "skipped_non_text": skipped, "patched": sorted(PATCHES), "original_sha256": manifest,
    }
    (DEST / "IMPORT.json").write_text(json.dumps(record, indent=1))
    adapt(engine, args.framework)
    print(f"Imported {len(manifest)} files, skipped {len(skipped)} others")
    if args.no_build:
        return
    report(build(engine))


if __name__ == "__main__":
    main()
'''

FILES['OpenCryBridge/Scripts/install_headers.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Install the libraries behind the headers in Headers/catalog.txt.

    python3 Scripts/install_headers.py --list                    # what is available, and from where
    python3 Scripts/install_headers.py png.h zlib.h --apt        # print the command for these
    python3 Scripts/install_headers.py --all --apt --run         # install every permissive library (sudo)
    python3 Scripts/install_headers.py png.h --vcpkg             # print a vcpkg.json (Windows, macOS, Linux)

GPL and AGPL libraries are left out unless you add --include-gpl. Closed SDKs are never installed.
"""
import argparse
import json
import subprocess
import sys

sys.dont_write_bytecode = True
from generate_headers import read_catalog  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="header names")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--include-gpl", action="store_true")
    parser.add_argument("--apt", action="store_true")
    parser.add_argument("--vcpkg", action="store_true")
    parser.add_argument("--run", action="store_true", help="run the apt command instead of printing it")
    args = parser.parse_args()
    rows = read_catalog()

    if args.list:
        for r in rows:
            print(f"{r['kind']:7}{r['requested']:40}{r['license']:16}{r['vcpkg'] or r['apt']:24}{r['note']}")
        return
    if not (args.names or args.all) or args.apt == args.vcpkg:
        parser.error("give header names or --all, and one of --apt or --vcpkg")

    known = {name: r for r in rows for name in (r["header"], r["requested"]) if name}
    unknown = [n for n in args.names if n not in known]
    if unknown:
        sys.exit(f"Not in the catalog: {', '.join(unknown)}")
    chosen = rows if args.all else [known[n] for n in args.names]

    column, packages = "apt" if args.apt else "vcpkg", set()
    for r in chosen:
        if r["kind"] == "gpl" and not args.include_gpl:
            reason = f"{r['license']}: add --include-gpl if your project can accept that"
        elif r["kind"] not in ("open", "gpl", "posix", "none") or not r[column]:
            reason = r["note"] or ("part of the system" if r["kind"] in ("std", "posix", "win") else f"no {column} package")
        else:
            packages.add(r[column])
            continue
        if not args.all:
            print(f"skipped {r['requested']}: {reason}", file=sys.stderr)

    if args.vcpkg:
        print(json.dumps({"name": "opencrybridge-headers", "version": "0.1.0", "dependencies": sorted(packages)}, indent=2))
        return
    if not packages:
        return
    if not args.run:
        print("sudo apt-get install", *sorted(packages))
        return
    # Names differ between releases, so a missing package must not block the rest.
    have = {p for p in packages if subprocess.run(["apt-cache", "show", "--no-all-versions", p], capture_output=True).returncode == 0}
    for p in sorted(packages - have):
        print(f"not in this release: {p}", file=sys.stderr)
    subprocess.run(["sudo", "apt-get", "install", "-y", *sorted(have)], check=True)


if __name__ == "__main__":
    main()
'''

FILES['OpenCryBridge/Scripts/pack_text.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Write the Gems as one text file that can be pasted anywhere and unpacks itself.

External/sbox is left out for its size. Scripts/setup.py fetches it on the other machine.

    python3 Scripts/pack_text.py OpenCryBridge.py
    python3 OpenCryBridge.py ~/o3de/Gems        # on the other machine
"""
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
HEAD = \'\'\'#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""OpenCryBridge for Open 3D Engine, as one text file.

Save this text as OpenCryBridge.py and run:  python3 OpenCryBridge.py <folder>
It creates the Gems OpenCryBridge, OpenCryBridgeUi and OpenCryCommunity in <folder>. Then read OpenCryBridge/README.md.
"""
import sys
from pathlib import Path

FILES = {}
\'\'\'
TAIL = \'\'\'
def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).expanduser()
    for gem in ("OpenCryBridge", "OpenCryBridgeUi", "OpenCryCommunity"):
        if (root / gem).exists():
            sys.exit(f"{root / gem} already exists. Nothing was changed.")
    for name, text in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text[1:].encode("utf-8"))
    print(f"Wrote {len(FILES)} files to {root}")


main()
\'\'\'


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "OpenCryBridge", "OpenCryBridgeUi", "OpenCryCommunity"], cwd=GEM.parent, capture_output=True, check=True).stdout
    parts = [HEAD]
    for name in sorted(n for n in listed.decode().split("\\0") if n and not n.startswith("OpenCryBridge/External/")):
        text = (GEM.parent / name).read_bytes().decode("utf-8")
        # Readable raw text. Only the characters that would end the literal are treated specially.
        body = text.replace("\\\\", "\\\\\\\\").replace("\'\'\'", "\\\\'\\\\'\\\\'")
        if body.endswith("'"):
            body = body[:-1] + "\\\\'"
        parts.append(f"\\nFILES[{name!r}] = \'\'\'\\n{body}\'\'\'\\n")
    Path(sys.argv[1]).write_bytes(("".join(parts) + TAIL).encode("utf-8"))


if __name__ == "__main__":
    main()
'''

FILES['OpenCryBridge/Scripts/setup.py'] = '''
#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Build the C# side of the Gem, and add the Gem to a project.

    python3 Scripts/setup.py                                   # C# with the s&box libraries
    python3 Scripts/setup.py --without-sbox                    # only the C# scripting itself
    python3 Scripts/setup.py --engine ~/o3de --project ~/Game  # also register and enable the Gems

The s&box sources come with the Gem in External/sbox. When that folder is missing, as after unpacking the one-file text
version, they are fetched from GitHub first.
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

GEM = Path(__file__).resolve().parent.parent
RUNTIME = GEM / "Managed" / "bin" / "runtime"


def run(*args):
    print("+", *args)
    subprocess.run([str(a) for a in args], check=True)


def native_folder():
    """Where NuGet packages keep native libraries for this computer."""
    system = {"Windows": "win", "Darwin": "osx"}.get(platform.system(), "linux")
    machine = platform.machine().lower()
    folder = f"{system}-{'arm64' if machine in ('arm64', 'aarch64') else 'x64'}"
    return ("osx", "native") if system == "osx" else (folder, "native")


def build_managed(with_sbox: bool):
    projects = ["OpenCry.Managed"] + (["OpenCry.Sandbox", "OpenCry.UI"] if with_sbox else [])
    shutil.rmtree(RUNTIME, ignore_errors=True)
    RUNTIME.mkdir(parents=True)
    # The later project adds files. Files from OpenCry.Managed, which owns the runtime config, win.
    for name in projects:
        run("dotnet", "build", GEM / "Managed" / name, "-c", "Release", "-v", "q", "-nologo", "-clp:ErrorsOnly")
        output = GEM / "Managed" / name / "bin" / "Release" / "net10.0"
        for item in output.rglob("*"):
            relative = item.relative_to(output)
            if relative.parts[0] == "runtimes":
                # .NET looks for native libraries beside the assembly that uses them.
                if relative.parts[1:3] != native_folder():
                    continue
                relative = Path(item.name)
            target = RUNTIME / relative
            wanted = name == "OpenCry.Managed" or item.suffix in (".dll", ".pdb", ".so", ".dylib") or relative.parts[0] == "ui"
            if item.is_file() and not target.exists() and wanted:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(item, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--without-sbox", action="store_true")
    parser.add_argument("--sbox-source", type=Path, help="sbox-public checkout to import again, in place of the sources in External/sbox")
    parser.add_argument("--engine", type=Path, help="O3DE engine folder")
    parser.add_argument("--project", type=Path, help="O3DE project folder")
    args = parser.parse_args()

    if not shutil.which("dotnet"):
        sys.exit("The .NET SDK (10 or newer) is not installed. On Ubuntu: sudo apt install dotnet-sdk-10.0")
    if bool(args.engine) != bool(args.project):
        parser.error("--engine and --project go together")

    if not args.without_sbox:
        if args.sbox_source:
            run(sys.executable, GEM / "Scripts" / "import_sbox.py", "--no-build", "--source", args.sbox_source)
        elif not (GEM / "External" / "sbox" / "IMPORT.json").exists():
            run(sys.executable, GEM / "Scripts" / "import_sbox.py", "--no-build")
    build_managed(not args.without_sbox)

    if args.engine:
        cli = args.engine / "scripts" / ("o3de.bat" if os.name == "nt" else "o3de.sh")
        gems = [GEM]
        # Shows the panels. It lies next to this Gem and has no use without the s&box libraries.
        if not args.without_sbox and (GEM.parent / "OpenCryBridgeUi").exists():
            gems.append(GEM.parent / "OpenCryBridgeUi")
        # Effects and themes that work on their own.
        if (GEM.parent / "OpenCryCommunity").exists():
            gems.append(GEM.parent / "OpenCryCommunity")
        for gem in gems:
            run(cli, "register", "--gem-path", gem)
            run(cli, "enable-gem", "--gem-name", gem.name, "--project-path", args.project)
        scripts = args.project / "Scripts" / "CSharp"
        if not args.without_sbox and not scripts.exists():
            shutil.copytree(GEM / "Samples" / "Scripts", scripts)
            print(f"Sample scripts are in {scripts}")
    print("Done. Build your O3DE project, then add a 'C# Script' component to an entity.")


if __name__ == "__main__":
    main()
'''

FILES['OpenCryBridge/Tests/BridgeTests.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Runs the real .NET runtime against a small fake world. No O3DE needed.
// Usage: BridgeTests <runtime directory> <sample scripts directory> [picture of the panel test, .pam]
#include "../Code/Source/Host/DotNetHost.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using OpenCryBridge::DotNetHost;

#if defined(__linux__)
// Qt and O3DE export the OpenSSL built into them, which must not replace the system's inside .NET. This program does the same.
#define OCB_FOREIGN(name) \\
    extern "C" __attribute__((visibility("default"))) void name() { std::printf("FAIL: .NET called the program's " #name "\\n"); std::fflush(stdout); std::abort(); }
OCB_FOREIGN(EVP_MD_CTX_new)
OCB_FOREIGN(EVP_MD_CTX_free)
OCB_FOREIGN(EVP_DigestInit_ex)
OCB_FOREIGN(EVP_sha256)
OCB_FOREIGN(BrotliDecoderCreateInstance)
#endif

static int g_failures = 0;
#define CHECK(condition) \\
    do { if (!(condition)) { ++g_failures; std::printf("FAIL line %d: %s\\n", __LINE__, #condition); } } while (0)

struct World
{
    struct Item { std::string name; OcbTransform transform; OcbVec3 velocity{}; OcbEntity parent = 0; };
    std::map<OcbEntity, Item> items;
    std::map<std::string, float> input;
    std::vector<std::string> errors, infos;
    int transformCalls = 0;
    std::vector<OcbVec3> lines, triangles;
    std::vector<std::string> commands;
    std::vector<uint8_t> overlay;
    OcbScreen screen{};
    int overlays = 0, captured = 0;
};
static World& W(void* context) { return *static_cast<World*>(context); }

static int32_t CopyOut(const std::string& text, char* buffer, int32_t capacity)
{
    if (buffer && capacity > 0)
    {
        const size_t count = std::min<size_t>(text.size(), capacity - 1);
        std::memcpy(buffer, text.data(), count);
        buffer[count] = 0;
    }
    return static_cast<int32_t>(text.size());
}

static OcbHostApi MakeHost(World& world)
{
    OcbHostApi api{};
    api.version = OCB_ABI_VERSION;
    api.size = sizeof(api);
    api.context = &world;
    api.log = [](void* c, int32_t level, const char* text) { (level == OCB_LOG_ERROR ? W(c).errors : W(c).infos).push_back(text); };
    api.execute_command = [](void*, const char*) { return 1; };
    api.get_cvar = [](void*, const char* name, char* b, int32_t n) { return std::string(name) == "long" ? CopyOut(std::string(1000, 'x'), b, n) : -1; };
    api.entity_exists = [](void* c, OcbEntity e) { return static_cast<int32_t>(W(c).items.count(e)); };
    api.entity_name = [](void* c, OcbEntity e, char* b, int32_t n) { auto i = W(c).items.find(e); return i == W(c).items.end() ? -1 : CopyOut(i->second.name, b, n); };
    api.entity_find = [](void* c, const char* name) -> OcbEntity { for (auto& [id, item] : W(c).items) if (item.name == name) return id; return 0; };
    api.entity_parent = [](void* c, OcbEntity e) -> OcbEntity { auto i = W(c).items.find(e); return i == W(c).items.end() ? 0 : i->second.parent; };
    api.get_transforms = [](void* c, const OcbEntity* e, OcbTransform* out, int32_t n) {
        ++W(c).transformCalls; int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { out[k] = i->second.transform; ++done; }
        return done; };
    api.set_transforms = [](void* c, const OcbEntity* e, const OcbTransform* in, int32_t n) {
        int32_t done = 0;
        for (int32_t k = 0; k < n; ++k) if (auto i = W(c).items.find(e[k]); i != W(c).items.end()) { i->second.transform = in[k]; ++done; }
        return done; };
    api.raycast = [](void*, OcbVec3 s, OcbVec3 d, float distance, OcbEntity ignore, OcbRayHit* hit) {
        *hit = { ignore + 1, { s.x + d.x * 2, s.y + d.y * 2, s.z + d.z * 2 }, { -d.x, -d.y, -d.z }, 2.0f };
        return distance > 2.0f ? 1 : 0; };
    api.get_velocity = [](void* c, OcbEntity e, OcbVec3* v) { *v = W(c).items[e].velocity; return 1; };
    api.set_velocity = [](void* c, OcbEntity e, OcbVec3 v) { W(c).items[e].velocity = v; return 1; };
    api.apply_impulse = [](void*, OcbEntity, OcbVec3) { return 1; };
    api.entity_create = [](void* c, const char* name, const OcbTransform* t) -> OcbEntity {
        const OcbEntity id = 1000 + W(c).items.size(); W(c).items[id] = { name, *t }; return id; };
    api.entity_destroy = [](void* c, OcbEntity e) { return static_cast<int32_t>(W(c).items.erase(e)); };
    api.entity_set_parent = [](void* c, OcbEntity e, OcbEntity parent) { W(c).items[e].parent = parent; return 1; };
    api.draw_lines = [](void* c, const OcbVec3* p, int32_t n, float, float, float, float) { W(c).lines.insert(W(c).lines.end(), p, p + n); };
    api.collect_triangles = [](void* c, OcbVec3, OcbVec3, OcbVec3* out, int32_t n) {
        const auto& all = W(c).triangles;
        std::copy_n(all.begin(), std::min<size_t>(n, all.size()), out); return static_cast<int32_t>(all.size()); };
    api.register_command = [](void* c, const char* name, const char*) { W(c).commands.push_back(name); return 1; };
    api.get_screen = [](void* c, OcbScreen* out) { *out = W(c).screen; return W(c).screen.width > 0 ? 1 : 0; };
    api.show_overlay = [](void* c, const uint8_t* p, int32_t w, int32_t h) {
        W(c).overlay.assign(p, p + (p ? size_t(w) * h * 4 : 0)); ++W(c).overlays; return 1; };
    api.capture_input = [](void* c, int32_t devices) { W(c).captured = devices; };
    api.get_input = [](void* c, const char* name) { return W(c).input[name]; };
    return api;
}

static void Write(const fs::path& file, const std::string& text) { std::ofstream(file, std::ios::binary) << text; }

static std::string Property(const OcbManagedApi& api, OcbInstance id, const char* name)
{
    char buffer[256] = "";
    return api.get_property(id, name, buffer, sizeof(buffer)) < 0 ? "<none>" : buffer;
}

static bool TickUntil(const OcbManagedApi& api, const std::function<bool()>& done)
{
    const auto limit = std::chrono::steady_clock::now() + std::chrono::seconds(20);
    while (std::chrono::steady_clock::now() < limit)
    {
        api.tick(0, 0);
        if (done()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    return false;
}

static const char* ProbeV1 = R"(
public enum Mode { Slow, Fast }
public class Probe : Component
{
    [Property] public int Version { get; set; } = 1;
    [Property] public int Awakes, Starts, Updates, Fixed, Reloads, Disables;
    [Property] public Vector3 Offset { get; set; }
    [Property] public Mode Mode { get; set; }
    [Property] public string Text { get; set; } = "";
    [Property] public bool Boom { get; set; }
    [Property] public string Result { get; set; } = "";
    private Probe _friend;
    private List<Probe> _old = new();
    protected override void OnAwake() { Awakes++; _old.Add(this); }
    protected override void OnStart() { Starts++; }
    protected override void OnUpdate()
    {
        Updates++;
        _friend = GameObject.Find("Friend").GetComponent<Probe>();
        if (Boom) throw new Exception("boom");
        if (Text == "move") { WorldPosition = new Vector3(100, 0, 0); WorldRotation = Rotation.FromYaw(90); Text = ""; }
        if (Text == "trace") { var hit = Trace(0, new Vector3(1000, 0, 0)); Result = $"{hit?.Position.x:0.0} {hit?.Normal.x:0}"; Text = ""; }
        if (Text == "cvar") { Result = (OpenCry.Engine.GetCVar("long")?.Length ?? -1) + " " + (OpenCry.Engine.GetCVar("none") == null); Text = ""; }
        if (Text == "velocity") { Velocity = new Vector3(100, 0, 0); Text = ""; }
        if (Text == "destroyfriend") { Result = _friend == null ? "null" : "found"; Text = ""; }
    }
    protected override void OnFixedUpdate() { Fixed++; Result = Time.Delta.ToString("0.000"); }
    protected override void OnDisabled() { Disables++; }
    protected override void OnReloaded() { Reloads++; Result = _friend == null ? "lost" : "friend v" + _friend.Code; }
    public int Code => 1;
}
)";

static std::string Replace(std::string text, const std::string& from, const std::string& to)
{
    const size_t at = text.find(from);
    return at == std::string::npos ? text : text.replace(at, from.size(), to);
}

static const char* Extras = R"(
public class Extras : Component
{
    [Property] public string Text { get; set; } = "";
    [Property] public string Result { get; set; } = "";
    [ConsoleCommand("spawn", Help = "Makes things")] static void Spawn(string name, int count = 1, string note = "") { for (var i = 0; i < count; i++) GameObject.Create(name + note); }
    [ConVar("speed")] public static float Speed { get; set; } = 3;
    protected override void OnUpdate()
    {
        if (Text == "spawn")
        {
            var made = GameObject.Create("Made", new Transform(new Vector3(100, 0, 0)));
            made.SetParent(GameObject);
            made.AddComponent<Extras>(false).Result = "child";
            Result = $"{made.GetComponent<Extras>() == null} ";
            made.GetOrAddComponent<Extras>().Enabled = true;
            Result += made.GetComponent<Extras>().Result + " " + made.Parent.Name;
        }
        if (Text == "remove") { var made = GameObject.Find("Made"); var script = made.GetComponent<Extras>(); made.Destroy(); Result = $"{made.IsValid} {script.IsAlive}"; }
        if (Text == "path")
        {
            var navigation = new Navigation();
            var built = navigation.Build(new BBox(new Vector3(-1000), new Vector3(1000)));
            var path = navigation.FindPath(new Vector3(-150, 0, 0), new Vector3(150, 0, 0), out var complete);
            DebugDraw.Path(path, Color.Red);
            Result = $"{built} {complete} {path.Max(p => MathF.Abs(p.y)) > 90}";
        }
        Text = "";
    }
}
)";

// A 400 x 400 inch floor with a wall across the middle that leaves room at both ends. Written in metres.
static std::vector<OcbVec3> WalledFloor()
{
    const float f = 200 * 0.0254f, w = 100 * 0.0254f, h = 100 * 0.0254f;
    return { { -f, -f, 0 }, { f, -f, 0 }, { f, f, 0 }, { -f, -f, 0 }, { f, f, 0 }, { -f, f, 0 },
             { -w, 0, 0 }, { w, 0, 0 }, { w, 0, h }, { -w, 0, 0 }, { w, 0, h }, { -w, 0, h } };
}

struct Pixel { int r, g, b, a; };
static Pixel At(const World& world, int x, int y)
{
    const uint8_t* p = &world.overlay.at((size_t(y) * world.screen.width + x) * 4);
    return { p[0], p[1], p[2], p[3] };
}
static bool Near(Pixel p, Pixel q) { return std::abs(p.r - q.r) + std::abs(p.g - q.g) + std::abs(p.b - q.b) + std::abs(p.a - q.a) <= 12; }

static const char* PanelV1 = R"(@inherits PanelComponent
<root>
  <div class="button" onclick=@(() => Clicks++)>@Clicks clicks</div>
  <TextEntry @ref="Entry" class="entry" />
  <div class="moved"></div>
  <div class="clip"><div class="wide"></div></div>
  <div class="fade"></div>
</root>
@code {
  [Property] public int Clicks { get; set; }
  [Property] public string Typed { get; set; } = "";
  [Property] public string Version { get; set; } = "";
  TextEntry Entry { get; set; }
  protected override void OnUpdate() { Typed = Entry?.Text ?? ""; Version = "one"; }
  protected override int BuildHash() => Clicks;
}
)";
static const char* PanelStyle = R"(
Screen
{
  position: absolute; width: 100%; height: 100%;
  .button { position: absolute; left: 100px; top: 100px; width: 200px; height: 100px; background-color: #ff0000; border-radius: 40px; pointer-events: all; font-size: 24px; }
  .entry { position: absolute; left: 100px; top: 300px; width: 200px; height: 40px; background-color: #000000; pointer-events: all; color: white; }
  .moved { position: absolute; left: 500px; top: 100px; width: 100px; height: 100px; background-color: #00ff00; transform: translateX(200px); }
  .clip { position: absolute; left: 500px; top: 300px; width: 50px; height: 50px; overflow: hidden; }
  .wide { width: 200px; height: 50px; background-color: #0000ff; flex-shrink: 0; }
  .fade { position: absolute; left: 500px; top: 500px; width: 200px; height: 200px; opacity: 0.5; background: linear-gradient(to right, #000000, #ffffff); }
}
)";

// PAM is raw pixels behind a short text header. Most image viewers open it.
static void WritePicture(const char* file, const World& world)
{
    std::ofstream out(file, std::ios::binary);
    out << "P7\\nWIDTH " << world.screen.width << "\\nHEIGHT " << world.screen.height << "\\nDEPTH 4\\nMAXVAL 255\\nTUPLTYPE RGB_ALPHA\\nENDHDR\\n";
    out.write(reinterpret_cast<const char*>(world.overlay.data()), static_cast<std::streamsize>(world.overlay.size()));
}

int main(int argc, char** argv)
{
    if (argc < 3) return 2;
    World world;
    world.items[1] = { "Main", { {}, 0, 0, 0, 1, 1 } };
    world.items[2] = { "Friend", { {}, 0, 0, 0, 1, 1 } };

    DotNetHost missing;
    CHECK(!missing.Start("/nonexistent", MakeHost(world)));
    CHECK(!missing.Error().empty());

    OcbHostApi wrong = MakeHost(world);
    wrong.version = 99;
    DotNetHost mismatched;
    CHECK(!mismatched.Start(argv[1], wrong));
    CHECK(mismatched.Error().find("different versions") != std::string::npos);

    DotNetHost host;
    if (!host.Start(argv[1], MakeHost(world))) { std::printf("FAIL start: %s\\n", host.Error().c_str()); return 1; }
    const OcbManagedApi& api = host.Api();

    const fs::path scripts = fs::temp_directory_path() / ("ocb_" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(scripts);
    Write(scripts / "Probe.cs", ProbeV1);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    for (auto& error : world.errors) std::printf("  log: %s\\n", error.c_str());

    // Unknown types and bad values are reported, not fatal.
    world.errors.clear();
    CHECK(api.create(1, "Nope", nullptr) == 0);
    CHECK(world.errors.size() == 1);

    // Lifecycle and properties.
    const OcbInstance a = api.create(1, "Probe", R"({"Offset":"1,2.5,3","Mode":"Fast","Text":"caf\\u00e9"})");
    const OcbInstance b = api.create(2, "Probe", nullptr);
    CHECK(a && b && a != b);
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Text") == "caf\\xc3\\xa9");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "0");
    api.tick(1.0, 0.5f);
    api.tick(1.5, 0.5f);
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Updates") == "2");
    api.fixed_tick(0.02f);
    CHECK(Property(api, a, "Fixed") == "1");
    CHECK(Property(api, a, "Result") == "0.020");
    CHECK(api.set_property(a, "Version", "abc") == 0);
    CHECK(api.set_property(a, "Missing", "1") == 0);
    CHECK(api.set_property(999, "Version", "1") == 0);

    // Units: 100 inches forward is 2.54 m along O3DE Y. A yaw of 90 degrees stays about Z.
    api.set_property(a, "Text", "move");
    api.tick(2, 0.5f);
    const OcbTransform moved = world.items[1].transform;
    CHECK(std::fabs(moved.position.y - 2.54f) < 1e-4f && std::fabs(moved.position.x) < 1e-4f);
    CHECK(std::fabs(moved.qz - 0.70710678f) < 1e-4f && std::fabs(moved.qw - 0.70710678f) < 1e-4f);
    api.set_property(a, "Text", "velocity");
    api.tick(2, 0.5f);
    CHECK(std::fabs(world.items[1].velocity.y - 2.54f) < 1e-4f);
    api.set_property(a, "Text", "trace");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "78.7 -1");
    api.set_property(a, "Text", "cvar");
    api.tick(2, 0.5f);
    CHECK(Property(api, a, "Result") == "1000 True");

    // Editor description.
    std::string description(api.describe_types(nullptr, 0) + 1, '\\0');
    api.describe_types(description.data(), static_cast<int32_t>(description.size()));
    CHECK(description.find("\\"Offset\\"") != std::string::npos);

    // Broken code keeps the old version alive.
    const std::string before = Property(api, a, "Updates");
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Probe : Component { broken");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Version") == "1");

    // Good code replaces it, keeping handles, state and links between scripts.
    std::string v2 = Replace(ProbeV1, "Code => 1", "Code => 2");
    v2 = Replace(v2, "[Property] public string Text", "[Property] public int Added { get; set; } = 7;\\n    [Property] public string Text");
    Write(scripts / "Probe.cs", v2);
    CHECK(TickUntil(api, [&] { return Property(api, a, "Reloads") == "1"; }));
    CHECK(Property(api, a, "Result") == "friend v2");
    CHECK(Property(api, a, "Offset") == "1,2.5,3");
    CHECK(Property(api, a, "Mode") == "Fast");
    CHECK(Property(api, a, "Awakes") == "1");
    CHECK(Property(api, a, "Starts") == "1");
    CHECK(Property(api, a, "Added") == "7");
    CHECK(std::stoi(Property(api, a, "Updates")) > std::stoi(before));

    // Removing a class that is in use is refused.
    world.errors.clear();
    Write(scripts / "Probe.cs", "public class Other : Component { }");
    CHECK(TickUntil(api, [&] { return !world.errors.empty(); }));
    CHECK(Property(api, a, "Reloads") == "1");

    // A script that throws is paused, and the other one carries on.
    world.errors.clear();
    api.set_property(a, "Boom", "true");
    api.tick(3, 0.5f);
    const std::string stopped = Property(api, a, "Updates"), running = Property(api, b, "Updates");
    api.tick(3, 0.5f);
    CHECK(world.errors.size() == 1);
    CHECK(Property(api, a, "Updates") == stopped);
    CHECK(Property(api, b, "Updates") != running);

    CHECK(api.set_enabled(b, 0) == 1);
    CHECK(Property(api, b, "Disables") == "1");

    // A script can start switched off. It wakes up, but does not run or answer a lookup until it is switched on.
    const OcbInstance off = api.create(3, "Probe", R"({"Enabled":"false"})");
    api.tick(3, 0.5f);
    CHECK(Property(api, off, "Awakes") == "1" && Property(api, off, "Starts") == "0" && Property(api, off, "Enabled") == "False");
    CHECK(api.set_property(off, "Enabled", "true") == 1);
    api.tick(3, 0.5f);
    CHECK(Property(api, off, "Starts") == "1" && Property(api, off, "Updates") == "1" && Property(api, off, "Enabled") == "True");
    api.destroy(off);
    api.destroy(b);
    api.destroy(b);
    CHECK(Property(api, b, "Version") == "<none>");
    api.destroy(a);

    // Objects, console commands, debug lines and navigation.
    world.errors.clear();
    Write(scripts / "Probe.cs", Extras);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    world.items[1] = { "Main", { {}, 0, 0, 0, 1, 1 } };
    const OcbInstance extras = api.create(1, "Extras", nullptr);
    const auto run = [&](const char* text) { api.set_property(extras, "Text", text); api.tick(3, 0.1f); return Property(api, extras, "Result"); };
    CHECK(run("spawn") == "True child Main");
    CHECK(run("remove") == "False False");
    CHECK(std::count(world.commands.begin(), world.commands.end(), "spawn") == 1);
    CHECK(api.run_command("spawn \\"Big Box\\" 2 far away") == 1);
    CHECK(std::count_if(world.items.begin(), world.items.end(), [](auto& i) { return i.second.name == "Big Boxfar away"; }) == 2);
    CHECK(api.run_command("speed 4.5") == 1);
    CHECK(!world.infos.empty() && world.infos.back() == "speed = 4.5");
    CHECK(world.errors.empty());
    CHECK(api.run_command("spawn") == 0);
    CHECK(api.run_command("spawn a b") == 0);
    CHECK(api.run_command("nothing") == 0);
    CHECK(world.errors.size() == 2);
    world.triangles = WalledFloor();
    const std::string path = run("path");
    CHECK(path == "True True True");
    if (path != "True True True") std::printf("  path: %s\\n", path.c_str());
    CHECK(world.lines.size() >= 6 && world.lines.size() % 2 == 0);
    api.destroy(extras);

    // Panels: markup, styles, input, reload.
    world.errors.clear();
    fs::remove(scripts / "Probe.cs");
    Write(scripts / "Screen.razor", PanelV1);
    Write(scripts / "Screen.razor.scss", PanelStyle);
    CHECK(api.load_scripts(scripts.string().c_str()) == 1);
    OcbInstance panel = api.create(1, "Screen", nullptr); // no screen yet, so no panel and no error
    api.tick(4, 0.1f);
    CHECK(panel && world.overlays == 0 && world.errors.empty());

    world.screen = { 1920, 1080, 0, 0 }; // the renderer is ready later than the script, and the panel follows
    double now = 5;
    const auto frames = [&](int count) { for (int i = 0; i < count; ++i) api.tick(now += 0.05, 0.05f); };
    const auto point = [&](float x, float y) { world.screen.cursor_x = x / 1920; world.screen.cursor_y = y / 1080; frames(1); };
    const auto press = [&](const char* channel) { api.input_event(channel, 1); frames(1); api.input_event(channel, 0); frames(3); };
    frames(3);
    for (auto& error : world.errors) std::printf("  log: %s\\n", error.c_str());
    CHECK(world.overlays > 0);
    if (world.overlay.empty()) { std::printf("no picture\\n"); return 1; }
    CHECK(Near(At(world, 120, 180), { 255, 0, 0, 255 })); // inside the button
    CHECK(At(world, 297, 197).a == 0); // its round corner, on the side that the text does not reach in any font
    CHECK(At(world, 550, 150).a == 0 && Near(At(world, 750, 150), { 0, 255, 0, 255 })); // moved by its transform
    CHECK(Near(At(world, 525, 325), { 0, 0, 255, 255 }) && At(world, 600, 325).a == 0); // clipped
    CHECK(std::abs(At(world, 600, 600).a - 128) < 4 && std::abs(At(world, 600, 600).r - 128) < 12 && At(world, 510, 600).r < 30); // half see-through
    bool text = false;
    for (int x = 100; x < 300; ++x) for (int y = 100; y < 200; ++y) text |= At(world, x, y).g > 200;
    CHECK(text);
    CHECK(world.captured == OCB_CAPTURE_CURSOR); // clicks beside the panels still belong to the game

    const int still = world.overlays;
    frames(5);
    CHECK(world.overlays == still); // nothing changed, nothing sent

    point(200, 150);
    CHECK(world.captured == (OCB_CAPTURE_CURSOR | OCB_CAPTURE_MOUSE));
    press("mouse_button_left");
    CHECK(Property(api, panel, "Clicks") == "1");
    CHECK(world.overlays > still);
    point(700, 700);
    press("mouse_button_left");
    CHECK(Property(api, panel, "Clicks") == "1");
    point(200, 320);
    api.text_input("a"); // no field has the keyboard
    api.input_event("keyboard_key_alphanumeric_A", 1);
    press("mouse_button_left");
    api.text_input("a"); // the key is down since before the click
    frames(1);
    api.input_event("keyboard_key_alphanumeric_A", 0);
    api.text_input("h\\xc3\\xa9y");
    frames(2);
    press("keyboard_key_edit_backspace");
    CHECK(Property(api, panel, "Typed") == "h\\xc3\\xa9");
    CHECK(world.captured == (OCB_CAPTURE_CURSOR | OCB_CAPTURE_MOUSE | OCB_CAPTURE_KEYBOARD));
    point(700, 700);
    press("mouse_button_left");
    CHECK(world.captured == OCB_CAPTURE_CURSOR); // a click elsewhere gives the keyboard back
    if (argc > 3) WritePicture(argv[3], world);

    Write(scripts / "Screen.razor.scss", Replace(PanelStyle, "#ff0000", "#ff00ff"));
    CHECK(TickUntil(api, [&] { now += 0.05; api.tick(now, 0.05f); return Near(At(world, 120, 180), { 255, 0, 255, 255 }); }));
    Write(scripts / "Screen.razor", Replace(PanelV1, "\\"one\\"", "\\"two\\""));
    CHECK(TickUntil(api, [&] { now += 0.05; api.tick(now, 0.05f); return Property(api, panel, "Version") == "two"; }));
    frames(3);
    CHECK(Property(api, panel, "Clicks") == "1");
    CHECK(Near(At(world, 120, 180), { 255, 0, 255, 255 }));
    api.set_enabled(panel, 0);
    frames(3);
    CHECK(world.overlay.empty() && world.captured == 0);
    api.destroy(panel);
    for (auto& error : world.errors) std::printf("  log: %s\\n", error.c_str());
    CHECK(world.errors.empty());
    world.items.clear();

    // The shipped samples, copied so the test never writes to them.
    world.errors.clear();
    CHECK(api.load_scripts(argv[2]) == 1);
    world.items[1] = { "Player", { { 0, 1, 0 }, 0, 0, 0, 1, 1 } };
    world.items[3] = { "Frame", { { 5, 0, 0 }, 0, 0, 0.70710678f, 0.70710678f, 1 } };
    world.items[2] = { "DoorA", { {}, 0, 0, 0, 1, 1 } };
    world.items[4] = { "DoorB", { { 50, 0, 0 }, 0, 0, 0, 1, 1 }, {}, 3 };
    const OcbInstance door = api.create(2, "Door", nullptr), far = api.create(4, "Door", nullptr);
    CHECK(door && far);
    api.tick(4, 0.1f);
    world.input["keyboard_key_alphanumeric_E"] = 1;
    for (int i = 0; i < 20; ++i) api.tick(4 + i * 0.1, 0.1f);
    CHECK(std::fabs(world.items[2].transform.qz - 0.70710678f) < 1e-3f); // open
    CHECK(std::fabs(world.items[4].transform.qz) < 1e-3f); // out of reach, still closed
    for (auto& error : world.errors) std::printf("  log: %s\\n", error.c_str());
    CHECK(world.errors.empty());

    // The guard goes around the wall, and the sample panel opens, takes text and closes.
    world.triangles = WalledFloor();
    world.items[1].transform.position = { 0, 3.5f, 0 };
    world.items[5] = { "Guard", { { 0, -3.5f, 0 }, 0, 0, 0, 1, 1 } };
    const OcbInstance guard = api.create(5, "Guard", nullptr);
    float detour = 0;
    now += 1;
    for (int i = 0; i < 200; ++i) { frames(1); detour = std::max(detour, std::fabs(world.items[5].transform.position.x)); }
    CHECK(guard && detour > 2.5f);
    CHECK(std::fabs(world.items[5].transform.position.y - 3.5f) < 0.3f && std::fabs(world.items[5].transform.position.x) < 0.3f);

    const OcbInstance hud = api.create(1, "Hud", nullptr);
    frames(20);
    const auto bar = At(world, 150, 1022); // the filled part, red to orange
    CHECK(hud && bar.r > 180 && bar.b < 80 && bar.a == 255);
    CHECK(world.captured == 0);
    CHECK(api.run_command("hurt 30") == 1);
    frames(20);
    CHECK(Property(api, hud, "Health") == "50");
    const auto key = [&](const char* name) { world.input[name] = 1; press(name); world.input[name] = 0; frames(2); };
    for (const int open : { OCB_CAPTURE_CURSOR, 0, OCB_CAPTURE_CURSOR })
    {
        key("keyboard_key_edit_tab");
        frames(4);
        CHECK(world.captured == open);
    }
    CHECK(Near(At(world, 960, 540 - 130), { 29, 36, 48, 255 }));
    if (argc > 4) WritePicture(argv[4], world);
    point(900, 513);
    press("mouse_button_left");
    CHECK(world.captured == (OCB_CAPTURE_CURSOR | OCB_CAPTURE_MOUSE | OCB_CAPTURE_KEYBOARD));
    point(960, 630); // Resume closes the menu with the text field still in use
    press("mouse_button_left");
    CHECK(world.captured == 0);

    host.Stop();
    CHECK(!host.IsRunning());
    fs::remove_all(scripts);
    std::printf(g_failures ? "%d checks failed\\n" : "All bridge checks passed\\n", g_failures);
    return g_failures != 0;
}
'''

FILES['OpenCryBridge/Tests/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
# Everything here builds without O3DE. Run Scripts/setup.py first, then:
#   cmake -B build && cmake --build build && ctest --test-dir build --output-on-failure

find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(GEM ${CMAKE_CURRENT_SOURCE_DIR}/..)

add_executable(HeadersTests HeadersTests.c ${GEM}/Code/Source/OpenHeaders/OpenHeaders.c PosixCpp.cpp)
target_include_directories(HeadersTests PRIVATE ${GEM}/Code/Include)
add_test(NAME Headers COMMAND HeadersTests)

add_executable(BridgeTests BridgeTests.cpp ${GEM}/Code/Source/Host/DotNetHost.cpp)
target_include_directories(BridgeTests PRIVATE ${GEM}/Code/Include)
target_compile_features(BridgeTests PRIVATE cxx_std_17)
target_link_libraries(BridgeTests PRIVATE ${CMAKE_DL_LIBS})
set_target_properties(BridgeTests PROPERTIES ENABLE_EXPORTS ON) # so .NET can see the functions this program must not lend it
add_test(NAME Bridge COMMAND BridgeTests ${GEM}/Managed/bin/runtime ${GEM}/Samples/Scripts)

add_test(NAME ConvertScene COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test_convert_scene.py)
'''

FILES['OpenCryBridge/Tests/HeadersTests.c'] = '''
/* SPDX-License-Identifier: Apache-2.0 OR MIT */
#include <OpenHeaders/OpenHeaders.h>
#include <OpenHeaders/Posix.h>
#include <OpenHeaders/StandardC.h>
#include <OpenHeaders/WindowsApi.h>

int main(int argc, char** argv)
{
    static const char* kinds[] = { "std", "posix", "win", "open", "gpl", "vendor", "none" };
    size_t found[7] = { 0 }, total[7] = { 0 }, i;
    int failures = 0;
    for (i = 0; i < OpenHeaders_Count(); ++i)
    {
        const OpenHeadersEntry* entry = OpenHeaders_At(i);
        ++total[entry->kind];
        found[entry->kind] += entry->available != 0;
        failures += entry->kind == OPENHEADERS_KIND_STD && !entry->available && strcmp(entry->header, "threads.h") != 0;
        if (argc > 1 && strcmp(argv[1], "--list") == 0)
        {
            printf("%-4s %-7s %-36s %s\\n", entry->available ? "yes" : "", kinds[entry->kind], entry->requested, entry->note);
        }
    }
    for (i = 0; i < 7; ++i)
    {
        printf("%-7s %3zu of %3zu available\\n", kinds[i], found[i], total[i]);
    }
    failures += OpenHeaders_At(OpenHeaders_Count()) != NULL;
    failures += OpenHeaders_Find("no/such.h") != NULL || OpenHeaders_Find("") != NULL || OpenHeaders_Find(NULL) != NULL;
    failures += strcmp(OpenHeaders_Find("flac.h")->header, "FLAC/all.h") != 0;
    printf(failures ? "%d failures\\n" : "Header catalog passed\\n", failures);
    return failures != 0;
}
'''

FILES['OpenCryBridge/Tests/PosixCpp.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
// The umbrella headers must also compile as C++.
#include <OpenHeaders/OpenHeaders.h>
#include <OpenHeaders/Posix.h>
#include <OpenHeaders/StandardC.h>
#include <OpenHeaders/WindowsApi.h>
'''

FILES['OpenCryBridge/Tests/test_convert_scene.py'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Scripts"))
import convert_scene  # noqa: E402


def multiply(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def from_euler(degrees):
    """X, then Y, then Z, the order O3DE uses for "Rotate"."""
    half = [math.radians(d) / 2 for d in degrees]
    x, y, z = [tuple(math.sin(h) if i == axis else 0.0 for i in range(3)) + (math.cos(h),) for axis, h in enumerate(half)]
    return multiply(multiply(x, y), z)


SCENE = {
    "GameObjects": [{
        "__guid": "a", "Name": "Door", "Position": "100,0,0", "Rotation": "0,0,0.70710678,0.70710678", "Scale": "1,1,4",
        "Components": [
            {"__type": "Door", "__guid": "c", "OpenAngle": 90, "Locked": True, "OnComponentStart": None, "Sounds": ["x"]},
            {"__type": "Sandbox.ModelRenderer", "Model": "door.vmdl"},
        ],
        "Children": [{"__guid": "b", "Name": "Handle", "Position": "0,10,0"}],
    }]
}


def component(entity, type_name):
    return next(c for c in entity["Components"].values() if c["$type"].endswith(type_name))


class ConvertScene(unittest.TestCase):
    def test_rotations_survive(self):
        for q in [(0, 0, 0, 1), (0.1, -0.2, 0.3, 0.9), (0.5, 0.5, -0.5, 0.5), (0, 0.70710678, 0, 0.70710678), (0.3, 0.6, 0.1, -0.7), (0, 0, 1, 0)]:
            size = math.sqrt(sum(v * v for v in q))
            back = from_euler(convert_scene.euler_degrees(q))
            self.assertAlmostEqual(abs(sum(a * b / size for a, b in zip(q, back))), 1, places=5, msg=q)

    def test_scene(self):
        prefab, unmapped = convert_scene.convert(SCENE, "Level")
        door, handle = prefab["Entities"].values()
        self.assertEqual((door["Name"], handle["Name"]), ("Door", "Handle"))
        placed = component(door, "TransformComponent")
        for got, want in zip(placed["Transform Data"]["Translate"], (0, 2.54, 0)):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(placed["Transform Data"]["Rotate"][2], 90, places=3)
        self.assertEqual(placed["Parent Entity"], prefab["ContainerEntity"]["Id"])
        self.assertEqual(component(handle, "TransformComponent")["Parent Entity"], door["Id"])
        self.assertEqual(component(door, "EditorEntitySortComponent")["Child Entity Order"], [handle["Id"]])
        script = component(door, "GenericComponentWrapper")["m_template"]
        self.assertEqual((script["Class"], script["Properties"]), ("Door", {"OpenAngle": "90", "Locked": "true"}))
        self.assertEqual([u["what"] for u in unmapped],
                         ["non-uniform scale averaged", "Door.Sounds", "component Sandbox.ModelRenderer"])
        self.assertEqual(prefab, convert_scene.convert(SCENE, "Level")[0], "conversion must be repeatable")

    def test_disabled(self):
        script = lambda name, **fields: {"__type": name, **fields}
        prefab, unmapped = convert_scene.convert({"GameObjects": [
            {"__guid": "a", "Name": "Off", "Enabled": False, "Tags": "player", "Children": [{"__guid": "b", "Name": "Child", "Enabled": True}]},
            {"__guid": "c", "Name": "On", "Flags": 2048, "Components": [script("A", __enabled=False), script("B", __enabled=True)]},
            {"__guid": "d", "__Prefab": "prefabs/box.prefab"},
        ]}, "Level")
        off, child, on, box = prefab["Entities"].values()
        self.assertEqual([e.get("IsRuntimeActive", True) for e in (off, child, on, box)], [False, False, True, True])
        self.assertEqual([component(e, "EditorOnlyEntityComponent").get("IsEditorOnly", False) for e in (off, on)], [False, True])
        scripts = [c["m_template"] for c in on["Components"].values() if c["$type"] == "GenericComponentWrapper"]
        self.assertEqual([(s["Class"], s["Properties"]) for s in scripts], [("A", {"Enabled": "false"}), ("B", {})])
        self.assertEqual(box["Name"], "box")
        self.assertEqual([u["what"] for u in unmapped], ["tags", "starts inactive, with its children", "nested prefab instance"])

    def test_empty_scene(self):
        self.assertEqual(convert_scene.convert({"GameObjects": None}, "x")[0]["Entities"], {})

    def test_rejects_other_json(self):
        with self.assertRaises(ValueError):
            convert_scene.convert({"x": 1}, "x")


if __name__ == "__main__":
    unittest.main()
'''

FILES['OpenCryBridge/gem.json'] = '''
{
    "gem_name": "OpenCryBridge",
    "version": "0.2.0",
    "display_name": "OpenCry Bridge (C# and s&box libraries)",
    "license": "Apache-2.0 OR MIT",
    "license_url": "https://opensource.org/licenses/MIT",
    "origin": "OpenCryBridge contributors",
    "origin_url": "",
    "type": "Code",
    "summary": "C# scripting with hot reload for O3DE, joined to the MIT-licensed s&box libraries through O3DE's CryCommon layer. No Source 2 and no closed packages.",
    "canonical_tags": ["Gem"],
    "user_tags": ["Scripting", "CSharp", "sbox", "Interop"],
    "platforms": ["Linux", "Windows"],
    "icon_path": "",
    "requirements": "The .NET 10 SDK. Run Scripts/setup.py once before building.",
    "documentation_url": "",
    "dependencies": [],
    "repo_uri": "",
    "compatible_engines": [],
    "engine_api_dependencies": []
}
'''

FILES['OpenCryBridgeUi/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

o3de_gem_setup("OpenCryBridgeUi")
add_subdirectory(Code)
'''

FILES['OpenCryBridgeUi/Code/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

o3de_pal_dir(pal_dir ${CMAKE_CURRENT_LIST_DIR}/Platform/${PAL_PLATFORM_NAME} "${gem_restricted_path}" "${gem_path}" "${gem_parent_relative_path}")
include(${pal_dir}/PAL_${PAL_PLATFORM_NAME_LOWERCASE}.cmake OPTIONAL)
if(NOT PAL_TRAIT_OPENCRYBRIDGEUI_SUPPORTED)
    return()
endif()

ly_add_target(
    NAME ${gem_name} ${PAL_TRAIT_MONOLITHIC_DRIVEN_MODULE_TYPE}
    NAMESPACE Gem
    FILES_CMAKE
        opencrybridgeui_files.cmake
    INCLUDE_DIRECTORIES
        PRIVATE
            Source
    BUILD_DEPENDENCIES
        PRIVATE
            AZ::AzCore
            AZ::AzFramework
            Legacy::CryCommon
            Gem::Atom_RPI.Public
            Gem::LyShine.Clients.API
            Gem::OpenCryBridge.API
)

ly_add_source_properties(
    SOURCES
        Source/Module.cpp
    PROPERTY COMPILE_DEFINITIONS
        VALUES
            O3DE_GEM_NAME=${gem_name}
            O3DE_GEM_VERSION=${gem_version}
)

# Servers have no screen, so they do not load it.
foreach(variant Clients Unified Tools)
    ly_create_alias(NAME ${gem_name}.${variant} NAMESPACE Gem TARGETS Gem::${gem_name})
endforeach()

o3de_add_variant_dependencies_for_gem_dependencies(GEM_NAME ${gem_name} VARIANTS Clients Unified Tools)
'''

FILES['OpenCryBridgeUi/Code/Platform/Android/PAL_android.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGEUI_SUPPORTED FALSE)
'''

FILES['OpenCryBridgeUi/Code/Platform/Linux/PAL_linux.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGEUI_SUPPORTED TRUE)
'''

FILES['OpenCryBridgeUi/Code/Platform/Mac/PAL_mac.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGEUI_SUPPORTED FALSE)
'''

FILES['OpenCryBridgeUi/Code/Platform/Windows/PAL_windows.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGEUI_SUPPORTED TRUE)
'''

FILES['OpenCryBridgeUi/Code/Platform/iOS/PAL_ios.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYBRIDGEUI_SUPPORTED FALSE)
'''

FILES['OpenCryBridgeUi/Code/Source/Module.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "OverlayComponent.h"

#include <AzCore/Memory/SystemAllocator.h>
#include <AzCore/Module/Module.h>

namespace OpenCryBridgeUi
{
    class Module : public AZ::Module
    {
    public:
        AZ_RTTI(Module, "{B5E1A7F4-3C0D-4F0E-8D8A-2F6C4E9B1D53}", AZ::Module);
        AZ_CLASS_ALLOCATOR(Module, AZ::SystemAllocator);

        Module()
        {
            m_descriptors.push_back(OverlayComponent::CreateDescriptor());
        }

        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<OverlayComponent>() };
        }
    };
} // namespace OpenCryBridgeUi

#if defined(O3DE_GEM_NAME)
AZ_DECLARE_MODULE_CLASS(AZ_JOIN(Gem_, O3DE_GEM_NAME), OpenCryBridgeUi::Module)
#else
AZ_DECLARE_MODULE_CLASS(Gem_OpenCryBridgeUi, OpenCryBridgeUi::Module)
#endif
'''

FILES['OpenCryBridgeUi/Code/Source/OverlayComponent.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "OverlayComponent.h"

#include <Atom/RHI/RHIUtils.h>
#include <Atom/RPI.Public/Image/ImageSystemInterface.h>
#include <Atom/RPI.Public/Image/StreamingImagePool.h>
#include <AzCore/Serialization/SerializeContext.h>
#include <LyShine/IDraw2d.h>

namespace OpenCryBridgeUi
{
    AZ_COMPONENT_IMPL(OverlayComponent, "OpenCryBridgeOverlayComponent", "{0E8B8B0D-6C2B-4C5C-9E0B-5B0C1D7A9F42}");

    void OverlayComponent::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<OverlayComponent, AZ::Component>()->Version(1);
        }
    }

    void OverlayComponent::GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided)
    {
        provided.push_back(AZ_CRC_CE("OpenCryBridgeOverlayService"));
    }

    void OverlayComponent::GetIncompatibleServices(AZ::ComponentDescriptor::DependencyArrayType& incompatible)
    {
        incompatible.push_back(AZ_CRC_CE("OpenCryBridgeOverlayService"));
    }

    void OverlayComponent::Activate()
    {
        AZ::TickBus::Handler::BusConnect();
    }

    void OverlayComponent::Deactivate()
    {
        AZ::TickBus::Handler::BusDisconnect();
        m_image = nullptr;
    }

    bool OverlayComponent::GetSize(int32_t& width, int32_t& height) const
    {
        const IDraw2d* draw = AZ::RHI::IsNullRHI() ? nullptr : Draw2dHelper::GetDefaultDraw2d();
        if (!draw)
        {
            return false;
        }
        width = static_cast<int32_t>(draw->GetViewportWidth());
        height = static_cast<int32_t>(draw->GetViewportHeight());
        return width > 0 && height > 0;
    }

    bool OverlayComponent::Show(const uint8_t* pixels, int32_t width, int32_t height)
    {
        if (!pixels)
        {
            m_image = nullptr;
            return true;
        }
        auto* images = AZ::RPI::ImageSystemInterface::Get();
        if (!images || !images->GetSystemStreamingPool())
        {
            return false;
        }
        // Draw2d writes what it reads straight to the screen. With an _SRGB format every colour would come out too dark.
        // A new image each time leaves the one that the GPU may still be reading alone. The panels send only changes.
        auto image = AZ::RPI::StreamingImage::CreateFromCpuData(*images->GetSystemStreamingPool(), AZ::RHI::ImageDimension::Image2D,
            AZ::RHI::Size(width, height, 1), AZ::RHI::Format::R8G8B8A8_UNORM, pixels, static_cast<size_t>(width) * height * 4);
        if (!image)
        {
            return false;
        }
        m_image = image;
        return true;
    }

    void OverlayComponent::OnTick(float, AZ::ScriptTimePoint)
    {
        int32_t width = 0;
        int32_t height = 0;
        if (m_image && GetSize(width, height))
        {
            // Deferred, because LyShine draws its own canvases later in the frame and then these on top.
            Draw2dHelper draw(true);
            draw.SetImageClamp(true);
            draw.DrawImage(m_image, AZ::Vector2::CreateZero(), AZ::Vector2(static_cast<float>(width), static_cast<float>(height)));
        }
    }

    int OverlayComponent::GetTickOrder()
    {
        return AZ::TICK_PRE_RENDER; // after the scripts, which run at TICK_GAME
    }
} // namespace OpenCryBridgeUi
'''

FILES['OpenCryBridgeUi/Code/Source/OverlayComponent.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/OpenCryBridgeBus.h>

#include <Atom/RPI.Public/Image/StreamingImage.h>
#include <AzCore/Component/Component.h>
#include <AzCore/Component/TickBus.h>

namespace OpenCryBridgeUi
{
    //! Draws the picture of the C# panels over the game and over LyShine canvases.
    class OverlayComponent
        : public AZ::Component
        , public OpenCryBridge::OverlayInterface::Registrar
        , private AZ::TickBus::Handler
    {
    public:
        AZ_COMPONENT_DECL(OverlayComponent);

        static void Reflect(AZ::ReflectContext* context);
        static void GetProvidedServices(AZ::ComponentDescriptor::DependencyArrayType& provided);
        static void GetIncompatibleServices(AZ::ComponentDescriptor::DependencyArrayType& incompatible);

        bool GetSize(int32_t& width, int32_t& height) const override;
        bool Show(const uint8_t* pixels, int32_t width, int32_t height) override;

    private:
        void Activate() override;
        void Deactivate() override;
        void OnTick(float deltaTime, AZ::ScriptTimePoint time) override;
        int GetTickOrder() override;

        AZ::Data::Instance<AZ::RPI::StreamingImage> m_image;
    };
} // namespace OpenCryBridgeUi
'''

FILES['OpenCryBridgeUi/Code/opencrybridgeui_files.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(FILES
    Source/Module.cpp
    Source/OverlayComponent.cpp
    Source/OverlayComponent.h
)
'''

FILES['OpenCryBridgeUi/LICENSE.txt'] = '''
OpenCryBridge is available under either of these licenses, at your choice:

  * Apache License, Version 2.0   https://www.apache.org/licenses/LICENSE-2.0
  * MIT License                   (text below)

This matches Open 3D Engine. SPDX-License-Identifier: Apache-2.0 OR MIT

Scripts/import_sbox.py downloads s&box sources, Copyright (c) 2025 Facepunch Studios Ltd, which are
MIT-licensed, and stores their license beside them in External/sbox. They are not part of this
repository. If you distribute a build that contains them, include External/sbox/LICENSE.md and the
notices in External/sbox/thirdpartylegalnotices.

----------------------------------------------------------------------------------------------------
MIT License

Copyright (c) 2026 OpenCryBridge contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
'''

FILES['OpenCryBridgeUi/gem.json'] = '''
{
    "gem_name": "OpenCryBridgeUi",
    "version": "0.1.0",
    "display_name": "OpenCry Bridge UI (s&box panels through LyShine)",
    "license": "Apache-2.0 OR MIT",
    "license_url": "https://opensource.org/licenses/MIT",
    "origin": "OpenCryBridge contributors",
    "origin_url": "",
    "type": "Code",
    "summary": "Shows the C# panels of OpenCryBridge on the game screen with LyShine, O3DE's CryEngine-derived UI layer.",
    "canonical_tags": ["Gem"],
    "user_tags": ["UI", "CSharp", "sbox"],
    "platforms": ["Linux", "Windows"],
    "icon_path": "",
    "requirements": "",
    "documentation_url": "",
    "dependencies": ["OpenCryBridge", "LyShine", "Atom_RPI"],
    "repo_uri": "",
    "compatible_engines": [],
    "engine_api_dependencies": []
}
'''

FILES['OpenCryCommunity/Assets/Passes/OpenCryCommunity/AutoLoadPassTemplates.azasset'] = '''
{
    "Type": "JsonSerialization",
    "Version": 1,
    "ClassName": "AssetAliasesSourceData",
    "ClassData": {
        "AssetPaths": [
            {
                "Name": "OpenCryComicsParentTemplate",
                "Path": "Passes/OpenCryCommunity/ComicsParent.pass"
            },
            {
                "Name": "OpenCryComicsCopyTemplate",
                "Path": "Passes/OpenCryCommunity/ComicsCopy.pass"
            },
            {
                "Name": "OpenCryComicsTemplate",
                "Path": "Passes/OpenCryCommunity/Comics.pass"
            }
        ]
    }
}
'''

FILES['OpenCryCommunity/Assets/Passes/OpenCryCommunity/Comics.pass'] = '''
{
    "Type": "JsonSerialization",
    "Version": 1,
    "ClassName": "PassAsset",
    "ClassData": {
        "PassTemplate": {
            "Name": "OpenCryComicsTemplate",
            "PassClass": "OpenCryComicsPass",
            "Slots": [
                {
                    "Name": "Color",
                    "ShaderInputName": "m_color",
                    "SlotType": "Input",
                    "ScopeAttachmentUsage": "Shader"
                },
                {
                    "Name": "Depth",
                    "SlotType": "Input",
                    "ScopeAttachmentUsage": "Shader",
                    "ImageViewDesc": {
                        "AspectFlags": [
                            "Depth"
                        ]
                    },
                    "ShaderInputName": "m_depth"
                },
                {
                    "Name": "InputOutput",
                    "SlotType": "InputOutput",
                    "ScopeAttachmentUsage": "RenderTarget"
                }
            ],
            "PassData": {
                "$type": "FullscreenTrianglePassData",
                "ShaderAsset": {
                    "FilePath": "Shaders/OpenCryCommunity/Comics.shader"
                }
            }
        }
    }
}
'''

FILES['OpenCryCommunity/Assets/Passes/OpenCryCommunity/ComicsCopy.pass'] = '''
{
    "Type": "JsonSerialization",
    "Version": 1,
    "ClassName": "PassAsset",
    "ClassData": {
        "PassTemplate": {
            "Name": "OpenCryComicsCopyTemplate",
            "PassClass": "FullScreenTriangle",
            "Slots": [
                {
                    "Name": "Input",
                    "SlotType": "Input",
                    "ScopeAttachmentUsage": "Shader"
                },
                {
                    "Name": "Output",
                    "SlotType": "Output",
                    "ScopeAttachmentUsage": "RenderTarget",
                    "LoadStoreAction": {
                        "LoadAction": "DontCare"
                    }
                }
            ],
            "ImageAttachments": [
                {
                    "Name": "Picture",
                    "SizeSource": {
                        "Source": {
                            "Pass": "This",
                            "Attachment": "Input"
                        }
                    },
                    "FormatSource": {
                        "Pass": "This",
                        "Attachment": "Input"
                    },
                    "ImageDescriptor": {
                        "SharedQueueMask": "Graphics"
                    }
                }
            ],
            "Connections": [
                {
                    "LocalSlot": "Output",
                    "AttachmentRef": {
                        "Pass": "This",
                        "Attachment": "Picture"
                    }
                }
            ],
            "PassData": {
                "$type": "FullscreenTrianglePassData",
                "ShaderAsset": {
                    "FilePath": "Shaders/PostProcessing/FullscreenCopy.shader"
                }
            }
        }
    }
}
'''

FILES['OpenCryCommunity/Assets/Passes/OpenCryCommunity/ComicsParent.pass'] = '''
{
    "Type": "JsonSerialization",
    "Version": 1,
    "ClassName": "PassAsset",
    "ClassData": {
        "PassTemplate": {
            "Name": "OpenCryComicsParentTemplate",
            "PassClass": "ParentPass",
            "Slots": [
                {
                    "Name": "InputOutput",
                    "SlotType": "InputOutput",
                    "ScopeAttachmentUsage": "RenderTarget"
                },
                {
                    "Name": "Depth",
                    "SlotType": "Input",
                    "ScopeAttachmentUsage": "Shader",
                    "ImageViewDesc": {
                        "AspectFlags": [
                            "Depth"
                        ]
                    }
                }
            ],
            "PassRequests": [
                {
                    "Name": "Copy",
                    "TemplateName": "OpenCryComicsCopyTemplate",
                    "Connections": [
                        {
                            "LocalSlot": "Input",
                            "AttachmentRef": {
                                "Pass": "Parent",
                                "Attachment": "InputOutput"
                            }
                        }
                    ]
                },
                {
                    "Name": "Comics",
                    "TemplateName": "OpenCryComicsTemplate",
                    "Connections": [
                        {
                            "LocalSlot": "Color",
                            "AttachmentRef": {
                                "Pass": "Copy",
                                "Attachment": "Output"
                            }
                        },
                        {
                            "LocalSlot": "Depth",
                            "AttachmentRef": {
                                "Pass": "Parent",
                                "Attachment": "Depth"
                            }
                        },
                        {
                            "LocalSlot": "InputOutput",
                            "AttachmentRef": {
                                "Pass": "Parent",
                                "Attachment": "InputOutput"
                            }
                        }
                    ]
                }
            ]
        }
    }
}
'''

FILES['OpenCryCommunity/Assets/ShaderLib/OpenCryCommunity/SimplexNoise.azsli'] = '''
// Copyright (C) 2011 Ashima Arts. All rights reserved.
// SPDX-License-Identifier: MIT
//
// SimplexNoise(p) for float2, float3 and float4, about -1 to 1. No textures or arrays.
// Authors: Ian McEwan, Ashima Arts, and Stefan Gustavson. Converted to AZSL from the original GLSL of
// https://github.com/ashima/webgl-noise at 6abed1e77ed1. License text: Licenses/webgl-noise.txt
#pragma once

float3 SimplexNoiseMod289(float3 x) {
  return x - floor(x * (1.0 / 289.0)) * 289.0;
}

float2 SimplexNoiseMod289(float2 x) {
  return x - floor(x * (1.0 / 289.0)) * 289.0;
}

float3 SimplexNoisePermute(float3 x) {
  return SimplexNoiseMod289(((x*34.0)+10.0)*x);
}

float SimplexNoise(float2 v)
{
  const float4 C = float4(0.211324865405187,  // (3.0-sqrt(3.0))/6.0
                      0.366025403784439,  // 0.5*(sqrt(3.0)-1.0)
                     -0.577350269189626,  // -1.0 + 2.0 * C.x
                      0.024390243902439); // 1.0 / 41.0
// First corner
  float2 i  = floor(v + dot(v, C.yy) );
  float2 x0 = v -   i + dot(i, C.xx);

// Other corners
  float2 i1;
  //i1.x = step( x0.y, x0.x ); // x0.x > x0.y ? 1.0 : 0.0
  //i1.y = 1.0 - i1.x;
  i1 = (x0.x > x0.y) ? float2(1.0, 0.0) : float2(0.0, 1.0);
  // x0 = x0 - 0.0 + 0.0 * C.xx ;
  // x1 = x0 - i1 + 1.0 * C.xx ;
  // x2 = x0 - 1.0 + 2.0 * C.xx ;
  float4 x12 = x0.xyxy + C.xxzz;
  x12.xy -= i1;

// Permutations
  i = SimplexNoiseMod289(i); // Avoid truncation effects in permutation
  float3 p = SimplexNoisePermute( SimplexNoisePermute( i.y + float3(0.0, i1.y, 1.0 ))
        + i.x + float3(0.0, i1.x, 1.0 ));

  float3 m = max(0.5 - float3(dot(x0,x0), dot(x12.xy,x12.xy), dot(x12.zw,x12.zw)), 0.0);
  m = m*m ;
  m = m*m ;

// Gradients: 41 points uniformly over a line, mapped onto a diamond.
// The ring size 17*17 = 289 is close to a multiple of 41 (41*7 = 287)

  float3 x = 2.0 * frac(p * C.www) - 1.0;
  float3 h = abs(x) - 0.5;
  float3 ox = floor(x + 0.5);
  float3 a0 = x - ox;

// Normalise gradients implicitly by scaling m
// Approximation of: m *= inversesqrt( a0*a0 + h*h );
  m *= 1.79284291400159 - 0.85373472095314 * ( a0*a0 + h*h );

// Compute final noise value at P
  float3 g;
  g.x  = a0.x  * x0.x  + h.x  * x0.y;
  g.yz = a0.yz * x12.xz + h.yz * x12.yw;
  return 130.0 * dot(m, g);
}

float4 SimplexNoiseMod289(float4 x) {
  return x - floor(x * (1.0 / 289.0)) * 289.0;
}

float4 SimplexNoisePermute(float4 x) {
     return SimplexNoiseMod289(((x*34.0)+10.0)*x);
}

float4 SimplexNoiseTaylorInvSqrt(float4 r)
{
  return 1.79284291400159 - 0.85373472095314 * r;
}

float SimplexNoise(float3 v)
  {
  const float2  C = float2(1.0/6.0, 1.0/3.0) ;
  const float4  D = float4(0.0, 0.5, 1.0, 2.0);

// First corner
  float3 i  = floor(v + dot(v, C.yyy) );
  float3 x0 =   v - i + dot(i, C.xxx) ;

// Other corners
  float3 g = step(x0.yzx, x0.xyz);
  float3 l = 1.0 - g;
  float3 i1 = min( g.xyz, l.zxy );
  float3 i2 = max( g.xyz, l.zxy );

  //   x0 = x0 - 0.0 + 0.0 * C.xxx;
  //   x1 = x0 - i1  + 1.0 * C.xxx;
  //   x2 = x0 - i2  + 2.0 * C.xxx;
  //   x3 = x0 - 1.0 + 3.0 * C.xxx;
  float3 x1 = x0 - i1 + C.xxx;
  float3 x2 = x0 - i2 + C.yyy; // 2.0*C.x = 1/3 = C.y
  float3 x3 = x0 - D.yyy;      // -1.0+3.0*C.x = -0.5 = -D.y

// Permutations
  i = SimplexNoiseMod289(i);
  float4 p = SimplexNoisePermute( SimplexNoisePermute( SimplexNoisePermute(
             i.z + float4(0.0, i1.z, i2.z, 1.0 ))
           + i.y + float4(0.0, i1.y, i2.y, 1.0 ))
           + i.x + float4(0.0, i1.x, i2.x, 1.0 ));

// Gradients: 7x7 points over a square, mapped onto an octahedron.
// The ring size 17*17 = 289 is close to a multiple of 49 (49*6 = 294)
  float n_ = 0.142857142857; // 1.0/7.0
  float3  ns = n_ * D.wyz - D.xzx;

  float4 j = p - 49.0 * floor(p * ns.z * ns.z);  //  mod(p,7*7)

  float4 x_ = floor(j * ns.z);
  float4 y_ = floor(j - 7.0 * x_ );    // mod(j,N)

  float4 x = x_ *ns.x + ns.yyyy;
  float4 y = y_ *ns.x + ns.yyyy;
  float4 h = 1.0 - abs(x) - abs(y);

  float4 b0 = float4( x.xy, y.xy );
  float4 b1 = float4( x.zw, y.zw );

  //float4 s0 = float4(lessThan(b0,0.0))*2.0 - 1.0;
  //float4 s1 = float4(lessThan(b1,0.0))*2.0 - 1.0;
  float4 s0 = floor(b0)*2.0 + 1.0;
  float4 s1 = floor(b1)*2.0 + 1.0;
  float4 sh = -step(h, float4(0.0, 0.0, 0.0, 0.0));

  float4 a0 = b0.xzyw + s0.xzyw*sh.xxyy ;
  float4 a1 = b1.xzyw + s1.xzyw*sh.zzww ;

  float3 p0 = float3(a0.xy,h.x);
  float3 p1 = float3(a0.zw,h.y);
  float3 p2 = float3(a1.xy,h.z);
  float3 p3 = float3(a1.zw,h.w);

//Normalise gradients
  float4 norm = SimplexNoiseTaylorInvSqrt(float4(dot(p0,p0), dot(p1,p1), dot(p2, p2), dot(p3,p3)));
  p0 *= norm.x;
  p1 *= norm.y;
  p2 *= norm.z;
  p3 *= norm.w;

// Mix final noise value
  float4 m = max(0.5 - float4(dot(x0,x0), dot(x1,x1), dot(x2,x2), dot(x3,x3)), 0.0);
  m = m * m;
  return 105.0 * dot( m*m, float4( dot(p0,x0), dot(p1,x1),
                                dot(p2,x2), dot(p3,x3) ) );
}

float SimplexNoiseMod289(float x) {
  return x - floor(x * (1.0 / 289.0)) * 289.0; }

float SimplexNoisePermute(float x) {
     return SimplexNoiseMod289(((x*34.0)+10.0)*x);
}

float SimplexNoiseTaylorInvSqrt(float r)
{
  return 1.79284291400159 - 0.85373472095314 * r;
}

float4 SimplexNoiseGrad4(float j, float4 ip)
{
  const float4 ones = float4(1.0, 1.0, 1.0, -1.0);
  float4 p,s;

  p.xyz = floor( frac(j * ip.xyz) * 7.0) * ip.z - 1.0;
  p.w = 1.5 - dot(abs(p.xyz), ones.xyz);
  s = 1.0 - step(0.0, p); // 1 where p is negative
  p.xyz = p.xyz + (s.xyz*2.0 - 1.0) * s.www;

  return p;
}

#define SIMPLEX_NOISE_F4 0.309016994374947451

float SimplexNoise(float4 v)
{
  const float4  C = float4( 0.138196601125011,  // (5 - sqrt(5))/20  G4
                        0.276393202250021,  // 2 * G4
                        0.414589803375032,  // 3 * G4
                       -0.447213595499958); // -1 + 4 * G4

// First corner
  float4 i  = floor(v + dot(v, SIMPLEX_NOISE_F4) );
  float4 x0 = v -   i + dot(i, C.xxxx);

// Other corners

// Rank sorting originally contributed by Bill Licea-Kane, AMD (formerly ATI)
  float4 i0;
  float3 isX = step( x0.yzw, x0.xxx );
  float3 isYZ = step( x0.zww, x0.yyz );
//  i0.x = dot( isX, float3( 1.0 ) );
  i0.x = isX.x + isX.y + isX.z;
  i0.yzw = 1.0 - isX;
//  i0.y += dot( isYZ.xy, float2( 1.0 ) );
  i0.y += isYZ.x + isYZ.y;
  i0.zw += 1.0 - isYZ.xy;
  i0.z += isYZ.z;
  i0.w += 1.0 - isYZ.z;

  // i0 now contains the unique values 0,1,2,3 in each channel
  float4 i3 = clamp( i0, 0.0, 1.0 );
  float4 i2 = clamp( i0-1.0, 0.0, 1.0 );
  float4 i1 = clamp( i0-2.0, 0.0, 1.0 );

  //  x0 = x0 - 0.0 + 0.0 * C.xxxx
  //  x1 = x0 - i1  + 1.0 * C.xxxx
  //  x2 = x0 - i2  + 2.0 * C.xxxx
  //  x3 = x0 - i3  + 3.0 * C.xxxx
  //  x4 = x0 - 1.0 + 4.0 * C.xxxx
  float4 x1 = x0 - i1 + C.xxxx;
  float4 x2 = x0 - i2 + C.yyyy;
  float4 x3 = x0 - i3 + C.zzzz;
  float4 x4 = x0 + C.wwww;

// Permutations
  i = SimplexNoiseMod289(i);
  float j0 = SimplexNoisePermute( SimplexNoisePermute( SimplexNoisePermute( SimplexNoisePermute(i.w) + i.z) + i.y) + i.x);
  float4 j1 = SimplexNoisePermute( SimplexNoisePermute( SimplexNoisePermute( SimplexNoisePermute (
             i.w + float4(i1.w, i2.w, i3.w, 1.0 ))
           + i.z + float4(i1.z, i2.z, i3.z, 1.0 ))
           + i.y + float4(i1.y, i2.y, i3.y, 1.0 ))
           + i.x + float4(i1.x, i2.x, i3.x, 1.0 ));

// Gradients: 7x7x6 points over a cube, mapped onto a 4-cross polytope
// 7*7*6 = 294, which is close to the ring size 17*17 = 289.
  float4 ip = float4(1.0/294.0, 1.0/49.0, 1.0/7.0, 0.0) ;

  float4 p0 = SimplexNoiseGrad4(j0,   ip);
  float4 p1 = SimplexNoiseGrad4(j1.x, ip);
  float4 p2 = SimplexNoiseGrad4(j1.y, ip);
  float4 p3 = SimplexNoiseGrad4(j1.z, ip);
  float4 p4 = SimplexNoiseGrad4(j1.w, ip);

// Normalise gradients
  float4 norm = SimplexNoiseTaylorInvSqrt(float4(dot(p0,p0), dot(p1,p1), dot(p2, p2), dot(p3,p3)));
  p0 *= norm.x;
  p1 *= norm.y;
  p2 *= norm.z;
  p3 *= norm.w;
  p4 *= SimplexNoiseTaylorInvSqrt(dot(p4,p4));

// Mix contributions from the five corners
  float3 m0 = max(0.6 - float3(dot(x0,x0), dot(x1,x1), dot(x2,x2)), 0.0);
  float2 m1 = max(0.6 - float2(dot(x3,x3), dot(x4,x4)            ), 0.0);
  m0 = m0 * m0;
  m1 = m1 * m1;
  return 49.0 * ( dot(m0*m0, float3( dot( p0, x0 ), dot( p1, x1 ), dot( p2, x2 )))
               + dot(m1*m1, float2( dot( p3, x3 ), dot( p4, x4 ) ) ) ) ;

}
#undef SIMPLEX_NOISE_F4
'''

FILES['OpenCryCommunity/Assets/Shaders/OpenCryCommunity/Comics.azsl'] = '''
// Copyright (c) 2025 Pterosoft studio
// SPDX-License-Identifier: MIT
//
// Stylized "ink & hatch" comics effect: outlines, brightness steps, hatching and tint.
// Ported from Assets/Shaders/Comics.hlsl of CRYENGINE Community Edition, https://github.com/raiogam/-CRYENGINE-Community-Edition-
// Changed for Atom: resources, reversed depth, and values from the r_comics* console variables. The input from CryEngine's
// voxel lighting, which Atom does not have, is gone. smoothstep with descending edges,
// which Vulkan leaves undefined, was turned around.

#include <Atom/Features/SrgSemantics.azsli>
#include <Atom/Features/PostProcessing/FullscreenPixelInfo.azsli>
#include <Atom/Features/PostProcessing/FullscreenVertex.azsli>

ShaderResourceGroup PassSrg : SRG_PerPass
{
    Texture2D<float4> m_color;
    Texture2D<float> m_depth;

    Sampler m_linearClamp
    {
        MinFilter = Linear;
        MagFilter = Linear;
        MipFilter = Point;
        AddressU = Clamp;
        AddressV = Clamp;
        AddressW = Clamp;
    };
    Sampler m_pointClamp
    {
        MinFilter = Point;
        MagFilter = Point;
        MipFilter = Point;
        AddressU = Clamp;
        AddressV = Clamp;
        AddressW = Clamp;
    };

    float4 m_style; // blend, brightness steps, saturation, hatching
    float4 m_ink;   // outline darkness, outline width in pixels, edge threshold, unused
    float4 m_tint;  // color, strength
}

#define COMICS_STYLE_BOOST  0.75
#define EDGE_DEPTH_SCALE    (1.15 * COMICS_STYLE_BOOST)
#define EDGE_LUMA_SCALE     (1.20 * COMICS_STYLE_BOOST)
#define STYLE_BLEND         (PassSrg::m_style.x)
#define POSTERIZE_LEVELS    (PassSrg::m_style.y)
#define COLOR_SATURATION    (PassSrg::m_style.z * COMICS_STYLE_BOOST)
#define STROKE_INTENSITY    (PassSrg::m_style.w * COMICS_STYLE_BOOST)
#define OUTLINE_STRENGTH    (PassSrg::m_ink.x * COMICS_STYLE_BOOST)
#define OUTLINE_WIDTH_PX    (PassSrg::m_ink.y)
#define EDGE_THRESHOLD      (PassSrg::m_ink.z)
#define TINT_STRENGTH       (PassSrg::m_tint.w)
#define EDGE_POWER          0.65
#define OUTLINE_MIN_VISIBILITY 0.14
// Atom clears depth to 0, the farthest value. Only that is sky.
#define SKY_SOFT_WIDTH      0.00001

static const float3 LumaWeights = float3(0.299, 0.587, 0.114);
float Luma(float3 c)
{
    return dot(c, LumaWeights);
}

float3 AdjustSaturation(float3 c, float sat)
{
    float g = Luma(c);
    return lerp(float3(g, g, g), c, sat);
}

float3 PosterizeLuma(float3 c, float levels)
{
    float l = Luma(c);
    float n = max(2.0, levels);
    float q = floor(l * n + 0.5) / n;
    float3 chroma = c / max(l, 1e-4);
    return saturate(chroma * q);
}

float3 PosterizeRGB(float3 c, float levels)
{
    float n = max(0.5, levels);
    return floor(c * n + 0.5) / n;
}

float Hash12(float2 p)
{
    float3 p3 = frac(float3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return frac((p3.x + p3.y) * p3.z);
}

float FetchDepth(float2 uv)
{
    return PassSrg::m_depth.SampleLevel(PassSrg::m_pointClamp, uv, 0).r;
}

float PureSkyMaskFromDepth(float d)
{
    float m = 1.0 - smoothstep(0.0, SKY_SOFT_WIDTH, d);
    return m;
}

float ComputeSkySunMask(float2 uv, float3 color)
{
    uint w, h;
    PassSrg::m_color.GetDimensions(w, h);
    float2 texel = 1.0 / float2(w, h);

    float dC = FetchDepth(uv);
    float dX1 = FetchDepth(uv + float2(texel.x, 0));
    float dX2 = FetchDepth(uv - float2(texel.x, 0));
    float dY1 = FetchDepth(uv + float2(0, texel.y));
    float dY2 = FetchDepth(uv - float2(0, texel.y));
    float v = (abs(dX1 - dX2) + abs(dY1 - dY2)) * 0.5;

    float farMask = 1.0 - smoothstep(0.0005, 0.004, dC);

    float varMask = 1.0 - saturate(v * 9000.0);
    float lum = max(color.r, max(color.g, color.b));
    float highlight = smoothstep(0.78, 0.92, lum);
    float sunCoreBoost = highlight * saturate(varMask + 0.25);

    float skyMask = farMask * varMask;
    float skySun = saturate(max(skyMask, sunCoreBoost));
    return skySun;
}

float LinePattern(float2 uv, float scale, float thickness)
{
    float2 p = uv * scale;
    float l = frac(p.x + p.y * 0.02);
    float d = abs(l - 0.5);
    return 1.0 - smoothstep(thickness * 0.4, thickness, d);
}

float RotHatch(float2 uv, float scale, float angle, float thickness)
{
    float s = sin(angle), c = cos(angle);
    float2 r = float2(c * uv.x - s * uv.y, s * uv.x + c * uv.y);
    return LinePattern(r, scale, thickness);
}

float HatchFactor(float2 uv, float shade)
{
    float inv = 1.0 - shade;
    if (inv <= 0.015) // a little more permissive
        return 1.0;

    // Denser / slightly finer pattern mix
    float h1 = RotHatch(uv, 170.0, 0.35, 0.44);
    float h2 = RotHatch(uv, 170.0, -0.85, 0.44);
    float h3 = RotHatch(uv, 130.0, 1.30, 0.37);
    float h4 = RotHatch(uv, 100.0, -1.10, 0.35);
    float h5 = RotHatch(uv, 85.0, 0.72, 0.33); // extra layer for darkest tones

    float f = 1.0;
    if (inv > 0.22)
        f = min(f, h1);
    if (inv > 0.40)
        f = min(f, h2);
    if (inv > 0.58)
        f = min(f, h3);
    if (inv > 0.72)
        f = min(f, h4);
    if (inv > 0.85)
        f = min(f, h5);

    float boost = STROKE_INTENSITY * inv * 0.90 * COMICS_STYLE_BOOST;
    return lerp(1.0, f, boost);
}

// --- Edge detector ---
float EdgeFactor(float2 uv)
{
    float dCenter = FetchDepth(uv);
    if (PureSkyMaskFromDepth(dCenter) > 0.999) return 0;

    uint w, h;
    PassSrg::m_color.GetDimensions(w, h);
    float2 size = float2(w, h);
    float2 texel = 1.0 / size;

    const float HF_SUPPRESS_STRENGTH = 0.80;
    const float DEPTH_PREF = 1.55 * COMICS_STYLE_BOOST;
    const float WIDE_SCALE = 1.05;
    const float COLOR_EDGE_MIN_DEPTH = 0.00025;
    const float COLOR_EDGE_MAX_DEPTH = 0.0018;

    float2 o1 = texel * OUTLINE_WIDTH_PX;
    float2 o2 = texel * (OUTLINE_WIDTH_PX * 2.4);

    float3 c = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv, 0).rgb;
    float3 cxp = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + float2(o1.x, 0), 0).rgb;
    float3 cxn = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv - float2(o1.x, 0), 0).rgb;
    float3 cyp = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + float2(0, o1.y), 0).rgb;
    float3 cyn = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv - float2(0, o1.y), 0).rgb;
    float3 c_pp = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + o1, 0).rgb;
    float3 c_nn = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv - o1, 0).rgb;
    float3 c_pn = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + float2(o1.x, -o1.y), 0).rgb;
    float3 c_np = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + float2(-o1.x, o1.y), 0).rgb;

    float l = Luma(c);
    float lxp = Luma(cxp), lxn = Luma(cxn);
    float lyp = Luma(cyp), lyn = Luma(cyn);
    float l_pp = Luma(c_pp), l_nn = Luma(c_nn);
    float l_pn = Luma(c_pn), l_np = Luma(c_np);

    float gx = lxp - lxn;
    float gy = lyp - lyn;
    float lumEdgeOrtho = (abs(gx) + abs(gy)) * 0.5;
    float lumEdgeDiag = (abs(l_pp - l_nn) + abs(l_pn - l_np)) * 0.5;
    float lumEdgeNarrow = max(lumEdgeOrtho, lumEdgeDiag);

    float3 cxp2 = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + float2(o2.x, 0), 0).rgb;
    float3 cxn2 = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv - float2(o2.x, 0), 0).rgb;
    float3 cyp2 = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv + float2(0, o2.y), 0).rgb;
    float3 cyn2 = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, uv - float2(0, o2.y), 0).rgb;
    float lumEdgeWide = (abs(Luma(cxp2) - Luma(cxn2)) + abs(Luma(cyp2) - Luma(cyn2))) * 0.5;

    float hfRatio = (lumEdgeNarrow > 1e-4) ? (lumEdgeNarrow - lumEdgeWide) / lumEdgeNarrow : 0.0;
    float hfMask = saturate(hfRatio * 4.0);
    float filteredLumEdge = lumEdgeNarrow * (1.0 - hfMask * HF_SUPPRESS_STRENGTH);

    float dxp = FetchDepth(uv + float2(o1.x, 0));
    float dxn = FetchDepth(uv - float2(o1.x, 0));
    float dyp = FetchDepth(uv + float2(0, o1.y));
    float dyn = FetchDepth(uv - float2(0, o1.y));
    float dgx = dxp - dxn;
    float dgy = dyp - dyn;
    float depthEdgeOrtho = (abs(dgx) + abs(dgy));
    float d_pp = FetchDepth(uv + o1);
    float d_nn = FetchDepth(uv - o1);
    float d_pn = FetchDepth(uv + float2(o1.x, -o1.y));
    float d_np = FetchDepth(uv + float2(-o1.x, o1.y));
    float depthEdgeDiag = (abs(d_pp - d_nn) + abs(d_pn - d_np)) * 0.5;
    float depthEdgeNarrow = max(depthEdgeOrtho, depthEdgeDiag);

    float d2xp = FetchDepth(uv + float2(o2.x, 0));
    float d2xn = FetchDepth(uv - float2(o2.x, 0));
    float d2yp = FetchDepth(uv + float2(0, o2.y));
    float d2yn = FetchDepth(uv - float2(0, o2.y));
    float depthEdgeWide = abs(d2xp - d2xn) + abs(d2yp - d2yn);

    float depthSupport = smoothstep(COLOR_EDGE_MIN_DEPTH, COLOR_EDGE_MAX_DEPTH,
                                    depthEdgeNarrow + depthEdgeWide * 0.30);

    float colorStructuralFactor = saturate(depthSupport + (1.0 - hfMask) * 0.60);
    filteredLumEdge *= colorStructuralFactor;

    float edgeRaw =
        EDGE_LUMA_SCALE * (filteredLumEdge * (1.0 + lumEdgeWide * WIDE_SCALE)) +
        EDGE_DEPTH_SCALE * (depthEdgeNarrow * DEPTH_PREF + depthEdgeWide * 0.60);

    float silhouetteBoost = smoothstep(EDGE_THRESHOLD * 1.2, EDGE_THRESHOLD * 4.0, depthEdgeWide);
    edgeRaw *= (1.0 + 1.05 * silhouetteBoost * COMICS_STYLE_BOOST);

    float edge = smoothstep(EDGE_THRESHOLD, EDGE_THRESHOLD * 2.4, edgeRaw);
    return saturate(edge);
}

float3 WarmCoolGradeSoft(float3 c)
{
    float l = Luma(c);
    float3 cool = float3(0.92, 0.96, 1.04);
    float3 warm = float3(1.06, 1.00, 0.94);
    float t = saturate((l - 0.32) / 0.42);
    float3 graded = lerp(cool * c, warm * c, t);
    return lerp(c, graded, STYLE_BLEND * 0.95 * COMICS_STYLE_BOOST);
}

float3 ApplyTint(float3 c)
{
    return lerp(c, c * (PassSrg::m_tint.xyz * (1.0 + 0.15 * COMICS_STYLE_BOOST)), saturate(TINT_STRENGTH));
}

PSOutput MainPS(VSOutput IN)
{
    float3 original = PassSrg::m_color.SampleLevel(PassSrg::m_linearClamp, IN.m_texCoord, 0).rgb;
    float depthCenter = FetchDepth(IN.m_texCoord);
    float pureSkyMask = PureSkyMaskFromDepth(depthCenter);

    float targetSat = lerp(1.0, COLOR_SATURATION, STYLE_BLEND);
    float3 styled = AdjustSaturation(original, targetSat);
    styled = WarmCoolGradeSoft(styled);
    styled = ApplyTint(styled);

    float skySunMask = ComputeSkySunMask(IN.m_texCoord, original);
    if (pureSkyMask > 0.5)
        skySunMask = 1.0;

    float sunCoreMask = 0.0;
    if (skySunMask > 0.0)
    {
        sunCoreMask = smoothstep(0.90, 0.98, max(original.r, max(original.g, original.b))) * skySunMask;
        if (pureSkyMask > 0.5)
            sunCoreMask *= 0.0;
    }

    bool allowStyle = pureSkyMask < 0.999;

    float adaptiveLevels = POSTERIZE_LEVELS;
    adaptiveLevels = max(2.0, adaptiveLevels);
    adaptiveLevels += (skySunMask - sunCoreMask) * 2.5;

    float3 preQuant = styled;
    if (allowStyle && skySunMask > 0.0 && sunCoreMask < 0.4)
    {
        uint sw, sh;
        PassSrg::m_color.GetDimensions(sw, sh);
        float2 ip = floor(IN.m_texCoord * float2(sw, sh));
        float noise = Hash12(ip);
        float dAmp = (0.50 / (adaptiveLevels + 1.0)) * skySunMask * COMICS_STYLE_BOOST;
        if (pureSkyMask > 0.5)
            dAmp *= 0.0;
        preQuant = saturate(preQuant + (noise - 0.5) * dAmp);
    }
    if (allowStyle)
    {
        float3 pRGB = PosterizeRGB(preQuant, adaptiveLevels);
        float3 pLuma = PosterizeLuma(pRGB, adaptiveLevels * 0.60);
        float3 posterized = pLuma;

        float styleCurve = smoothstep(0.0, 1.0, STYLE_BLEND);
        float posterBlend = saturate(styleCurve * 4.2 * COMICS_STYLE_BOOST);

        float skyReduce = lerp(1.0, 0.28, skySunMask);
        float sunReduce = lerp(1.0, 0.12, sunCoreMask);
        posterBlend *= skyReduce * sunReduce;

        styled = lerp(styled, posterized, posterBlend * (1.15 * COMICS_STYLE_BOOST) * (1.0 - pureSkyMask));
    }

    if (pureSkyMask < 0.999)
    {
        float shade = Luma(styled);
        float hatch = HatchFactor(IN.m_texCoord, shade);
        float hatchSuppression = lerp(1.0, 0.04, skySunMask);
        hatchSuppression = lerp(hatchSuppression, 0.0, sunCoreMask);
        hatchSuppression *= (1.0 - pureSkyMask);
        styled = lerp(styled, styled * lerp(1.0, hatch, hatchSuppression),
                      saturate((STYLE_BLEND * 1.25) * COMICS_STYLE_BOOST));
    }

    float edge = 0.0;
    if (pureSkyMask < 0.999)
    {
        edge = EdgeFactor(IN.m_texCoord);
        if (pureSkyMask < 0.999)
        {
            uint w, h;
            PassSrg::m_color.GetDimensions(w, h);
            float2 texel = 1.0 / float2(w, h);
            float eL = EdgeFactor(IN.m_texCoord + float2(-texel.x * OUTLINE_WIDTH_PX, 0));
            float eR = EdgeFactor(IN.m_texCoord + float2(texel.x * OUTLINE_WIDTH_PX, 0));
            float eT = EdgeFactor(IN.m_texCoord + float2(0, texel.y * OUTLINE_WIDTH_PX));
            float eB = EdgeFactor(IN.m_texCoord + float2(0, -texel.y * OUTLINE_WIDTH_PX));
            edge = max(edge, max(max(eL, eR), max(eT, eB)));
        }
        edge = pow(saturate(edge), EDGE_POWER);
    }

    float outlineAlpha = edge * OUTLINE_STRENGTH * 3.6 * COMICS_STYLE_BOOST;
    outlineAlpha *= lerp(1.0, 0.22, skySunMask * (1.0 - pureSkyMask));
    outlineAlpha *= (1.0 - sunCoreMask);
    outlineAlpha = max(outlineAlpha, edge * OUTLINE_MIN_VISIBILITY);

    float3 inkColor = float3(0.04, 0.04, 0.045);
    float3 baseCol = styled;

    float3 finalCol = baseCol * (1.0 - outlineAlpha * 0.88) +
                      inkColor * (outlineAlpha * 0.88);

    finalCol = lerp(finalCol, original, pureSkyMask);
    finalCol = lerp(finalCol, original, sunCoreMask * 0.80);

    PSOutput OUT;
    OUT.m_color = float4(saturate(finalCol), 1.0);
    return OUT;
}
'''

FILES['OpenCryCommunity/Assets/Shaders/OpenCryCommunity/Comics.shader'] = '''
{
    "Source": "Comics.azsl",
    "DepthStencilState": { "Depth": { "Enable": false } },
    "ProgramSettings": {
        "EntryPoints": [
            { "name": "MainVS", "type": "Vertex" },
            { "name": "MainPS", "type": "Fragment" }
        ]
    }
}
'''

FILES['OpenCryCommunity/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

o3de_gem_setup("OpenCryCommunity")
add_subdirectory(Code)
'''

FILES['OpenCryCommunity/Code/CMakeLists.txt'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

o3de_pal_dir(pal_dir ${CMAKE_CURRENT_LIST_DIR}/Platform/${PAL_PLATFORM_NAME} "${gem_restricted_path}" "${gem_path}" "${gem_parent_relative_path}")
include(${pal_dir}/PAL_${PAL_PLATFORM_NAME_LOWERCASE}.cmake OPTIONAL)
if(NOT PAL_TRAIT_OPENCRYCOMMUNITY_SUPPORTED)
    return()
endif()

ly_add_target(
    NAME ${gem_name} ${PAL_TRAIT_MONOLITHIC_DRIVEN_MODULE_TYPE}
    NAMESPACE Gem
    FILES_CMAKE
        opencrycommunity_files.cmake
    INCLUDE_DIRECTORIES
        PRIVATE
            Source
    BUILD_DEPENDENCIES
        PRIVATE
            AZ::AzCore
            AZ::AzFramework
            Gem::Atom_RPI.Public
)

ly_add_source_properties(
    SOURCES
        Source/Module.cpp
    PROPERTY COMPILE_DEFINITIONS
        VALUES
            O3DE_GEM_NAME=${gem_name}
            O3DE_GEM_VERSION=${gem_version}
)

# Servers have no screen, so they do not load it.
foreach(variant Clients Unified Tools)
    ly_create_alias(NAME ${gem_name}.${variant} NAMESPACE Gem TARGETS Gem::${gem_name})
endforeach()

# The asset builders load no code of this Gem, but without this variant the Asset Processor skips its shaders and passes.
ly_create_alias(NAME ${gem_name}.Builders NAMESPACE Gem)

o3de_add_variant_dependencies_for_gem_dependencies(GEM_NAME ${gem_name} VARIANTS Clients Unified Tools Builders)
'''

FILES['OpenCryCommunity/Code/Platform/Android/PAL_android.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYCOMMUNITY_SUPPORTED FALSE)
'''

FILES['OpenCryCommunity/Code/Platform/Linux/PAL_linux.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYCOMMUNITY_SUPPORTED TRUE)
'''

FILES['OpenCryCommunity/Code/Platform/Mac/PAL_mac.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYCOMMUNITY_SUPPORTED FALSE)
'''

FILES['OpenCryCommunity/Code/Platform/Windows/PAL_windows.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYCOMMUNITY_SUPPORTED TRUE)
'''

FILES['OpenCryCommunity/Code/Platform/iOS/PAL_ios.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(PAL_TRAIT_OPENCRYCOMMUNITY_SUPPORTED FALSE)
'''

FILES['OpenCryCommunity/Code/Source/ComicsFeatureProcessor.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "ComicsFeatureProcessor.h"
#include "ComicsPass.h"

#include <Atom/RPI.Public/Pass/PassSystemInterface.h>
#include <Atom/RPI.Public/RenderPipeline.h>
#include <Atom/RPI.Public/Scene.h>
#include <AzCore/Serialization/SerializeContext.h>

namespace OpenCryCommunity
{
    static const char* const ParentPass = "OpenCryComicsPass";

    void ComicsFeatureProcessor::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<ComicsFeatureProcessor, FeatureProcessor>()->Version(0);
        }
    }

    void ComicsFeatureProcessor::AddRenderPasses(AZ::RPI::RenderPipeline* pipeline)
    {
        using namespace AZ::RPI;
        const AZ::Name postProcess("PostProcessPass");
        const AZ::Name depth("DepthPrePass");
        if (pipeline->GetViewType() != ViewType::Default || pipeline->FindFirstPass(AZ::Name(ParentPass)) ||
            !pipeline->FindFirstPass(postProcess) || !pipeline->FindFirstPass(depth))
        {
            return;
        }

        PassRequest request;
        request.m_passName = AZ::Name(ParentPass);
        request.m_templateName = AZ::Name("OpenCryComicsParentTemplate");
        request.m_passEnabled = ComicsPass::IsWanted();
        request.AddInputConnection(PassConnection{ AZ::Name("InputOutput"), PassAttachmentRef{ postProcess, AZ::Name("Output") } });
        request.AddInputConnection(PassConnection{ AZ::Name("Depth"), PassAttachmentRef{ depth, AZ::Name("Depth") } });
        if (auto pass = PassSystemInterface::Get()->CreatePassFromRequest(&request))
        {
            pipeline->AddPassAfter(pass, postProcess);
        }
    }

    void ComicsFeatureProcessor::Simulate(const SimulatePacket&)
    {
        for (const auto& pipeline : GetParentScene()->GetRenderPipelines())
        {
            if (auto pass = pipeline->FindFirstPass(AZ::Name(ParentPass)))
            {
                pass->SetEnabled(ComicsPass::IsWanted());
            }
        }
    }
} // namespace OpenCryCommunity
'''

FILES['OpenCryCommunity/Code/Source/ComicsFeatureProcessor.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <Atom/RPI.Public/FeatureProcessor.h>

namespace OpenCryCommunity
{
    //! Puts the comics passes after the post effects of each main pipeline. It changes no pipeline asset.
    class ComicsFeatureProcessor final : public AZ::RPI::FeatureProcessor
    {
    public:
        AZ_CLASS_ALLOCATOR(ComicsFeatureProcessor, AZ::SystemAllocator);
        AZ_RTTI(ComicsFeatureProcessor, "{C6F1B0D8-2E57-4A39-9B4C-7D0A3F5E8126}", AZ::RPI::FeatureProcessor);

        static void Reflect(AZ::ReflectContext* context);

        void AddRenderPasses(AZ::RPI::RenderPipeline* pipeline) override;
        void Simulate(const SimulatePacket& packet) override;
    };
} // namespace OpenCryCommunity
'''

FILES['OpenCryCommunity/Code/Source/ComicsPass.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "ComicsPass.h"

#include <AzCore/Console/IConsole.h>
#include <AzCore/Math/Color.h>
#include <AzCore/Math/Vector4.h>

namespace OpenCryCommunity
{
    // The defaults are those of the original shader, except the edge threshold. Its 0.6 found hardly any outlines.
    AZ_CVAR(bool, r_comics, false, nullptr, AZ::ConsoleFunctorFlags::Null, "Draws the game like an inked comic");
    AZ_CVAR(float, r_comicsBlend, 1.0f, nullptr, AZ::ConsoleFunctorFlags::Null, "How strong the comics style is, 0 to 1");
    AZ_CVAR(float, r_comicsLevels, 4.0f, nullptr, AZ::ConsoleFunctorFlags::Null, "Comics: number of brightness steps, 2 or more");
    AZ_CVAR(float, r_comicsSaturation, 1.15f, nullptr, AZ::ConsoleFunctorFlags::Null, "Comics: color saturation");
    AZ_CVAR(float, r_comicsHatching, 0.85f, nullptr, AZ::ConsoleFunctorFlags::Null, "Comics: strength of the pen strokes in dark areas");
    AZ_CVAR(float, r_comicsOutline, 0.55f, nullptr, AZ::ConsoleFunctorFlags::Null, "Comics: darkness of the outlines");
    AZ_CVAR(float, r_comicsOutlineWidth, 1.35f, nullptr, AZ::ConsoleFunctorFlags::Null, "Comics: width of the outlines in pixels");
    AZ_CVAR(float, r_comicsEdgeThreshold, 0.05f, nullptr, AZ::ConsoleFunctorFlags::Null, "Comics: a lower value finds more outlines");
    AZ_CVAR(AZ::Color, r_comicsTint, AZ::Color(1.0f, 1.0f, 1.0f, 0.0f), nullptr, AZ::ConsoleFunctorFlags::Null,
        "Comics: tint, where alpha is its strength");

    AZ::RPI::Ptr<ComicsPass> ComicsPass::Create(const AZ::RPI::PassDescriptor& descriptor)
    {
        return aznew ComicsPass(descriptor);
    }

    bool ComicsPass::IsWanted()
    {
        return r_comics;
    }

    ComicsPass::ComicsPass(const AZ::RPI::PassDescriptor& descriptor)
        : FullscreenTrianglePass(descriptor)
    {
    }

    void ComicsPass::FrameBeginInternal(FramePrepareParams params)
    {
        if (m_shaderResourceGroup)
        {
            m_shaderResourceGroup->SetConstant(m_style, AZ::Vector4(r_comicsBlend, r_comicsLevels, r_comicsSaturation, r_comicsHatching));
            m_shaderResourceGroup->SetConstant(m_ink, AZ::Vector4(r_comicsOutline, r_comicsOutlineWidth, r_comicsEdgeThreshold, 0.0f));
            m_shaderResourceGroup->SetConstant(m_tint, static_cast<AZ::Color>(r_comicsTint).GetAsVector4());
        }
        FullscreenTrianglePass::FrameBeginInternal(params);
    }
} // namespace OpenCryCommunity
'''

FILES['OpenCryCommunity/Code/Source/ComicsPass.h'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <Atom/RPI.Public/Pass/FullscreenTrianglePass.h>

namespace OpenCryCommunity
{
    //! Draws the comics effect with the values of the r_comics* console variables.
    class ComicsPass final : public AZ::RPI::FullscreenTrianglePass
    {
        AZ_RPI_PASS(ComicsPass);

    public:
        AZ_RTTI(ComicsPass, "{9A7D3E52-4C1B-4F68-A0B3-6E2D5C8F1A47}", AZ::RPI::FullscreenTrianglePass);
        AZ_CLASS_ALLOCATOR(ComicsPass, AZ::SystemAllocator);

        static AZ::RPI::Ptr<ComicsPass> Create(const AZ::RPI::PassDescriptor& descriptor);
        static bool IsWanted();

    private:
        explicit ComicsPass(const AZ::RPI::PassDescriptor& descriptor);
        void FrameBeginInternal(FramePrepareParams params) override;

        AZ::RHI::ShaderInputNameIndex m_style = "m_style";
        AZ::RHI::ShaderInputNameIndex m_ink = "m_ink";
        AZ::RHI::ShaderInputNameIndex m_tint = "m_tint";
    };
} // namespace OpenCryCommunity
'''

FILES['OpenCryCommunity/Code/Source/Module.cpp'] = '''
// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "ComicsFeatureProcessor.h"
#include "ComicsPass.h"

#include <Atom/RPI.Public/FeatureProcessorFactory.h>
#include <Atom/RPI.Public/Pass/PassSystemInterface.h>
#include <AzCore/Component/Component.h>
#include <AzCore/Module/Module.h>
#include <AzCore/Serialization/SerializeContext.h>

namespace OpenCryCommunity
{
    class SystemComponent : public AZ::Component
    {
    public:
        AZ_COMPONENT(SystemComponent, "{E1D4A9B7-5F02-4C86-8E3A-1B7C9D6F0245}");

        static void Reflect(AZ::ReflectContext* context)
        {
            if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
            {
                serialize->Class<SystemComponent, AZ::Component>()->Version(0);
            }
            ComicsFeatureProcessor::Reflect(context);
        }

        static void GetRequiredServices(AZ::ComponentDescriptor::DependencyArrayType& required)
        {
            required.push_back(AZ_CRC_CE("RPISystem"));
        }

    private:
        void Activate() override
        {
            // There is no pass system in a process without rendering.
            if (auto* passes = AZ::RPI::PassSystemInterface::Get())
            {
                passes->AddPassCreator(AZ::Name("OpenCryComicsPass"), &ComicsPass::Create);
                AZ::RPI::FeatureProcessorFactory::Get()->RegisterFeatureProcessor<ComicsFeatureProcessor>();
                m_registered = true;
            }
        }

        void Deactivate() override
        {
            if (m_registered)
            {
                AZ::RPI::FeatureProcessorFactory::Get()->UnregisterFeatureProcessor<ComicsFeatureProcessor>();
                m_registered = false;
            }
        }

        bool m_registered = false;
    };

    class Module : public AZ::Module
    {
    public:
        AZ_RTTI(Module, "{3B8E6C10-D7A4-4F95-B2E1-90C5A7D3F468}", AZ::Module);
        AZ_CLASS_ALLOCATOR(Module, AZ::SystemAllocator);

        Module()
        {
            m_descriptors.push_back(SystemComponent::CreateDescriptor());
        }

        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<SystemComponent>() };
        }
    };
} // namespace OpenCryCommunity

#if defined(O3DE_GEM_NAME)
AZ_DECLARE_MODULE_CLASS(AZ_JOIN(Gem_, O3DE_GEM_NAME), OpenCryCommunity::Module)
#else
AZ_DECLARE_MODULE_CLASS(Gem_OpenCryCommunity, OpenCryCommunity::Module)
#endif
'''

FILES['OpenCryCommunity/Code/opencrycommunity_files.cmake'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT

set(FILES
    Source/ComicsFeatureProcessor.cpp
    Source/ComicsFeatureProcessor.h
    Source/ComicsPass.cpp
    Source/ComicsPass.h
    Source/Module.cpp
)
'''

FILES['OpenCryCommunity/Editor/Scripts/bootstrap.py'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Adds Tools > Other > Editor Themes. The Editor runs this file when it starts. Needs the QtForPython Gem."""
try:
    import az_qt_helpers
    from open_cry_themes import ThemeDialog
    az_qt_helpers.register_view_pane("Editor Themes", ThemeDialog)
except ImportError as error:
    print(f"Editor Themes are off: enable the QtForPython Gem ({error})")
'''

FILES['OpenCryCommunity/Editor/Scripts/open_cry_themes/__init__.py'] = '''
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Themes for the O3DE Editor.

    import open_cry_themes
    open_cry_themes.names()
    open_cry_themes.apply("Darkeum")
    open_cry_themes.reset()

A theme lasts until the Editor closes. Any other .qss file in styles/ shows up too.
"""
import re
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

STYLES = Path(__file__).resolve().parent / "styles"
_original = None


def names():
    return sorted(path.stem for path in STYLES.glob("*.qss"))


def _fit(theme):
    """The themes were made for plain Qt programs. This takes out what spoils the Editor and returns the rest."""
    theme = re.sub(r"/\\*.*?\\*/", "", theme, flags=re.S)
    # Pictures that did not come with the theme. Without this, the arrows of the Editor vanish.
    theme = re.sub(r"[\\w-]*image\\s*:\\s*url\\(\\s*[\\"']?(.*?)[\\"']?\\s*\\)\\s*;?",
                   lambda found: found[0] if QtCore.QFile.exists(found[1]) else "", theme)

    text = re.search(r"\\bQLabel\\s*\\{[^{}]*?(?<![\\w-])color\\s*:\\s*([^;}]*)", theme)
    color = QtGui.QColor(text[1].strip()) if text else QtGui.QColor()
    # Tool buttons and check boxes are the Editor's icons: arrows, eyes, locks and switches.
    drop = "QToolButton|QCheckBox"
    if color.isValid() and color.lightness() < 128:
        # The icons and the names in the lists are always white. In a light theme, what is behind them stays dark.
        drop += "|QWidget|QLabel|QToolBar|QStatusBar"
    elif text:
        # What has no colour of its own is written in the one of the labels.
        theme = re.sub(r"(\\bQWidget\\s*\\{[^{}]*)\\}", rf"\\1; color: {text[1]} }}", theme, count=1)
    theme = re.sub(rf"[^{{}}]*\\b({drop})\\b[^{{}}]*\\{{[^{{}}]*\\}}", "", theme)
    return theme + "\\nQToolButton, QCheckBox { background-color: transparent }"


def _show(sheet):
    app = QtWidgets.QApplication.instance()
    app.setStyleSheet(sheet)
    # The cards in the Inspector do not notice by themselves that their rows now have another height.
    QtCore.QTimer.singleShot(100, lambda: [widget.updateGeometry() for widget in app.allWidgets()])


def apply(name):
    """The theme goes after O3DE's own style, so that what it does not mention keeps its look."""
    global _original
    if name not in names():
        raise ValueError(f"No theme '{name}'. There are: {', '.join(names())}")
    if _original is None:
        _original = QtWidgets.QApplication.instance().styleSheet()
    _show(_original + "\\n" + _fit((STYLES / f"{name}.qss").read_text(encoding="utf-8")))


def reset():
    global _original
    if _original is not None:
        _show(_original)
        _original = None


class ThemeDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor Themes")
        layout = QtWidgets.QVBoxLayout(self)
        choice = QtWidgets.QListWidget()
        choice.addItem("O3DE")
        choice.addItems(names())
        choice.currentRowChanged.connect(lambda row: apply(choice.item(row).text()) if row > 0 else reset())
        layout.addWidget(choice)
'''

FILES['OpenCryCommunity/Editor/Scripts/open_cry_themes/styles/Darkeum.qss'] = '''
/*Copyright (c) DevSec Studio. All rights reserved.

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED *AS IS*, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/

/*-----QWidget-----*/
QWidget
{
	background-color: #121212;
	color: #ffffff;
	border-color: #051a39;

}


/*-----QLabel-----*/
QLabel
{
	background-color: transparent;
	color: #ffffff;

}


QLabel::disabled
{
	background-color: transparent;
	color: #656565;

}


/*-----QMenuBar-----*/
QMenuBar
{
	background-color: #0a0a0a;
	color: #ffffff;
	border-color: #051a39;

}


QMenuBar::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QMenuBar::item
{
    background-color: transparent;

}


QMenuBar::item:selected
{
    background-color: #607cff;
    border: 1px solid #41cd52;

}


QMenuBar::item:pressed
{
    background-color: #4969ff;
    border: 1px solid #000;
    margin-bottom: -1px;
    padding-bottom: 1px;

}


/*-----QMenu-----*/
QMenu
{
    background-color: #121212;
    border: 1px solid;
    color: #ffffff;

}


QMenu::separator
{
    height: 1px;
    background-color: #6d8eff;
    color: #ffffff;
    padding-left: 4px;
    margin-left: 10px;
    margin-right: 5px;

}


QMenu::item
{
    min-width : 150px;
    padding: 3px 20px 3px 20px;

}


QMenu::item:selected
{
    background-color: #4969ff;
    color: #ffffff;

}


QMenu::item:disabled
{
    color: #262626;
}


/*-----QToolTip-----*/
QToolTip
{
	border : 1px solid #000000;
	background-color: #26264f;
	color: #ffffff;
	border-color: #051a39;

}


/*-----QPushButton-----*/
QPushButton
{
	background-color: #607cff;
	color: #ffffff;
	border-style: solid;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 5px;

}


QPushButton::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QPushButton::hover
{
	background-color: #8399ff;
	color: #ffffff;
	border-style: solid;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 5px;

}


QPushButton::pressed
{
	background-color: #4969ff;
	color: #ffffff;
	border-style: solid;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 5px;

}


/*-----QToolButton-----*/
QToolButton
{
	background-color: #607cff;
	color: #ffffff;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 3px;

}


QToolButton::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QToolButton::hover
{
	background-color: #8399ff;
	color: #ffffff;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 3px;

}


QToolButton::pressed
{
	background-color: #4969ff;
	color: #ffffff;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 3px;

}


/*-----QComboBox-----*/
QComboBox
{
    background-color: #607cff;
    border: 1px solid;
    border-radius: 3px;
    padding-left: 6px;
    color: #ffffff;
    height: 20px;

}


QComboBox::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QComboBox:hover
{
    background-color: #8399ff;

}


QComboBox:on
{
    background-color: #4969ff;

}


QComboBox QAbstractItemView
{
    background-color: #383838;
    color: #ffffff;
    border: 1px solid black;
    selection-background-color: #4969ff;
    selection-color: #ffffff;
    outline: 0;

}


QComboBox::drop-down
{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 15px;
    border-left-width: 0px;
    border-left-color: darkgray;
    border-left-style: solid; 
    border-top-right-radius: 3px; 
    border-bottom-right-radius: 3px;

}


QComboBox::down-arrow
{
    image: url(://arrow-down.png);
    width: 8px;
    height: 8px;
}


/*-----QSpinBox & QDoubleSpinBox & QDateTimeEdit-----*/
QSpinBox, 
QDoubleSpinBox,
QDateTimeEdit
{
	background-color: #525251;
	color: #ffffff;
	border: 1px solid #051a39;
	border-radius: 3px;
	padding : 2px;

}


QSpinBox::disabled, 
QDoubleSpinBox::disabled,
QDateTimeEdit::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QSpinBox:hover, 
QDoubleSpinBox::hover,
QDateTimeEdit::hover
{
    background-color: #626262;
    border: 1px solid #607cff;
    color:  #fff;
    padding: 2px

}


QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
QDateTimeEdit::up-button, QDateTimeEdit::down-button
{
    background-color: #607cff;
	border-radius: 2px;

}


QSpinBox::disabled, 
QDoubleSpinBox::disabled,
QDateTimeEdit::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover,
QDateTimeEdit::up-button:hover, QDateTimeEdit::down-button:hover
{
    background-color: #8399ff;
    border: 1px solid #8399ff;

}


QSpinBox::up-button:disabled, QSpinBox::down-button:disabled,
QDoubleSpinBox::up-button:disabled, QDoubleSpinBox::down-button:disabled,
QDateTimeEdit::up-button:disabled, QDateTimeEdit::down-button:disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QSpinBox::up-button:pressed, QSpinBox::down-button:pressed,
QDoubleSpinBox::up-button:pressed, QDoubleSpinBox::down-button::pressed,
QDateTimeEdit::up-button:pressed, QDateTimeEdit::down-button::pressed
{
    background-color: #4969ff;
    border: 1px solid #4969ff;

}


QSpinBox::down-arrow,
QDoubleSpinBox::down-arrow,
QDateTimeEdit::down-arrow
{
    image: url(://arrow-down.png);
    width: 7px;

}


QSpinBox::up-arrow,
QDoubleSpinBox::up-arrow,
QDateTimeEdit::up-arrow
{
    image: url(://arrow-up.png);
    width: 7px;

}


/*-----QLineEdit-----*/
QLineEdit
{
	background-color: #525251;
	color: #ffffff;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 2px;

}


QLineEdit::disabled
{
	background-color: #404040;
	color: #656565;
	border-width: 1px;
	border-radius: 3px;
	border-color: #051a39;
	padding: 2px;

}


/*-----QTextEdit-----*/
QTextEdit
{
	background-color: #ffffff;
	color: #010201;
	border-color: #051a39;

}


QTextEdit::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


/*-----QGroupBox-----*/
QGroupBox 
{
    border: 1px solid;
    border-color: #607cff;
    margin-top: 22px;

}


QGroupBox::title  
{
    background-color: #607cff;
    color: #ffffff;
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 5px;
	border-top-left-radius: 3px;
	border-top-right-radius: 3px;

}


QGroupBox::title::disabled
{
	background-color: #404040;
	color: #656565;
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 5px;
	border-top-left-radius: 3px;
	border-top-right-radius: 3px;

}


/*-----QCheckBox-----*/
QCheckBox::indicator
{
    color: #b1b1b1;
    background-color: #323232;
    border: 1px solid #b1b1b1;
    width: 12px;
    height: 12px;

}


QCheckBox::indicator:checked
{
    image:url(://checkbox.png);
    border: 1px solid #607cff;

}


QCheckBox::indicator:unchecked:hover
{
    border: 1px solid #607cff;

}


QCheckBox::disabled
{
	color: #656565;

}


QCheckBox::indicator:disabled
{
	background-color: #656565;
	color: #656565;
    border: 1px solid #656565;

}


/*-----QRadioButton-----*/
QRadioButton::indicator::unchecked
{ 
	border: 2px inset gray; 
	border-radius: 5px; 
	background-color:  #fff;
	width: 9px; 
	height: 9px; 

}


QRadioButton::indicator::unchecked:hover
{ 
	border: 2px solid #607cff; 
	border-radius: 5px; 
	background-color:  #fff;
	width: 9px; 
	height: 9px; 

}


QRadioButton::indicator::checked
{ 
	border: 2px inset darkgray; 
	border-radius: 5px; 
	background-color: #4969ff; 
	width: 9px; 
	height: 9px; 

}


QRadioButton::disabled
{
	color: #656565;

}


QRadioButton::indicator:disabled
{
	background-color: #656565;
	color: #656565;
    border: 2px solid #656565;

}


/*-----QTableView & QTableWidget-----*/
QTableView
{
    background-color: #242526;
    border: 1px solid #32414B;
    color: #f0f0f0;
    gridline-color: #8faaff;
    outline : 0;

}


QTableView::disabled
{
    background-color: #242526;
    border: 1px solid #32414B;
    color: #656565;
    gridline-color: #656565;
    outline : 0;

}


QTableView::item:hover 
{
    background-color: #26264f;
    color: #f0f0f0;

}


QTableView::item:selected 
{
    background-color: #1a1b1c;
    border: 2px solid #4969ff;
    color: #F0F0F0;

}


QTableView::item:selected:disabled
{
    background-color: #1a1b1c;
    border: 2px solid #525251;
    color: #656565;

}


QTableCornerButton::section
{
    background-color: #505050;
    color: #fff;

}


QHeaderView::section
{
    background-color: #525251;
    color: #fff;
    text-align: left;
	padding: 4px;
	
}


QHeaderView::section:disabled
{
    background-color: #525251;
    color: #656565;

}


QHeaderView::section:checked
{
    color: #fff;
    background-color: #4969ff;

}


QHeaderView::section:checked:disabled
{
    color: #656565;
    background-color: #525251;

}


QHeaderView::section::vertical::first,
QHeaderView::section::vertical::only-one
{
    border-top: 1px solid #353635;

}


QHeaderView::section::vertical
{
    border-top: 1px solid #353635;

}


QHeaderView::section::horizontal::first,
QHeaderView::section::horizontal::only-one
{
    border-left: 1px solid #353635;

}


QHeaderView::section::horizontal
{
    border-left: 1px solid #353635;

}


/*-----QTabWidget-----*/
QTabBar::tab
{
	background-color: #262626;
	color: #ffffff;
	border-style: solid;
	border-width: 1px;
	border-top-left-radius: 3px;
	border-top-right-radius: 3px;
	border-color: #051a39;
	padding: 5px;

}


QTabBar::tab:disabled
{
	background-color: #656565;
	color: #656565;

}


QTabWidget::pane 
{
	background-color: #262626;
	color: #ffffff;
    border: 1px solid;
    border-color: #607cff;

}


QTabBar::tab:selected
{
    background-color: #607cff;
	color: #ffffff;
	border-style: solid;
	border-width: 1px;
	border-top-left-radius: 3px;
	border-top-right-radius: 3px;
	border-color: #051a39;
	padding: 5px;

}


QTabBar::tab:selected:disabled
{
	background-color: #404040;
	color: #656565;

}


QTabBar::tab:!selected 
{
    background-color: #262626;

}


QTabBar::tab:!selected:hover 
{
    background-color: #8399ff;

}


QTabBar::tab:top:!selected 
{
    margin-top: 3px;

}


QTabBar::tab:bottom:!selected 
{
    margin-bottom: 3px;

}


QTabBar::tab:top, QTabBar::tab:bottom 
{
    min-width: 8ex;
    margin-right: -1px;
    padding: 5px 10px 5px 10px;

}


QTabBar::tab:top:selected 
{
    border-bottom-color: none;

}


QTabBar::tab:bottom:selected 
{
    border-top-color: none;

}


QTabBar::tab:top:last, QTabBar::tab:bottom:last,
QTabBar::tab:top:only-one, QTabBar::tab:bottom:only-one 
{
    margin-right: 0;

}


QTabBar::tab:left:!selected 
{
    margin-right: 3px;

}


QTabBar::tab:right:!selected
{
    margin-left: 3px;

}


QTabBar::tab:left, QTabBar::tab:right 
{
    min-height: 8ex;
    margin-bottom: -1px;
    padding: 10px 5px 10px 5px;

}


QTabBar::tab:left:selected 
{
    border-left-color: none;

}


QTabBar::tab:right:selected 
{
    border-right-color: none;

}


QTabBar::tab:left:last, QTabBar::tab:right:last,
QTabBar::tab:left:only-one, QTabBar::tab:right:only-one 
{
    margin-bottom: 0;

}


/*-----QSlider-----*/
QSlider::groove:horizontal 
{
	background-color: transparent;
	height: 5px;

}


QSlider::sub-page:horizontal 
{
	background-color: #607cff;

}


QSlider::add-page:horizontal 
{
	background-color: #666765;

}


QSlider::handle:horizontal 
{
	background-color: #607cff;
	width: 14px;
	margin-top: -6px;
	margin-bottom: -6px;
	border-radius: 3px;

}


QSlider::handle:horizontal:hover 
{
	background-color: #607cff;
	border-radius: 3px;

}


QSlider::sub-page:horizontal:disabled 
{
	background-color: #bbb;
	border-color: #999;

}


QSlider::add-page:horizontal:disabled 
{
	background-color: #eee;
	border-color: #999;

}


QSlider::handle:horizontal:disabled 
{
	background-color: #eee;
	border: 1px solid #aaa;
	border-radius: 3px;

}


QSlider::groove:vertical 
{
	background-color: transparent;
	width: 5px;

}


QSlider::sub-page:vertical 
{
	background-color: #607cff;

}


QSlider::add-page:vertical 
{
	background-color: #666765;

}


QSlider::handle:vertical 
{
	background-color: #607cff;
	height: 14px;
	margin-left: -6px;
	margin-right: -6px;
	border-radius: 3px;

}


QSlider::handle:vertical:hover 
{
	background-color: #607cff;
	border-radius: 3px;

}


QSlider::sub-page:vertical:disabled 
{
	background-color: #bbb;
	border-color: #999;

}


QSlider::add-page:vertical:disabled 
{
	background-color: #eee;
	border-color: #999;

}


QSlider::handle:vertical:disabled 
{
	background-color: #eee;
	border: 1px solid #aaa;
	border-radius: 3px;

}


/*-----QDial-----*/
QDial
{
	background-color: #607cff;

}


QDial::disabled
{
	background-color: #404040;

}


/*-----QScrollBar-----*/
QScrollBar:horizontal
{
    border: 1px solid #222222;
    background-color: #3d3d3d;
    height: 13px;
    margin: 0px 16px 0 16px;

}


QScrollBar::handle:horizontal
{
    background: #607cff;
    min-height: 20px;

}


QScrollBar::add-line:horizontal
{
    border: 1px solid #1b1b19;
    background-color: #607cff;
    width: 14px;
    subcontrol-position: right;
    subcontrol-origin: margin;

}


QScrollBar::sub-line:horizontal
{
    border: 1px solid #1b1b19;
    background-color: #607cff;
    width: 14px;
    subcontrol-position: left;
    subcontrol-origin: margin;

}


QScrollBar::right-arrow:horizontal
{
    image: url(://arrow-right.png);
    width: 6px;
    height: 6px;

}


QScrollBar::left-arrow:horizontal
{
    image: url(://arrow-left.png);
    width: 6px;
    height: 6px;

}


QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal
{
    background: none;

}


QScrollBar:vertical
{
    background-color: #3d3d3d;
    width: 13px;
    margin: 16px 0 16px 0;
    border: 1px solid #222222;

}


QScrollBar::handle:vertical
{
    background-color: #607cff;
    min-height: 20px;

}


QScrollBar::add-line:vertical
{
    border: 1px solid #1b1b19;
    background-color: #607cff;
    height: 14px;
    subcontrol-position: bottom;
    subcontrol-origin: margin;

}


QScrollBar::sub-line:vertical
{
    border: 1px solid #1b1b19;
    background-color: #607cff;
    height: 14px;
    subcontrol-position: top;
    subcontrol-origin: margin;

}


QScrollBar::up-arrow:vertical
{
    image: url(://arrow-up.png);
    width: 6px;
    height: 6px;

}


QScrollBar::down-arrow:vertical
{
    image: url(://arrow-down.png);
    width: 6px;
    height: 6px;

}


QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical
{
    background: none;

}


/*-----QProgressBar-----*/
QProgressBar
{
	background-color: #383838;
	color: #ffffff;
	border: 1px solid #607cff;
	border-radius: 3px;
	text-align: center;

}


QProgressBar::chunk {
	background-color: #607cff;
	color: #fff;

}


QProgressBar::chunk:disabled {
	background-color: #656565;
	border: 1px solid #aaa;
	color: #656565;
}


/*-----QStatusBar-----*/
QStatusBar
{
	background-color: #0a0a0a;
	color: #ffffff;
	border-color: #051a39;

}


'''

FILES['OpenCryCommunity/Editor/Scripts/open_cry_themes/styles/ManjaroMix.qss'] = '''
/*
ManjaroMix Style Sheet for QT Applications
Author: Jaime A. Quiroga P.
Company: GTRONICK
Last updated: 25/02/2020, 15:42.
Available at: https://github.com/GTRONICK/QSS/blob/master/ManjaroMix.qss
*/
QMainWindow {
	background-color:#151a1e;
}
QCalendar {
	background-color: #151a1e;
}
QTextEdit {
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
	background-color: #222b2e;
	color: #d3dae3;
}
QPlainTextEdit {
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
	background-color: #222b2e;
	color: #d3dae3;
}
QToolButton {
	border-style: solid;
	border-top-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(215, 215, 215), stop:1 rgb(222, 222, 222));
	border-right-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(217, 217, 217), stop:1 rgb(227, 227, 227));
	border-left-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(227, 227, 227), stop:1 rgb(217, 217, 217));
	border-bottom-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(215, 215, 215), stop:1 rgb(222, 222, 222));
	border-width: 1px;
	border-radius: 5px;
	color: #d3dae3;
	padding: 2px;
	background-color: rgb(255,255,255);
}
QToolButton:hover{
	border-style: solid;
	border-top-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(195, 195, 195), stop:1 rgb(222, 222, 222));
	border-right-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(197, 197, 197), stop:1 rgb(227, 227, 227));
	border-left-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(227, 227, 227), stop:1 rgb(197, 197, 197));
	border-bottom-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(195, 195, 195), stop:1 rgb(222, 222, 222));
	border-width: 1px;
	border-radius: 5px;
	color: rgb(0,0,0);
	padding: 2px;
	background-color: rgb(255,255,255);
}
QToolButton:pressed{
	border-style: solid;
	border-top-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(215, 215, 215), stop:1 rgb(222, 222, 222));
	border-right-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(217, 217, 217), stop:1 rgb(227, 227, 227));
	border-left-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(227, 227, 227), stop:1 rgb(217, 217, 217));
	border-bottom-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(215, 215, 215), stop:1 rgb(222, 222, 222));
	border-width: 1px;
	border-radius: 5px;
	color: rgb(0,0,0);
	padding: 2px;
	background-color: rgb(142,142,142);
}
QPushButton{
	border-style: solid;
	border-color: #050a0e;
	border-width: 1px;
	border-radius: 5px;
	color: #d3dae3;
	padding: 2px;
	background-color: #151a1e;
}
QPushButton::default{
	border-style: solid;
	border-color: #050a0e;
	border-width: 1px;
	border-radius: 5px;
	color: #FFFFFF;
	padding: 2px;
	background-color: #151a1e;;
}
QPushButton:hover{
	border-style: solid;
	border-color: #050a0e;
	border-width: 1px;
	border-radius: 5px;
	color: #d3dae3;
	padding: 2px;
	background-color: #1c1f1f;
}
QPushButton:pressed{
	border-style: solid;
	border-color: #050a0e;
	border-width: 1px;
	border-radius: 5px;
	color: #d3dae3;
	padding: 2px;
	background-color: #2c2f2f;
}
QPushButton:disabled{
	border-style: solid;
	border-top-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(215, 215, 215), stop:1 rgb(222, 222, 222));
	border-right-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(217, 217, 217), stop:1 rgb(227, 227, 227));
	border-left-color: qlineargradient(spread:pad, x1:0, y1:0.5, x2:1, y2:0.5, stop:0 rgb(227, 227, 227), stop:1 rgb(217, 217, 217));
	border-bottom-color: qlineargradient(spread:pad, x1:0.5, y1:1, x2:0.5, y2:0, stop:0 rgb(215, 215, 215), stop:1 rgb(222, 222, 222));
	border-width: 1px;
	border-radius: 5px;
	color: #808086;
	padding: 2px;
	background-color: rgb(142,142,142);
}
QLineEdit {
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
	background-color: #222b2e;
	color: #d3dae3;
}
QLabel {
	color: #d3dae3;
}
QLCDNumber {
	color: #4d9b87;
}
QProgressBar {
	text-align: center;
	color: #d3dae3;
	border-radius: 10px;
	border-color: transparent;
	border-style: solid;
	background-color: #52595d;
}
QProgressBar::chunk {
	background-color: #214037	;
	border-radius: 10px;
}
QMenuBar {
	background-color: #151a1e;
}
QMenuBar::item {
	color: #d3dae3;
  	spacing: 3px;
  	padding: 1px 4px;
	background-color: #151a1e;
}

QMenuBar::item:selected {
  	background-color: #252a2e;
	color: #FFFFFF;
}
QMenu {
	background-color: #151a1e;
}
QMenu::item:selected {
	background-color: #252a2e;
	color: #FFFFFF;
}
QMenu::item {
	color: #d3dae3;
	background-color: #151a1e;
}
QTabWidget {
	color:rgb(0,0,0);
	background-color:#000000;
}
QTabWidget::pane {
		border-color: #050a0e;
		background-color: #1e282c;
		border-style: solid;
		border-width: 1px;
    	border-bottom-left-radius: 4px;
		border-bottom-right-radius: 4px;
}
QTabBar::tab:first {
	border-style: solid;
	border-left-width:1px;
	border-right-width:0px;
	border-top-width:1px;
	border-bottom-width:0px;
	border-top-color: #050a0e;
	border-left-color: #050a0e;
	border-bottom-color: #050a0e;
	border-top-left-radius: 4px;
	color: #d3dae3;
	padding: 3px;
	margin-left:0px;
	background-color: #151a1e;
}
QTabBar::tab:last {
	border-style: solid;
	border-top-width:1px;
	border-left-width:1px;
	border-right-width:1px;
	border-bottom-width:0px;
	border-color: #050a0e;
	border-top-right-radius: 4px;
	color: #d3dae3;
	padding: 3px;
	margin-left:0px;
	background-color: #151a1e;
}
QTabBar::tab {
	border-style: solid;
	border-top-width:1px;
	border-bottom-width:0px;
	border-left-width:1px;
	border-top-color: #050a0e;
	border-left-color: #050a0e;
	border-bottom-color: #050a0e;
	color: #d3dae3;
	padding: 3px;
	margin-left:0px;
	background-color: #151a1e;
}
QTabBar::tab:selected, QTabBar::tab:last:selected, QTabBar::tab:hover {
  	border-style: solid;
  	border-left-width:1px;
	border-bottom-width:0px;
	border-right-color: transparent;
	border-top-color: #050a0e;
	border-left-color: #050a0e;
	border-bottom-color: #050a0e;
	color: #FFFFFF;
	padding: 3px;
	margin-left:0px;
	background-color: #1e282c;
}

QTabBar::tab:selected, QTabBar::tab:first:selected, QTabBar::tab:hover {
  	border-style: solid;
  	border-left-width:1px;
  	border-bottom-width:0px;
  	border-top-width:1px;
	border-right-color: transparent;
	border-top-color: #050a0e;
	border-left-color: #050a0e;
	border-bottom-color: #050a0e;
	color: #FFFFFF;
	padding: 3px;
	margin-left:0px;
	background-color: #1e282c;
}

QCheckBox {
	color: #d3dae3;
	padding: 2px;
}
QCheckBox:disabled {
	color: #808086;
	padding: 2px;
}

QCheckBox:hover {
	border-radius:4px;
	border-style:solid;
	padding-left: 1px;
	padding-right: 1px;
	padding-bottom: 1px;
	padding-top: 1px;
	border-width:1px;
	border-color: transparent;
}
QCheckBox::indicator:checked {

	height: 10px;
	width: 10px;
	border-style:solid;
	border-width: 1px;
	border-color: #4fa08b;
	color: #000000;
	background-color: qradialgradient(cx:0.4, cy:0.4, radius: 1.5,fx:0, fy:0, stop:0 #1e282c, stop:0.3 #1e282c, stop:0.4 #4fa08b, stop:0.5 #1e282c, stop:1 #1e282c);
}
QCheckBox::indicator:unchecked {

	height: 10px;
	width: 10px;
	border-style:solid;
	border-width: 1px;
	border-color: #4fa08b;
	color: #000000;
}
QRadioButton {
	color: #d3dae3;
	padding: 1px;
}
QRadioButton::indicator:checked {
	height: 10px;
	width: 10px;
	border-style:solid;
	border-radius:5px;
	border-width: 1px;
	border-color: #4fa08b;
	color: #a9b7c6;
	background-color: qradialgradient(cx:0.5, cy:0.5, radius:0.4,fx:0.5, fy:0.5, stop:0 #4fa08b, stop:1 #1e282c);
}
QRadioButton::indicator:!checked {
	height: 10px;
	width: 10px;
	border-style:solid;
	border-radius:5px;
	border-width: 1px;
	border-color: #4fa08b;
	color: #a9b7c6;
	background-color: transparent;
}
QStatusBar {
	color:#027f7f;
}
QSpinBox {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}
QDoubleSpinBox {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}
QTimeEdit {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}
QDateTimeEdit {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}
QDateEdit {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}
QFontComboBox {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}
QComboBox {
	color: #d3dae3;
	background-color: #222b2e;
	border-width: 1px;
	border-style: solid;
	border-color: #4fa08b;
}

QDial {
	background: #16a085;
}

QToolBox {
	color: #a9b7c6;
	background-color: #222b2e;
}
QToolBox::tab {
	color: #a9b7c6;
	background-color:#222b2e;
}
QToolBox::tab:selected {
	color: #FFFFFF;
	background-color:#222b2e;
}
QScrollArea {
	color: #FFFFFF;
	background-color:#222b2e;
}
QSlider::groove:horizontal {
	height: 5px;
	background-color: #52595d;
}
QSlider::groove:vertical {
	width: 5px;
	background-color: #52595d;
}
QSlider::handle:horizontal {
	background: #1a2224;
	border-style: solid;
	border-width: 1px;
	border-color: rgb(207,207,207);
	width: 12px;
	margin: -5px 0;
	border-radius: 7px;
}
QSlider::handle:vertical {
	background: #1a2224;
	border-style: solid;
	border-width: 1px;
	border-color: rgb(207,207,207);
	height: 12px;
	margin: 0 -5px;
	border-radius: 7px;
}
QSlider::add-page:horizontal {
    background: #52595d;
}
QSlider::add-page:vertical {
    background: #52595d;
}
QSlider::sub-page:horizontal {
    background-color: #15433a;
}
QSlider::sub-page:vertical {
    background-color: #15433a;
}
QScrollBar:horizontal {
	max-height: 10px;
	border: 1px transparent grey;
	margin: 0px 20px 0px 20px;
	background: transparent;
}
QScrollBar:vertical {
	max-width: 10px;
	border: 1px transparent grey;
	margin: 20px 0px 20px 0px;
	background: transparent;
}
QScrollBar::handle:horizontal {
	background: #52595d;
	border-style: transparent;
	border-radius: 4px;
	min-width: 25px;
}
QScrollBar::handle:horizontal:hover {
	background: #58a492;
	border-style: transparent;
	border-radius: 4px;
	min-width: 25px;
}
QScrollBar::handle:vertical {
	background: #52595d;
	border-style: transparent;
	border-radius: 4px;
	min-height: 25px;
}
QScrollBar::handle:vertical:hover {
	background: #58a492;
	border-style: transparent;
	border-radius: 4px;
	min-height: 25px;
}
QScrollBar::add-line:horizontal {
   border: 2px transparent grey;
   border-top-right-radius: 4px;
   border-bottom-right-radius: 4px;
   background: #15433a;
   width: 20px;
   subcontrol-position: right;
   subcontrol-origin: margin;
}
QScrollBar::add-line:horizontal:pressed {
   border: 2px transparent grey;
   border-top-right-radius: 4px;
   border-bottom-right-radius: 4px;
   background: rgb(181,181,181);
   width: 20px;
   subcontrol-position: right;
   subcontrol-origin: margin;
}
QScrollBar::add-line:vertical {
   border: 2px transparent grey;
   border-bottom-left-radius: 4px;
   border-bottom-right-radius: 4px;
   background: #15433a;
   height: 20px;
   subcontrol-position: bottom;
   subcontrol-origin: margin;
}
QScrollBar::add-line:vertical:pressed {
   border: 2px transparent grey;
   border-bottom-left-radius: 4px;
   border-bottom-right-radius: 4px;
   background: rgb(181,181,181);
   height: 20px;
   subcontrol-position: bottom;
   subcontrol-origin: margin;
}
QScrollBar::sub-line:horizontal {
   border: 2px transparent grey;
   border-top-left-radius: 4px;
   border-bottom-left-radius: 4px;
   background: #15433a;
   width: 20px;
   subcontrol-position: left;
   subcontrol-origin: margin;
}
QScrollBar::sub-line:horizontal:pressed {
   border: 2px transparent grey;
   border-top-left-radius: 4px;
   border-bottom-left-radius: 4px;
   background: rgb(181,181,181);
   width: 20px;
   subcontrol-position: left;
   subcontrol-origin: margin;
}
QScrollBar::sub-line:vertical {
   border: 2px transparent grey;
   border-top-left-radius: 4px;
   border-top-right-radius: 4px;
   background: #15433a;
   height: 20px;
   subcontrol-position: top;
   subcontrol-origin: margin;
}
QScrollBar::sub-line:vertical:pressed {
   border: 2px transparent grey;
   border-top-left-radius: 4px;
   border-top-right-radius: 4px;
   background: rgb(181,181,181);
   height: 20px;
   subcontrol-position: top;
   subcontrol-origin: margin;
}

QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
   background: none;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
   background: none;
}
'''

FILES['OpenCryCommunity/Editor/Scripts/open_cry_themes/styles/Medize.qss'] = '''
/*Copyright (c) DevSec Studio. All rights reserved.

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED *AS IS*, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
*/

QWidget{
	background-color: #e6e7eb;
}

/*-----QLabel-----*/
QLabel
{
	background-color: transparent;
	color: #000000;
	border-color: #000000;

}


/*-----QMenuBar-----*/
QMenuBar
{
	background-color: #d6e1f0;
	color: #000;

}


QMenuBar::disabled
{
	background-color: #404040;
	color: #656565;
	border-color: #051a39;

}


QMenuBar::item
{
    background-color: transparent;

}


QMenuBar::item:selected
{
    background-color: #a7dfff;
	color: #000;

}


QMenuBar::item:pressed
{
    background-color: #98daff;
    border: 1px solid #000;
    margin-bottom: -1px;
    padding-bottom: 1px;

}


/*-----QMenu-----*/
QMenu
{
    background-color: #beccde;
    border: 1px solid;
    color: #000;

}


QMenu QWidget{
	background-color: transparent;

}


QMenu::separator
{
    height: 1px;
    background-color: #6d8eff;
    color: #ffffff;
    padding-left: 4px;
    margin-left: 10px;
    margin-right: 5px;

}


QMenu::item
{
    min-width : 150px;
    padding: 3px 20px 3px 20px;

}


QMenu::item:selected
{
    background-color: #d6e1f0;
    color: #000;

}


QMenu::item:disabled
{
    color: #262626;

}


/*-----QToolBar-----*/
QToolBar
{
	background-color: #d6e1f0;
	color: #ffffff;
	border-color: #000000;

}


/*-----QToolButton-----*/
QToolButton
{
	background-color: #d6e1f0;
	color: #ffffff;
	border-color: #000000;

}


QToolButton::hover
{
	background-color: #f0f5f3;
	color: #ffffff;
	border: none;

}


QToolButton::checked:hover
{
	background-color: #5cc4ff;
	color: #ffffff;
	border: none;

}


QToolButton::pressed
{
	background-color: #5cc4ff;
	color: #ffffff;
	border: none;

}


QToolButton::checked
{
	background-color: #5cc4ff;
	color: #ffffff;
	border: none;
	show-decoration-selected: 0;
	outline: 0;

}


/*-----QToolTip-----*/
QToolTip
{
    border: 1px solid black;
    background-color: #b2c1d5;
    border-radius: 0px;
    color: #000;
}


/*-----QLineEdit-----*/
QLineEdit{
	background-color: #fefffc;
	color: #000;

}


/*-----QTextEdit-----*/
QTableWidget{
	background-color: #fff;
	padding: 10px;
	
}


/*-----QComboBox-----*/
QComboBox
{
    background-color: #fefefe;
    border: 1px solid #1e1e1e;
    border-radius: 0px;
    padding-left: 6px;
    color: #000;
    height: 20px;

}


QComboBox:on
{
	background-color: #fefefe;

}


QComboBox QAbstractItemView
{
    background-color: #dcdcdf;
    color: #000;
    border: 1px solid black;
    selection-background-color: #217346;
    selection-color: #dcdcdf;
    outline: 0;

}


QComboBox::drop-down
{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 15px;
    border-left-width: 0px;
    border-left-color: darkgray;
    border-left-style: solid; 
    border-top-right-radius: 3px; 
    border-bottom-right-radius: 3px;

}


QComboBox::down-arrow
{
	image: url("./ressources/down_arrow.png");
	width:8px;
	height:8px;

}


/*-----QSpinBox-----*/
QSpinBox
{
    background-color: #fefefe;
    border-width: 1px;
    border-color: #1e1e1e;
    border-style: solid;
    color: #000;
    padding: 2px;
    selection-background-color: #4e4e8f;

}


QSpinBox::up-button, 
QSpinBox::down-button
{
    background-color: #fefefe;

}


QSpinBox::up-button:hover, 
QSpinBox::down-button:hover
{
    background-color: #fefefe;

}


QSpinBox::up-button:pressed, 
QSpinBox::down-button:pressed
{
    background-color: #ebebeb;
    border: 1px solid #ebebeb;

}


QSpinBox::down-arrow
{
    image: url("./ressources/down_arrow.png");
    width: 7px;

}


QSpinBox::up-arrow
{
    image: url("./ressources/up_arrow.png");
    width: 7px;

}


/*-----QSlider-----*/
QSlider 
{
    background-color: transparent;
    padding: 2px;

}

QSlider::groove:horizontal 
{
	subcontrol-origin: content;
	background-color: transparent;
	height: 15px;

}

QSlider::handle:horizontal 
{
    background-color: #4ebfff;
    width: 15px;
    border-radius: 7px;

}

QSlider::sub-page:horizontal 
{
    background-color: #999;
    margin: 5px;
    border-radius: 5px;

}

QSlider::add-page:horizontal 
{
    background-color: #666;
    margin: 5px;
    border-radius: 5px;

}


/*-----QScrollBar-----*/
QScrollBar:horizontal 
{
    background-color: #beccde;
	border: 1px solid darkgray;
    height: 15px;

}


QScrollBar::handle:horizontal 
{
    border: 1px solid gray;
	min-width: 100px;
    background-color: #e6edf6;

}


QScrollBar::add-line:horizontal, 
QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, 
QScrollBar::sub-page:horizontal 
{
    width: 0px;
    background-color: transparent;

}


QScrollBar:vertical 
{
    background-color: #beccde;
	border: 1px solid darkgray;
    width: 14px;

}


QScrollBar::handle:vertical 
{
    border: 1px solid gray;
	min-height: 100px;
    background-color: #e6edf6;

}


QScrollBar::add-line:vertical, 
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, 
QScrollBar::sub-page:vertical 
{
    height: 0px;
    background-color: transparent;

}


/*-----QStatusBar-----*/
QStatusBar
{
	background-color: #d6e1f0;
	color: #000000;
	border-color: #000000;

}


'''

FILES['OpenCryCommunity/Editor/Scripts/open_cry_themes/styles/MyWatch.qss'] = '''
/*Copyright (c) DevSec Studio. All rights reserved.

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED *AS IS*, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
*/

/*-----QWidget-----*/
QWidget
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(24, 25, 29, 255),stop:1 rgba(42, 44, 51, 255));
	color: #000000;
	border-color: #000000;

}


/*-----QLabel-----*/
QLabel
{
	background-color: transparent;
	color: #ffffff;

}


QLabel::disabled
{
	background-color: transparent;
	color: gray;

}


/*-----QMenuBar-----*/
QMenuBar
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(42, 44, 51, 255), stop:1 rgba(24, 25, 29, 255));
	color: #eee;
	border-color: #000000;

}


QMenuBar::item
{
    background-color: transparent;

}


QMenuBar::item:disabled
{
    background-color: transparent;
	color: gray;

}


QMenuBar::item:selected
{
    background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(171, 129, 102, 255),stop:1 rgba(140, 107, 85, 255));

}


QMenuBar::item:pressed
{
    background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(121, 79, 52, 255),stop:1 rgba(90, 57, 35, 255));
    border: 1px solid #794f34;
    margin-bottom: -1px;
    padding-bottom: 1px;

}


/*-----QMenu-----*/
QMenu
{
    background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(24, 25, 29, 255),stop:1 rgba(42, 44, 51, 255));
    border: 1px solid;
    color: #eee;

}


QMenu::separator
{
    height: 1px;
    background-color: #000;
    color: #ffffff;
    padding-left: 4px;
    margin-left: 10px;
    margin-right: 5px;

}


QMenu::item
{
    min-width : 150px;
    padding: 3px 20px 3px 20px;

}


QMenu::item:selected
{
    background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(121, 79, 52, 255),stop:1 rgba(90, 57, 35, 255));
    color: #ffffff;

}


QMenu::item:disabled
{
    color: #262626;

}



/*-----QPushButton-----*/
QPushButton
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(151, 109, 82, 255),stop:1 rgba(120, 87, 65, 255));
	color: #000000;
	border-color: #000000;
	border-radius: 3px;

}


QPushButton::hover
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(171, 129, 102, 255),stop:1 rgba(140, 107, 85, 255));
	color: #000000;
	border-color: #000000;
	border-radius: 3px;

}


QPushButton::pressed
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(121, 79, 52, 255),stop:1 rgba(90, 57, 35, 255));
	color: #000000;
	border-color: #000000;
	border-radius: 3px;

}


QPushButton::checked
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(121, 79, 52, 255),stop:1 rgba(90, 57, 35, 255));
	color: #000000;
	border-color: #000000;
	border-radius: 3px;

}


/*-----QSlider-----*/
QSlider{
	background-color: transparent;

}


QSlider::groove:horizontal 
{
	background-color: transparent;
	height: 3px;

}


QSlider::sub-page:horizontal 
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(121, 79, 52, 255),stop:1 rgba(90, 57, 35, 255));

}


QSlider::add-page:horizontal 
{
	background-color: #666765;

}


QSlider::handle:horizontal 
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(151, 109, 82, 255),stop:1 rgba(120, 87, 65, 255));
	width: 14px;
	margin: -5px;
	border-radius: 6px;

}


QSlider::handle:horizontal:hover 
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(121, 79, 52, 255),stop:1 rgba(90, 57, 35, 255));

}


QSlider::sub-page:horizontal:disabled 
{
	background-color: #bbb;
	border-color: #999;

}


QSlider::add-page:horizontal:disabled 
{
	background-color: #eee;
	border-color: #999;

}


QSlider::handle:horizontal:disabled 
{
	background-color: #eee;
	border: 1px solid #aaa;
	border-radius: 3px;

}


/*-----QStatusBar-----*/
QStatusBar
{
	background-color: qlineargradient(spread:repeat, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(42, 44, 51, 255), stop:1 rgba(24, 25, 29, 255));
	color: #eee;
	border-color: #000000;

}


'''

FILES['OpenCryCommunity/Editor/Scripts/open_cry_themes/styles/VisualScript.qss'] = '''
/*Copyright (c) DevSec Studio. All rights reserved.

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED *AS IS*, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
*/

/*-----QWidget-----*/
QWidget
{
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(39, 39, 39, 255),stop:1 rgba(58, 58, 58, 255));
	color: #fff;

}


/*-----QLabel-----*/
QLabel
{
	background-color: transparent;
	color: #fff;

}


/*-----QMenuBar-----*/
QMenuBar 
{
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(39, 39, 39, 255),stop:1 rgba(58, 58, 58, 255));   
	border: none;
	color: #fff;

}


QMenuBar::item 
{
	background-color: transparent;

}


QMenuBar::item:selected 
{
	background-color: #303030;
	color: #fff;

}


QMenuBar::item:pressed 
{
	background-color: #1c1c1c;
	color: #fff;

}


/*-----QMenu-----*/
QMenu
{
    background-color: #1c1c1c;
    border: 1px solid #222;
    padding: 4px;
    padding-right: 0px;

}


QMenu::item
{
    background-color: transparent;
    padding: 2px 20px 2px 20px;

}


QMenu::item:disabled
{
    color: #555;
    background-color: transparent;
    padding: 2px 20px 2px 20px;

}


QMenu::item:selected
{
    background-color: #ff6530;
    color: #000;

}


/*-----QToolBar-----*/
QToolBar 
{
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(58, 58, 58, 255),stop:1 rgba(39, 39, 39, 255));
    border: none;
    padding: 2px;

}


QToolBar::handle
{
    width: 10px;
    margin: 4px 2px;

}


QToolBar::separator
{
    width: 1px;
    margin: 0px 4px;
    background-color: #565656;

}


/*-----QDialog-----*/
QDialog 
{
	background-color: #1c1c1c;
	border: 1px solid #000;
	border-radius: 1px;
	color: #fff;
	opacity: 20;

}


/*-----QPlainTextEdit-----*/
QPlainTextEdit
{
	color: #fff;
	background-color: #1b1b1b;
	selection-background-color: #bcbcbc;
	selection-color: #000;
	border: 1px solid darkgray;
	border-top: none;
	border-radius : 2px;

}


/*-----QTabBar-----*/
QTabBar 
{
	background-color: transparent;
	margin-top:0px;
	border: 1px solid gray;
}


QTabBar::tear 
{
	width: 10px; 
	border: none;

}


QTabWidget::tab-bar 
{
	border:none;
	left: 0px;

}


QTabBar::tab 
{
	font: 7pt "Verdana";
	font: bold;
	color: #fff;
	padding-left: 15px; 
	padding-right: 15px; 
	height: 25px;
}


QTabWidget::pane 
{
	border: 1px solid rgb(71, 71, 71); 
	margin-top: 0px;

}


QTabBar::tab:!selected 
{
	color: #b1b1b1; 
	border: 1px solid #1b1b1b;
	background-color: #1b1b1b;
}


QTabBar::tab:selected 
{
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(101, 101, 101, 255),stop:1 rgba(66, 66, 66, 255));
	border: 1px solid #414141;
	color: #fff;

}


QTabBar::tab:!selected:hover 
{
	color: #fff; 

}


/*-----QPushButton-----*/
QPushButton 
{
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(82, 82, 82, 255),stop:0.995192 rgba(75, 75, 75, 255));
	color: #000;
	border: 1px solid #606060;
	border-radius: 2px;
	padding: 2px;
	margin-right: 5px;
	
}


QPushButton:hover
{
	background-color: #8b8b8b;
	
}


QPushButton:pressed
{
	background-color: #7c7c7c;

}


QPushButton:checked
{
	background-color: #7c7c7c;

}


/*-----QToolButton-----*/
QToolButton 
{
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(82, 82, 82, 255),stop:0.995192 rgba(75, 75, 75, 255));
	color: #000;
	border: 1px solid #606060;
	border-radius: 2px;
	padding: 2px;
	margin-right: 5px;
	
}


QToolButton:hover
{
	background-color: #8b8b8b;
	
}


QToolButton:pressed
{
	background-color: #7c7c7c;

}


QToolButton:checked
{
	background-color: #7c7c7c;

}


/*-----QDockWidget-----*/
 QDockWidget
{
	color : #000;
	font-weight: bold;

}


QDockWidget::title 
{
	background-color: #888888;
	border: 1px solid rgb(58, 58, 58);
	padding: 2px;

}


QDockWidget::close-button
{
	max-width: 14px;
	max-height: 14px;
	margin-top:1px;

}


QDockWidget::float-button
{
	max-width: 14px;
	max-height: 14px;
	margin-top:1px;

}


QDockWidget::close-button:hover
{
	border: none;
	background-color: none;

}


QDockWidget::float-button:hover
{
	border: none;
	background-color: none;

}


/*-----QTreeWidget-----*/
QTreeWidget
{
	show-decoration-selected: 0;
	selection-background-color: transparent; /* Used on Mac */
	selection-color: #fff; /* Used on Mac */
	background-color: #292929;
	border: 1px solid gray;
	padding-top : 5px;
	color: #fff;
	font: 8pt;

}


QTreeView::item:selected
{
	color:#000;
	background-color: #ff6530;
	border-radius: 0px;

}


QTreeView::item:!selected:hover
{
	color:#000;
	background-color: #8b8b8b;
	border: none;
	border-radius: 0px;

}


QTreeView::branch:has-children:!has-siblings:closed,
QTreeView::branch:closed:has-children:has-siblings 
{
	image: url(://tree-closed.png);

}


QTreeView::branch:open:has-children:!has-siblings,
QTreeView::branch:open:has-children:has-siblings  
{
	image: url(://tree-open.png);

}


/*-----QListView-----*/
QListView 
{
    border : none;
	background-color: #292929;
    color: white;
    show-decoration-selected: 1; /* make the selection span the entire width of the view */
    outline: 0;
	border: 1px solid gray;

}


QListView::disabled 
{
	background-color: #656565;
	color: #1b1b1b;
    border: 1px solid #656565;

}


QListView::item 
{
    padding: 1px;

}


QListView::item:alternate 
{
    background-color: #4a4b4d;

}


QListView::item:selected 
{
    border: 1px solid #6a6ea9;
    border: none;
    color: #000;

}


QListView::item:selected:!active 
{
    background-color: #ff6530;
    border: none;
    color: #000;

}


QListView::item:selected:active 
{
    background-color: #ff6530;
    border: none;
    color: #000;

}


QListView::item:hover {
	color:#000;
	background-color: #8b8b8b;
    border: none;

}


/*-----QScrollBar-----*/
QScrollBar:horizontal 
{
	background-color: #1b1b1b;
	height: 17px;
	margin-bottom: 1px;

}


QScrollBar::handle:horizontal 
{
	border-radius : 5px;
	background-color: #ff6530;
	min-width: 50px;
	height : 10px;

}


QScrollBar::add-line:horizontal 
{
	border: none;
	background-color: transparent;
	width: 0px;

}

QScrollBar::add-line:horizontal:hover
{
	background-color: transparent;

}


QScrollBar::add-line:horizontal:pressed
{
	background-color: transparent;

}


QScrollBar::sub-line:horizontal
{
	border: none;
	background-color: transparent;
	border-radius :0px;
	width: 0px;
	
}


QScrollBar::sub-line:horizontal:hover 
{
	background-color: transprarent;

}


QScrollBar::sub-line:horizontal:pressed 
{
	background-color: transparent;

}


QScrollBar:left-arrow:horizontal 
{
	width: 0px;
	height: 0px;
	background: transparent;

}


QScrollBar::right-arrow:horizontal 
{
	width: 0px;
	height: 0px;
	background: transparent;

}


QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal
{
	background-color: transparent;

}


QScrollBar:vertical 
{
	background-color: #1b1b1b;
	border : none;
	width: 10px;

}


QScrollBar::handle:vertical 
{
	background-color: #ff6530;
	min-height: 80px;
	width : 10px;
	margin: 0px;

}


QScrollBar::add-line:vertical
{
	border: none;
	background: transparent;
	height: 0px;
	subcontrol-position: none;
	subcontrol-origin: none;

}


QScrollBar::add-line:vertical:hover 
{
	background-color: transparent;

}

QScrollBar::add-line:vertical:pressed 
{
	background-color: transparent;

}

QScrollBar::sub-line:vertical 
{
	border: none;
	background: transparent;
	height: 0px;

}


QScrollBar::sub-line:vertical:hover 
{
	background-color: transparent;

}


QScrollBar::sub-line:vertical:pressed 
{
	background-color: transparent;

}


QScrollBar::up-arrow:vertical
{
	width: 0px;
	height: 0px;
	background: transparent;

}


QScrollBar::down-arrow:vertical 
{
	width: 0px;
	height: 0px;
	background: transparent;

}


QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical 
{
	background-color: transparent;

}


/*-----QStatusBar-----*/
QStatusBar 
{
	color: #fff;
	background-color: qlineargradient(spread:pad, x1:1, y1:0, x2:1, y2:1, stop:0 rgba(39, 39, 39, 255),stop:1 rgba(58, 58, 58, 255));

}


QStatusBar::item 
{
	background-color: transparent;
	color: #fff;

}

'''

FILES['OpenCryCommunity/LICENSE.txt'] = '''
OpenCryBridge is available under either of these licenses, at your choice:

  * Apache License, Version 2.0   https://www.apache.org/licenses/LICENSE-2.0
  * MIT License                   (text below)

This matches Open 3D Engine. SPDX-License-Identifier: Apache-2.0 OR MIT

Scripts/import_sbox.py downloads s&box sources, Copyright (c) 2025 Facepunch Studios Ltd, which are
MIT-licensed, and stores their license beside them in External/sbox. They are not part of this
repository. If you distribute a build that contains them, include External/sbox/LICENSE.md and the
notices in External/sbox/thirdpartylegalnotices.

----------------------------------------------------------------------------------------------------
MIT License

Copyright (c) 2026 OpenCryBridge contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
'''

FILES['OpenCryCommunity/Licenses/CryEngineCommunityEdition.txt'] = '''
MIT License

Copyright (c) 2025 Pterosoft studio

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''

FILES['OpenCryCommunity/Licenses/GTRONICK-QSS.txt'] = '''
MIT License

Copyright (c) 2018 Jaime Quiroga

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''

FILES['OpenCryCommunity/Licenses/webgl-noise.txt'] = '''
Copyright (C) 2011 by Ashima Arts (Simplex noise)
Copyright (C) 2011-2016 by Stefan Gustavson (Classic noise and others)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
'''

FILES['OpenCryCommunity/README.md'] = '''
# OpenCryCommunity

The parts of [CRYENGINE Community Edition](https://github.com/raiogam/-CRYENGINE-Community-Edition-) (commit `d0407b4`)
that are really open source, ported to O3DE. No Crytek code, no FMOD, no Oculus SDK, no CryEngine install.

| Part | How to use it |
|---|---|
| Comics effect: ink outlines, brightness steps, hatching | `r_comics 1` in the console. `r_comicsBlend`, `r_comicsLevels`, `r_comicsSaturation`, `r_comicsHatching`, `r_comicsOutline`, `r_comicsOutlineWidth`, `r_comicsEdgeThreshold` and `r_comicsTint` adjust it |
| Simplex noise in 2D, 3D and 4D for shaders | `#include <OpenCryCommunity/SimplexNoise.azsli>`, then `SimplexNoise(p)` |
| Editor themes: Darkeum, ManjaroMix, Medize, MyWatch, VisualScript | Enable the QtForPython Gem. Open the **Editor Themes** pane from the Tools menu, or run `import open_cry_themes; open_cry_themes.apply("Darkeum")` |

Copy the folder into the `Gems` folder of O3DE and enable `OpenCryCommunity` for your project.
`OpenCryBridge/Scripts/setup.py` does it too. The effect adds its passes after `PostProcessPass` in every main pipeline
that has one. No pipeline file changes. The effect limits colors to 0 to 1, so it is not for HDR displays.

On a test picture the ported shader gives the same pixels as the original without CryEngine's voxel lighting. The default
edge threshold is lower, because the original one draws hardly any outlines: set `r_comicsEdgeThreshold 0.6` for that look.
Tried on Linux: the effect in O3DE's game launcher and in the Editor, and the themes in the Editor. Tool buttons and check
boxes keep O3DE's look, because the themes would hide their icons. Medize is a light theme, but O3DE's icons are white, so
its panels stay dark.

## What was left out, and why

The MIT license in that repository covers what its authors wrote. Its own README says the engine stays under Crytek's
CRYENGINE license. That license does not allow the code to be copied into another engine, so a file stays out when
Crytek's notice is in it, or when it is a changed copy of a Crytek file.

| Files | Reason |
|---|---|
| 187 source, shader and config files | carry Crytek's name or notice, also where the community changed them |
| `CrySpatial` audio plugin | "Crytek GmbH. All rights reserved", and it needs the closed FMOD SDK |
| `Reflection.cfi`, `Total_Illumination_Shading.cfi`, `DeviceCommandListImpl.h`, `SkyHDR.ext`, CMake files | no notice, but built on Crytek's own shader and renderer code, so their origin is not clear |
| `RayTracing.cfx` | community work, but unfinished: it calls functions that do not exist, and its `.cpp` and `.h` are empty. O3DE has its own ray tracing |
| Oculus and NVIDIA files | their own SDK licenses |
| `GpuSNoise.cfi` | a Crytek conversion. The noise here comes straight from the MIT original by Ashima Arts instead |
| Blender, Light Kims, Pro Blue, `stylesheet*`, `vsstyle` themes | largely the same text as Crytek's own style sheet |
| `Dark.qss` | says nothing about its author |
| Textures, icons, models, particles, the `.dll` files | Crytek assets or binaries |

## Licenses

New code: Apache-2.0 or MIT. Ported parts keep their MIT licenses, in `Licenses` and at the top of the theme files.
'''

FILES['OpenCryCommunity/gem.json'] = '''
{
    "gem_name": "OpenCryCommunity",
    "version": "0.1.0",
    "display_name": "OpenCry Community (open parts of CRYENGINE Community Edition)",
    "license": "MIT",
    "license_url": "https://opensource.org/licenses/MIT",
    "origin": "OpenCryBridge contributors",
    "origin_url": "",
    "type": "Code",
    "summary": "Comics post effect for Atom, simplex noise for AZSL shaders, and Editor themes.",
    "canonical_tags": ["Gem"],
    "user_tags": ["Rendering", "PostEffect", "Editor"],
    "platforms": ["Linux", "Windows"],
    "icon_path": "",
    "requirements": "",
    "documentation_url": "",
    "dependencies": ["Atom_RPI", "Atom_Feature_Common"],
    "repo_uri": "",
    "compatible_engines": [],
    "engine_api_dependencies": []
}
'''

def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).expanduser()
    for gem in ("OpenCryBridge", "OpenCryBridgeUi", "OpenCryCommunity"):
        if (root / gem).exists():
            sys.exit(f"{root / gem} already exists. Nothing was changed.")
    for name, text in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text[1:].encode("utf-8"))
    print(f"Wrote {len(FILES)} files to {root}")


main()
