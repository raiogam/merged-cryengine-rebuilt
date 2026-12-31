// SPDX-License-Identifier: Apache-2.0 OR MIT
#pragma once

#include <OpenCryBridge/BridgeAbi.h>

#include <AzCore/Console/IConsole.h>
#include <AzCore/std/containers/vector.h>
#include <AzCore/std/functional.h>
#include <AzCore/std/optional.h>
#include <AzCore/std/smart_ptr/unique_ptr.h>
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
        CryServices() = default;
        CryServices(const CryServices&) = delete;
        CryServices& operator=(const CryServices&) = delete;

        void Connect();
        void Disconnect();

        void Log(OcbLogLevel level, const char* message) const;
        bool Execute(const char* command) const;
        AZStd::optional<AZStd::string> GetVariable(const char* name) const;

        //! Adds a console command that is sent to the handler as a whole line. It works in both consoles of O3DE:
        //! CryCommon's, which is the Editor's, and AzCore's, which a game opens with the key ~.
        //! False when the name belongs to someone else.
        bool AddCommand(const char* name, const char* help);
        void SetCommandHandler(AZStd::function<void(const char* line)> handler);

    private:
        void OnCrySystemInitialized(ISystem& system, const SSystemInitParams& parameters) override;
        void OnCrySystemShutdown(ISystem& system) override;

        //! A command of AzCore's console. CrySystem copies those to CryCommon's console by itself.
        struct Command
        {
            Command(const char* name, const char* help);

            AZStd::string m_name;
            AZStd::string m_help;
            AZ::ConsoleFunctor<AZStd::string, false> m_functor; // points to the two above, so a command never moves
        };

        ISystem* m_system = nullptr;
        AZStd::vector<AZStd::unique_ptr<Command>> m_commands;
    };
} // namespace OpenCryBridge
