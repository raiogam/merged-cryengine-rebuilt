// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>
#include <OpenCryBridge/OpenCryBridgeTypeIds.h>

#include <AzCore/Component/ComponentBus.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/std/containers/map.h>
#include <AzCore/std/string/string.h>

namespace OpenCryBridge
{
    using PropertyMap = AZStd::map<AZStd::string, AZStd::string>;

    //! The managed runtime, for C++ callers. Main thread only.
    class Requests
    {
    public:
        AZ_RTTI(Requests, RequestsTypeId);
        virtual ~Requests() = default;

        //! False when .NET or the built C# assemblies are missing. The reason is in the log.
        virtual bool IsRunning() const = 0;
        //! Loads a compiled assembly, or a directory of .cs files that is then watched for changes.
        virtual bool LoadScripts(const AZStd::string& path) = 0;
        virtual OcbInstance CreateScript(AZ::EntityId entity, const AZStd::string& type, const PropertyMap& properties) = 0;
        virtual void DestroyScript(OcbInstance instance) = 0;
        virtual bool SetScriptProperty(OcbInstance instance, const AZStd::string& name, const AZStd::string& value) = 0;
        virtual AZStd::string GetScriptProperty(OcbInstance instance, const AZStd::string& name) const = 0;
        //! JSON list of script classes and their editable properties.
        virtual AZStd::string DescribeScripts() const = 0;
    };
    using Interface = AZ::Interface<Requests>;

    //! Shows the picture of the C# panels. Another Gem registers it, so that this one needs no renderer.
    //! OpenCryBridgeUi does it with LyShine. Main thread only.
    class Overlay
    {
    public:
        AZ_RTTI(Overlay, OverlayTypeId);
        virtual ~Overlay() = default;

        //! Size of the game view in pixels. False while there is none.
        virtual bool GetSize(int32_t& width, int32_t& height) const = 0;
        //! RGBA with straight alpha, top row first, copied before returning. Null hides the overlay.
        virtual bool Show(const uint8_t* pixels, int32_t width, int32_t height) = 0;
    };
    using OverlayInterface = AZ::Interface<Overlay>;

    //! The C# script on one entity. Also available to Lua and Script Canvas.
    class CSharpScriptRequests : public AZ::ComponentBus
    {
    public:
        AZ_RTTI(CSharpScriptRequests, CSharpScriptRequestsTypeId);
        virtual ~CSharpScriptRequests() = default;

        virtual bool SetProperty(const AZStd::string& name, const AZStd::string& value) = 0;
        virtual AZStd::string GetProperty(const AZStd::string& name) = 0;
    };
    using CSharpScriptRequestBus = AZ::EBus<CSharpScriptRequests>;
} // namespace OpenCryBridge
