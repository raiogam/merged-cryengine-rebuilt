// SPDX-License-Identifier: Apache-2.0 OR MIT
// Themes for the Editor of O3DE: the pane Tools > Editor Themes, and "ed_theme <name>" in the console.
// A theme lasts until the Editor closes. Any other .qss file in Editor/Themes shows up too.
#include "ThemeText.h"

#include <AzCore/Console/IConsole.h>
#include <AzCore/IO/FileIO.h>
#include <AzCore/Module/Module.h>
#include <AzToolsFramework/API/ToolsApplicationAPI.h>
#include <AzToolsFramework/API/ViewPaneOptions.h>

#include <QApplication>
#include <QColor>
#include <QDir>
#include <QFile>
#include <QListWidget>
#include <QTimer>

namespace OpenCryCommunity
{
    static QDir ThemeFolder()
    {
        const auto folder = AZ::IO::FileIOBase::GetInstance()->ResolvePath(AZ::IO::PathView("@gemroot:OpenCryCommunity@/Editor/Themes"));
        return QDir(folder ? QString::fromUtf8(folder->c_str()) : QString());
    }

    static QStringList ThemeNames()
    {
        return ThemeFolder().entryList({ "*.qss" }, QDir::Files, QDir::Name).replaceInStrings(".qss", "");
    }

    static QString Fit(const QByteArray& theme)
    {
        const auto isFile = [](const char* path) { return QFile::exists(QString::fromUtf8(path)); };
        const auto isDark = [](const char* text)
        {
            const QColor color(QString::fromUtf8(text).trimmed());
            return color.isValid() && color.lightness() < 128;
        };
        char* fitted = FitTheme(theme.constData(), isFile, isDark);
        const QString result = QString::fromUtf8(fitted);
        free(fitted);
        return result;
    }

    // Without a name, this brings back the look of O3DE.
    static void ShowTheme(const QString& name)
    {
        static const QString original = qApp->styleSheet();
        QFile file(ThemeFolder().filePath(name + ".qss"));
        if (!name.isEmpty() && !file.open(QFile::ReadOnly | QFile::Text))
        {
            const QString message = QString("No theme '%1'. There are: %2").arg(name, ThemeNames().join(", "));
            AZ_Warning("OpenCryCommunity", false, "%s", message.toUtf8().constData());
            return;
        }
        // The theme goes after O3DE's own style, so that what it does not mention keeps its look.
        qApp->setStyleSheet(name.isEmpty() ? original : original + "\n" + Fit(file.readAll()));
        // The cards in the Inspector do not notice by themselves that their rows now have another height.
        QTimer::singleShot(100, qApp, []
            {
                for (QWidget* widget : QApplication::allWidgets())
                {
                    widget->updateGeometry();
                }
            });
    }

    static void ThemeCommand(const AZ::ConsoleCommandContainer& arguments)
    {
        const AZStd::string name = arguments.empty() ? "" : arguments.front();
        // The console may call from any thread. Qt wants its own.
        QMetaObject::invokeMethod(qApp, [name = QString::fromUtf8(name.c_str())] { ShowTheme(name); });
    }
    AZ_CONSOLEFREEFUNC("ed_theme", ThemeCommand, AZ::ConsoleFunctorFlags::Null, "Shows a theme. Without a name, the look of O3DE.");

    class ThemeList : public QListWidget
    {
    public:
        explicit ThemeList(QWidget* parent)
            : QListWidget(parent)
        {
            addItem("O3DE");
            addItems(ThemeNames());
            connect(this, &QListWidget::currentRowChanged, this, [this](int row) { ShowTheme(row > 0 ? item(row)->text() : QString()); });
        }
    };

    class EditorModule
        : public AZ::Module
        , private AzToolsFramework::EditorEvents::Bus::Handler
    {
    public:
        AZ_RTTI(EditorModule, "{EE84DB31-8352-49C7-92AE-597A0736DC0F}", AZ::Module);
        AZ_CLASS_ALLOCATOR(EditorModule, AZ::SystemAllocator);

        EditorModule()
        {
            BusConnect();
        }

        ~EditorModule() override
        {
            BusDisconnect();
        }

    private:
        void NotifyRegisterViews() override
        {
            AzToolsFramework::ViewPaneOptions options;
            options.paneRect = QRect(100, 100, 300, 300);
            AzToolsFramework::RegisterViewPane<ThemeList>("Editor Themes", "Tools", options);
        }
    };
} // namespace OpenCryCommunity

AZ_DECLARE_MODULE_CLASS(Gem_OpenCryCommunity_Editor, OpenCryCommunity::EditorModule)
