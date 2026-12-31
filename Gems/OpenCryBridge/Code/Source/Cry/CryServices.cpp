// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "CryServices.h"

#include <AzCore/Debug/Trace.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/std/algorithm.h>

#include <IConsole.h>
#include <ILog.h>
#include <ISystem.h>

namespace OpenCryBridge
{
    namespace
    {
        AZStd::function<void(const char*)> g_commandHandler;

        //! The console hands over the words. The C# side wants the line, because it knows about quotes.
        void RunCommand(AZStd::string& name, const AZ::ConsoleCommandContainer& words)
        {
            AZStd::string line = name;
            for (const AZStd::string_view word : words)
            {
                line += ' ';
                line += word;
            }
            if (g_commandHandler)
            {
                g_commandHandler(line.c_str());
            }
        }
    } // namespace

    CryServices::Command::Command(const char* name, const char* help)
        : m_name(name)
        , m_help(help)
        , m_functor(m_name.c_str(), m_help.c_str(), AZ::ConsoleFunctorFlags::DontReplicate, AZ::TypeId::CreateNull(), m_name, &RunCommand)
    {
    }

    void CryServices::Connect()
    {
        // CrySystem may already be up, for example when the Gem is activated late.
        CrySystemRequestBus::BroadcastResult(m_system, &CrySystemRequestBus::Events::GetCrySystem);
        CrySystemEventBus::Handler::BusConnect();
    }

    void CryServices::Disconnect()
    {
        CrySystemEventBus::Handler::BusDisconnect();
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            for (const auto& command : m_commands)
            {
                console->RemoveCommand(command->m_name.c_str());
            }
        }
        m_commands.clear();
        g_commandHandler = nullptr;
        m_system = nullptr;
    }

    void CryServices::SetCommandHandler(AZStd::function<void(const char* line)> handler)
    {
        g_commandHandler = AZStd::move(handler);
    }

    bool CryServices::AddCommand(const char* name, const char* help)
    {
        // Scripts add their commands again after every reload.
        if (AZStd::any_of(m_commands.begin(), m_commands.end(), [name](const auto& command) { return command->m_name == name; }))
        {
            return true;
        }
        auto* console = AZ::Interface<AZ::IConsole>::Get();
        if (console && console->HasCommand(name, AZ::ConsoleFunctorFlags::Null))
        {
            AZ_Warning("C#", false, "The console command '%s' is taken, so the C# one was not added.", name);
            return false;
        }
        m_commands.push_back(AZStd::make_unique<Command>(name, help));
        return true;
    }

    void CryServices::OnCrySystemInitialized(ISystem& system, const SSystemInitParams&)
    {
        m_system = &system;
    }

    void CryServices::OnCrySystemShutdown(ISystem&)
    {
        m_system = nullptr;
    }

    void CryServices::Log(OcbLogLevel level, const char* message) const
    {
        if (ILog* log = m_system ? m_system->GetILog() : nullptr)
        {
            const auto type = level == OCB_LOG_ERROR ? IMiniLog::eError : level == OCB_LOG_WARNING ? IMiniLog::eWarning : IMiniLog::eAlways;
            log->LogWithType(type, "[C#] %s", message);
            return;
        }
        AZ_Error("C#", level != OCB_LOG_ERROR, "%s", message);
        AZ_Warning("C#", level != OCB_LOG_WARNING, "%s", message);
        if (level == OCB_LOG_INFO)
        {
            AZ_Printf("C#", "%s\n", message);
        }
    }

    bool CryServices::Execute(const char* command) const
    {
        // Commands registered with AzCore come first: they report whether they ran.
        if (auto* console = AZ::Interface<AZ::IConsole>::Get(); console && console->PerformCommand(command).IsSuccess())
        {
            return true;
        }
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            console->ExecuteString(command);
            return true;
        }
        return false;
    }

    AZStd::optional<AZStd::string> CryServices::GetVariable(const char* name) const
    {
        if (::IConsole* console = m_system ? m_system->GetIConsole() : nullptr)
        {
            if (ICVar* variable = console->GetCVar(name))
            {
                return AZStd::string(variable->GetString());
            }
        }
        if (auto* console = AZ::Interface<AZ::IConsole>::Get())
        {
            AZ::CVarFixedString value;
            if (console->GetCvarValue(name, value) == AZ::GetValueResult::Success)
            {
                return AZStd::string(value.c_str(), value.size());
            }
        }
        return AZStd::nullopt;
    }
} // namespace OpenCryBridge
