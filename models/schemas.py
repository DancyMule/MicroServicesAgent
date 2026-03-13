from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ModuleInfo(BaseModel):
    name: str
    description: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Billing",
                "description": "Handles invoice generation, payments, and refunds.",
            }
        }
    )


class Constraints(BaseModel):
    MaxLatencyMs: int
    ConsistencyRequirement: str
    TeamSize: int
    MaxTeamPerService: int

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "MaxLatencyMs": 500,
                "ConsistencyRequirement": "eventual",
                "TeamSize": 16,
                "MaxTeamPerService": 6,
            }
        }
    )


class MonolithDescription(BaseModel):
    system_name: str
    description: str
    modules: list[ModuleInfo]
    shared_database: bool
    known_issues: list[str]
    constraints: Constraints

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "system_name": "RetailSuite",
                "description": "Legacy retail monolith covering catalog, orders, billing, and support.",
                "modules": [
                    {
                        "name": "Catalog",
                        "description": "Manages products, categories, and pricing.",
                    },
                    {
                        "name": "Orders",
                        "description": "Processes carts, checkouts, and order tracking.",
                    },
                ],
                "shared_database": True,
                "known_issues": [
                    "Slow releases caused by tightly coupled modules.",
                    "Order processing degrades during billing batch jobs.",
                ],
                "constraints": {
                    "MaxLatencyMs": 500,
                    "ConsistencyRequirement": "eventual",
                    "TeamSize": 16,
                    "MaxTeamPerService": 6,
                },
            }
        }
    )


class FunctionalDomain(BaseModel):
    name: str
    description: str
    key_entities: list[str]

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Order Management",
                "description": "Owns cart checkout, order lifecycle, and fulfillment orchestration.",
                "key_entities": ["Order", "OrderItem", "Shipment"],
            }
        }
    )


class SharedDatabaseRisk(BaseModel):
    tables: list[str]
    used_by_domains: list[str]
    risk_level: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tables": ["orders", "order_items", "payments"],
                "used_by_domains": ["Order Management", "Billing"],
                "risk_level": "high",
            }
        }
    )


class CouplingRelation(BaseModel):
    from_domain: str
    to_domain: str
    type: str
    strength: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "from_domain": "Order Management",
                "to_domain": "Billing",
                "type": "database",
                "strength": "strong",
            }
        }
    )


class RiskArea(BaseModel):
    area: str
    description: str
    severity: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "area": "Shared customer table",
                "description": "Catalog, orders, and support all mutate the same customer records.",
                "severity": "high",
            }
        }
    )


class DiagnosticReport(BaseModel):
    functional_domains: list[FunctionalDomain]
    shared_databases: list[SharedDatabaseRisk]
    coupling_map: list[CouplingRelation]
    cross_cutting_concerns: list[str]
    risk_areas: list[RiskArea]
    decomposition_difficulty: str
    difficulty_reasoning: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "functional_domains": [
                    {
                        "name": "Catalog",
                        "description": "Maintains product and pricing data.",
                        "key_entities": ["Product", "Category", "PriceRule"],
                    },
                    {
                        "name": "Order Management",
                        "description": "Executes checkout and order orchestration.",
                        "key_entities": ["Order", "Cart", "Shipment"],
                    },
                ],
                "shared_databases": [
                    {
                        "tables": ["customers", "orders", "payments"],
                        "used_by_domains": ["Order Management", "Billing", "Support"],
                        "risk_level": "high",
                    }
                ],
                "coupling_map": [
                    {
                        "from_domain": "Order Management",
                        "to_domain": "Billing",
                        "type": "synchronous API",
                        "strength": "medium",
                    }
                ],
                "cross_cutting_concerns": ["Authentication", "Audit logging", "Notifications"],
                "risk_areas": [
                    {
                        "area": "Customer identity",
                        "description": "Several modules update customer state directly in the same schema.",
                        "severity": "high",
                    }
                ],
                "decomposition_difficulty": "high",
                "difficulty_reasoning": "Heavy shared data access and multiple synchronous chains raise migration complexity.",
            }
        }
    )


class ServiceDefinition(BaseModel):
    name: str
    responsibilities: list[str]
    data_store: str
    api_type: str
    estimated_team_size: int

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "orders-service",
                "responsibilities": [
                    "Own order lifecycle",
                    "Coordinate fulfillment status updates",
                ],
                "data_store": "PostgreSQL schema dedicated to orders",
                "api_type": "REST",
                "estimated_team_size": 5,
            }
        }
    )


class ServiceInteraction(BaseModel):
    from_: str = Field(alias="from", serialization_alias="from")
    to: str
    method: str
    purpose: str

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "from": "orders-service",
                "to": "billing-service",
                "method": "async event",
                "purpose": "Publish payment requested events after checkout.",
            }
        },
    )


class CandidateArchitecture(BaseModel):
    strategy_used: str
    services: list[ServiceDefinition]
    service_interactions: list[ServiceInteraction]
    shared_resources: list[str]
    rationale: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "strategy_used": "domain-driven decomposition with strangler pattern",
                "services": [
                    {
                        "name": "catalog-service",
                        "responsibilities": ["Manage products", "Expose catalog search data"],
                        "data_store": "PostgreSQL catalog database",
                        "api_type": "REST",
                        "estimated_team_size": 4,
                    },
                    {
                        "name": "orders-service",
                        "responsibilities": ["Own order lifecycle", "Publish fulfillment events"],
                        "data_store": "PostgreSQL orders database",
                        "api_type": "REST + Events",
                        "estimated_team_size": 5,
                    },
                ],
                "service_interactions": [
                    {
                        "from": "orders-service",
                        "to": "billing-service",
                        "method": "async event",
                        "purpose": "Trigger payment authorization after order creation.",
                    }
                ],
                "shared_resources": ["Central identity provider", "Event bus"],
                "rationale": "The split maximizes domain cohesion while isolating the highest change-rate capabilities first.",
            }
        }
    )


class ScoreDetail(BaseModel):
    score: float
    reasoning: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "score": 8.4,
                "reasoning": "Most responsibilities stay within bounded contexts with only a few integration seams.",
            }
        }
    )


class EvaluationScores(BaseModel):
    domain_cohesion: ScoreDetail
    data_independence: ScoreDetail
    coupling: ScoreDetail
    operational_feasibility: ScoreDetail
    migration_safety: ScoreDetail

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "domain_cohesion": {
                    "score": 8.6,
                    "reasoning": "Services align closely with business capabilities.",
                },
                "data_independence": {
                    "score": 7.8,
                    "reasoning": "Most services own separate data stores, but reporting still shares reads.",
                },
                "coupling": {
                    "score": 7.2,
                    "reasoning": "Some synchronous interactions remain during the transition period.",
                },
                "operational_feasibility": {
                    "score": 8.0,
                    "reasoning": "Team size and service count are operationally manageable.",
                },
                "migration_safety": {
                    "score": 7.5,
                    "reasoning": "The migration is incremental, though customer data separation remains risky.",
                },
            }
        }
    )


class EvaluationResult(BaseModel):
    hard_constraint_violations: list[str]
    passes_hard_constraints: bool
    scores: EvaluationScores
    overall_score: float
    recommendation: Literal["ACCEPT", "REVISE", "REJECT"]
    improvement_suggestions: list[str]

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "hard_constraint_violations": [],
                "passes_hard_constraints": True,
                "scores": {
                    "domain_cohesion": {
                        "score": 8.6,
                        "reasoning": "Service boundaries mostly align with bounded contexts.",
                    },
                    "data_independence": {
                        "score": 7.8,
                        "reasoning": "Only analytics workloads still rely on replicated shared data.",
                    },
                    "coupling": {
                        "score": 7.2,
                        "reasoning": "A few synchronous request chains remain acceptable for now.",
                    },
                    "operational_feasibility": {
                        "score": 8.0,
                        "reasoning": "The proposed service count matches available teams.",
                    },
                    "migration_safety": {
                        "score": 7.5,
                        "reasoning": "The rollout is phased and supports rollback at key seams.",
                    },
                },
                "overall_score": 7.82,
                "recommendation": "ACCEPT",
                "improvement_suggestions": [
                    "Introduce an anti-corruption layer around customer data early.",
                    "Replace temporary synchronous billing calls with events before phase 3.",
                ],
            }
        }
    )


class MigrationPhase(BaseModel):
    phase_number: int
    name: str
    description: str
    services_affected: list[str]
    prerequisites: list[str]
    estimated_weeks: int
    risks: list[str]
    rollback_strategy: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "phase_number": 1,
                "name": "Extract catalog",
                "description": "Move product read and write flows behind a dedicated catalog service.",
                "services_affected": ["catalog-service"],
                "prerequisites": ["Establish API gateway", "Set up catalog database replication"],
                "estimated_weeks": 4,
                "risks": ["Search index lag", "Read path inconsistency during cutover"],
                "rollback_strategy": "Route traffic back to monolith catalog controllers and disable replication writes.",
            }
        }
    )


class MigrationPlan(BaseModel):
    phases: list[MigrationPhase]
    communication_patterns: list[str]
    total_estimated_weeks: int
    critical_path: list[str]
    key_risks: list[str]

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "phases": [
                    {
                        "phase_number": 1,
                        "name": "Extract catalog",
                        "description": "Separate catalog capabilities behind a dedicated service.",
                        "services_affected": ["catalog-service"],
                        "prerequisites": ["API gateway ready", "Catalog data sync established"],
                        "estimated_weeks": 4,
                        "risks": ["Stale cache reads"],
                        "rollback_strategy": "Switch read traffic back to the monolith and freeze sync jobs.",
                    },
                    {
                        "phase_number": 2,
                        "name": "Extract orders",
                        "description": "Move order creation and lifecycle management into orders-service.",
                        "services_affected": ["orders-service", "billing-service"],
                        "prerequisites": ["Catalog extraction complete", "Event bus in place"],
                        "estimated_weeks": 6,
                        "risks": ["Distributed transaction edge cases"],
                        "rollback_strategy": "Pause async consumers and restore order writes to the monolith.",
                    },
                ],
                "communication_patterns": ["REST for query operations", "Async events for cross-service workflows"],
                "total_estimated_weeks": 10,
                "critical_path": ["API gateway", "Event bus", "Customer data ownership split"],
                "key_risks": [
                    "Customer master data remains shared for too long.",
                    "Operational maturity may lag behind service growth.",
                ],
            }
        }
    )
