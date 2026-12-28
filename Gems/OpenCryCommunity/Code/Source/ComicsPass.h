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
