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
