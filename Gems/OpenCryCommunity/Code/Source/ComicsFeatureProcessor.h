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
