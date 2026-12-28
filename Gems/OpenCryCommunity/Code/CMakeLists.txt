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
