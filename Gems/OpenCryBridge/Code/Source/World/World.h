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
