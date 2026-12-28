// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <AzCore/std/containers/map.h>
#include <AzCore/std/functional.h>
#include <AzCore/std/optional.h>
#include <AzCore/std/string/string.h>
#include <CrySystemBus.h>

namespace OpenCryBridge
{
    //! Logging, console commands and console variables through CryCommon, the CryEngine-derived
    //! layer that ships in O3DE. Falls back to AzCore when CrySystem is not running, as in tools
    //! and headless builds that leave it out.
    class CryServices : private CrySystemEventBus::Handler
    {
    public:
        void Connect();
        void Disconnect();

        void Log(OcbLogLevel level, const char* message) const;
        bool Execute(const char* command) const;
        AZStd::optional<AZStd::string> GetVariable(const char* name) const;

        //! Adds a console command that is sent to the handler as a whole line. Before CrySystem is up it
        //! is remembered. False when the name belongs to someone else.
        bool AddCommand(const char* name, const char* help);
        void SetCommandHandler(AZStd::function<void(const char* line)> handler);

    private:
        void OnCrySystemInitialized(ISystem& system, const SSystemInitParams& parameters) override;
        void OnCrySystemShutdown(ISystem& system) override;

        bool Register(const AZStd::string& name, const AZStd::string& help) const;

        ISystem* m_system = nullptr;
        AZStd::map<AZStd::string, AZStd::string> m_commands; // name to help
    };
} // namespace OpenCryBridge
