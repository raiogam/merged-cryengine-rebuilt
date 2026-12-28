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
