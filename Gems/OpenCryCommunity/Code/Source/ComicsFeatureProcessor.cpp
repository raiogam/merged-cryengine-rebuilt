// SPDX-License-Identifier: Apache-2.0 OR MIT
#include "ComicsFeatureProcessor.h"
#include "ComicsPass.h"

#include <Atom/RPI.Public/Pass/PassSystemInterface.h>
#include <Atom/RPI.Public/RenderPipeline.h>
#include <Atom/RPI.Public/Scene.h>
#include <AzCore/Serialization/SerializeContext.h>

namespace OpenCryCommunity
{
    static const char* const ParentPass = "OpenCryComicsPass";

    void ComicsFeatureProcessor::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<ComicsFeatureProcessor, FeatureProcessor>()->Version(0);
        }
    }

    void ComicsFeatureProcessor::AddRenderPasses(AZ::RPI::RenderPipeline* pipeline)
    {
        using namespace AZ::RPI;
        const AZ::Name postProcess("PostProcessPass");
        const AZ::Name depth("DepthPrePass");
        if (pipeline->GetViewType() != ViewType::Default || pipeline->FindFirstPass(AZ::Name(ParentPass)) ||
            !pipeline->FindFirstPass(postProcess) || !pipeline->FindFirstPass(depth))
        {
            return;
        }

        PassRequest request;
        request.m_passName = AZ::Name(ParentPass);
        request.m_templateName = AZ::Name("OpenCryComicsParentTemplate");
        request.m_passEnabled = ComicsPass::IsWanted();
        request.AddInputConnection(PassConnection{ AZ::Name("InputOutput"), PassAttachmentRef{ postProcess, AZ::Name("Output") } });
        request.AddInputConnection(PassConnection{ AZ::Name("Depth"), PassAttachmentRef{ depth, AZ::Name("Depth") } });
        if (auto pass = PassSystemInterface::Get()->CreatePassFromRequest(&request))
        {
            pipeline->AddPassAfter(pass, postProcess);
        }
    }

    void ComicsFeatureProcessor::Simulate(const SimulatePacket&)
    {
        for (const auto& pipeline : GetParentScene()->GetRenderPipelines())
        {
            if (auto pass = pipeline->FindFirstPass(AZ::Name(ParentPass)))
            {
                pass->SetEnabled(ComicsPass::IsWanted());
            }
        }
    }
} // namespace OpenCryCommunity
