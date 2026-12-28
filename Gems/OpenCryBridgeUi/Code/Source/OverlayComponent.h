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
