// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "OverlayComponent.h"

#include <AzCore/Memory/SystemAllocator.h>
#include <AzCore/Module/Module.h>

namespace OpenCryBridgeUi
{
    class Module : public AZ::Module
    {
    public:
        AZ_RTTI(Module, "{B5E1A7F4-3C0D-4F0E-8D8A-2F6C4E9B1D53}", AZ::Module);
        AZ_CLASS_ALLOCATOR(Module, AZ::SystemAllocator);

        Module()
        {
            m_descriptors.push_back(OverlayComponent::CreateDescriptor());
        }

        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<OverlayComponent>() };
        }
    };
} // namespace OpenCryBridgeUi

#if defined(O3DE_GEM_NAME)
AZ_DECLARE_MODULE_CLASS(AZ_JOIN(Gem_, O3DE_GEM_NAME), OpenCryBridgeUi::Module)
#else
AZ_DECLARE_MODULE_CLASS(Gem_OpenCryBridgeUi, OpenCryBridgeUi::Module)
#endif
