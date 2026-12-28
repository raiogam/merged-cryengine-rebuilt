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
