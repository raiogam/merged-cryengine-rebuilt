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
