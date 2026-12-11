# SovereignRisk AI Use Case Dossier

This folder captures five advanced real-world use cases aligned with the current SovereignRisk AI product direction.

Each use case document includes:
- Summary and debt relevance
- Beneficiaries
- Why the use case matters
- Core issue being solved
- How the product simplifies the issue
- Detailed workflow and key capabilities
- Services to provide to users
- Technical stack and intended libraries
- Data and integration requirements
- Risks, controls, and phased delivery

## Use case documents

1. [Use case 1: Sovereign early-warning and policy shock simulator](use-case-1.md)
   - [Phase 1 local implementation and country research](use-case-1-phase-1.md)
   - [Runnable local simulator and text-model experiment](use-case-1-local-demo.md)
2. [Use case 2: Debt vulnerability triage system](use-case-2.md)
3. [Use case 3: Evidence-grounded risk briefing generator](use-case-3.md)
4. [Use case 4: Cross-country contagion and spillover monitor](use-case-4.md)
5. [Use case 5: Portfolio-level sovereign risk management](use-case-5.md)

## Selected three-agent learning feature

- [RFP Response Assistant](rfp-response-assistant.md): selected on December 1,
  2026. One workspace combines PDF analysis, evidence-backed RAG chat, and proposal
  document generation. Scope and acceptance criteria are documented; implementation
  has not started. This is separate from the five sovereign-risk use cases above.

## Azure services architecture document

- [Azure services and Foundry integration plan](azure-services-and-foundry-integration.md)

## Notes

- This dossier is design and implementation guidance, not authorization to deploy Azure resources.
- It aligns with current repository decisions: App Service is active, World Bank live reads are active for dashboard data, production default-risk serving remains unavailable, and RAG remains a planned capability.
