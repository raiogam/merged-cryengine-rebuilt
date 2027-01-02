// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CSharpScriptComponent.h"
#include "SystemComponent.h"

#include <AzCore/Memory/SystemAllocator.h>
#include <AzCore/Module/Module.h>

namespace OpenCryBridge
{
    class Module : public AZ::Module
    {
    public:
        AZ_RTTI(Module, ModuleTypeId, AZ::Module);
        AZ_CLASS_ALLOCATOR(Module, AZ::SystemAllocator);

        Module()
        {
            m_descriptors.insert(m_descriptors.end(), { SystemComponent::CreateDescriptor(), CSharpScriptComponent::CreateDescriptor() });
        }

        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<SystemComponent>() };
        }
    };
} // namespace OpenCryBridge

AZ_DECLARE_MODULE_CLASS(Gem_OpenCryBridge, OpenCryBridge::Module)
