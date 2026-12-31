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
