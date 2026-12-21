"""Central Orchestrator coordinating all four specialist agents."""

from typing import Optional

from energenie.agents.carbon_impact import CarbonImpactAgent
from energenie.agents.finance_roi import FinanceROIAgent
from energenie.agents.solar_sizing import SolarSizingAgent
from energenie.agents.usage_analyzer import UsageAnalyzerAgent
from energenie.config import get_logger
from energenie.models.bill import BillData, FacilityProfile
from energenie.models.calculations import (
    CarbonConfig,
    FinanceConfig,
    SolarSizingConfig,
    VerifiedPolicySubsidy,
)
from energenie.models.recommendation import (
    AgentStatus,
    ConsolidatedAdvisoryResult,
    FieldProvenance,
    SpecialistAgentOutput,
)

logger = get_logger("orchestrator")


class EnergyOrchestrator:
    """Coordinates Usage Analyzer, Solar Sizing, Finance & ROI, and Carbon Impact agents."""

    def __init__(
        self,
        usage_agent: Optional[UsageAnalyzerAgent] = None,
        solar_agent: Optional[SolarSizingAgent] = None,
        finance_agent: Optional[FinanceROIAgent] = None,
        carbon_agent: Optional[CarbonImpactAgent] = None,
    ) -> None:
        self.usage_agent = usage_agent or UsageAnalyzerAgent()
        self.solar_agent = solar_agent or SolarSizingAgent()
        self.finance_agent = finance_agent or FinanceROIAgent()
        self.carbon_agent = carbon_agent or CarbonImpactAgent()

    def run(
        self,
        bill: BillData,
        facility: Optional[FacilityProfile] = None,
        solar_config: Optional[SolarSizingConfig] = None,
        finance_config: Optional[FinanceConfig] = None,
        carbon_config: Optional[CarbonConfig] = None,
        verified_subsidy: Optional[VerifiedPolicySubsidy] = None,
        missing_bill_fields: Optional[list[str]] = None,
    ) -> ConsolidatedAdvisoryResult:
        """Execute all four specialist agents and consolidate outputs with failure isolation."""
        outputs: dict[str, SpecialistAgentOutput] = {}
        failed_agents: list[str] = []
        all_assumptions: list[str] = []

        usage_result = None
        try:
            usage_result, usage_out = self.usage_agent.run(bill)
            outputs[self.usage_agent.name] = usage_out
            all_assumptions.extend(usage_out.assumptions)
        except Exception as exc:
            logger.exception("Usage Analyzer agent failed")
            failed_agents.append(self.usage_agent.name)
            outputs[self.usage_agent.name] = SpecialistAgentOutput(
                agent_name=self.usage_agent.name,
                status=AgentStatus.FAILED,
                summary="Usage analysis failed.",
                error=str(exc),
            )

        solar_result = None
        if usage_result is not None:
            try:
                solar_result, solar_out = self.solar_agent.run(
                    usage=usage_result,
                    facility=facility,
                    config=solar_config,
                )
                outputs[self.solar_agent.name] = solar_out
                all_assumptions.extend(solar_out.assumptions)
            except Exception as exc:
                logger.exception("Solar Sizing agent failed")
                failed_agents.append(self.solar_agent.name)
                outputs[self.solar_agent.name] = SpecialistAgentOutput(
                    agent_name=self.solar_agent.name,
                    status=AgentStatus.FAILED,
                    summary="Solar sizing failed.",
                    error=str(exc),
                )
        else:
            failed_agents.append(self.solar_agent.name)
            outputs[self.solar_agent.name] = SpecialistAgentOutput(
                agent_name=self.solar_agent.name,
                status=AgentStatus.FAILED,
                summary="Skipped because Usage Analyzer failed.",
                error="Dependency Usage Analyzer failed.",
            )

        if solar_result is not None:
            try:
                _, finance_out = self.finance_agent.run(
                    bill=bill,
                    solar=solar_result,
                    config=finance_config,
                    verified_subsidy=verified_subsidy,
                )
                outputs[self.finance_agent.name] = finance_out
                all_assumptions.extend(finance_out.assumptions)
            except Exception as exc:
                logger.exception("Finance & ROI agent failed")
                failed_agents.append(self.finance_agent.name)
                outputs[self.finance_agent.name] = SpecialistAgentOutput(
                    agent_name=self.finance_agent.name,
                    status=AgentStatus.FAILED,
                    summary="Finance & ROI analysis failed.",
                    error=str(exc),
                )
        else:
            failed_agents.append(self.finance_agent.name)
            outputs[self.finance_agent.name] = SpecialistAgentOutput(
                agent_name=self.finance_agent.name,
                status=AgentStatus.FAILED,
                summary="Skipped because Solar Sizing failed.",
                error="Dependency Solar Sizing failed.",
            )

        if usage_result is not None and solar_result is not None:
            try:
                _, carbon_out = self.carbon_agent.run(
                    usage=usage_result,
                    solar=solar_result,
                    config=carbon_config,
                )
                outputs[self.carbon_agent.name] = carbon_out
                all_assumptions.extend(carbon_out.assumptions)
            except Exception as exc:
                logger.exception("Carbon Impact agent failed")
                failed_agents.append(self.carbon_agent.name)
                outputs[self.carbon_agent.name] = SpecialistAgentOutput(
                    agent_name=self.carbon_agent.name,
                    status=AgentStatus.FAILED,
                    summary="Carbon impact analysis failed.",
                    error=str(exc),
                )
        else:
            failed_agents.append(self.carbon_agent.name)
            outputs[self.carbon_agent.name] = SpecialistAgentOutput(
                agent_name=self.carbon_agent.name,
                status=AgentStatus.FAILED,
                summary="Skipped because Usage/Solar dependency failed.",
                error="Dependency Usage Analyzer or Solar Sizing failed.",
            )

        provenance: dict[str, FieldProvenance] = {
            "units_kwh": FieldProvenance.USER_CONFIRMED,
            "bill_amount_inr": FieldProvenance.USER_CONFIRMED,
            "power_factor": FieldProvenance.USER_CONFIRMED if bill.power_factor is not None else FieldProvenance.MISSING,
            "available_rooftop_sqm": (
                FieldProvenance.FACILITY_VERIFIED
                if facility and facility.available_rooftop_sqm is not None
                else FieldProvenance.MISSING
            ),
            "billing_days": FieldProvenance.USER_CONFIRMED if bill.billing_days != 30 else FieldProvenance.ASSUMED,
        }

        return ConsolidatedAdvisoryResult(
            bill=bill,
            missing_bill_fields=missing_bill_fields or [],
            provenance=provenance,
            agent_outputs=outputs,
            failed_agents=failed_agents,
            all_assumptions=all_assumptions,
        )
