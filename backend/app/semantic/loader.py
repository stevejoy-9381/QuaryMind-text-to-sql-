"""Semantic layer loader validating metrics and schema glossary using Pydantic."""

import os
from typing import Any
import yaml
from pydantic import BaseModel, Field, field_validator


class MetricModel(BaseModel):
    """Specification for a business semantic metric mapped to SQL expressions."""

    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    sql_expression: str = Field(..., min_length=1)
    required_joins: list[str] = Field(default_factory=list)
    default_filters: list[str] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)

    @field_validator("name", "description", "sql_expression")
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        """Validate that essential metric fields are non-empty strings."""
        if not v or not v.strip():
            raise ValueError("Metric string fields cannot be blank")
        return v.strip()


class MetricsConfig(BaseModel):
    """Container for the list of validated business metrics."""

    metrics: list[MetricModel]

    def get_metric(self, name: str) -> MetricModel | None:
        """Retrieve a metric by exact name or registered synonym."""
        name_lower = name.lower().strip()
        for m in self.metrics:
            if m.name.lower() == name_lower or name_lower in [s.lower() for s in m.synonyms]:
                return m
        return None


class ColumnGlossaryModel(BaseModel):
    """Metadata specification for an individual table column."""

    description: str = Field(..., min_length=1)
    sample_values: list[Any] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)

    # WHY: Prompt specifically mandates failing loudly on any missing or blank column description
    @field_validator("description")
    @classmethod
    def validate_description(cls, v: str) -> str:
        """Fail loudly if column description is missing or whitespace only."""
        if not v or not v.strip():
            raise ValueError("Column description is mandatory and cannot be blank")
        return v.strip()


class TableGlossaryModel(BaseModel):
    """Metadata and column mapping for a database table."""

    description: str = Field(..., min_length=1)
    columns: dict[str, ColumnGlossaryModel]


class GlossaryConfig(BaseModel):
    """Container mapping table names to their table glossary definitions."""

    tables: dict[str, TableGlossaryModel]

    def get_column(self, table_name: str, column_name: str) -> ColumnGlossaryModel | None:
        """Retrieve metadata for a specific column in a table."""
        tbl = self.tables.get(table_name)
        if not tbl:
            return None
        return tbl.columns.get(column_name)


def get_default_paths() -> tuple[str, str]:
    """Return default filesystem paths for metrics.yaml and glossary.yaml."""
    base_dir = os.path.dirname(__file__)
    metrics_path = os.path.join(base_dir, "metrics.yaml")
    glossary_path = os.path.join(base_dir, "glossary.yaml")
    return metrics_path, glossary_path


def load_metrics(file_path: str | None = None) -> MetricsConfig:
    """Load and validate metrics configuration from YAML file using Pydantic."""
    if file_path is None:
        file_path, _ = get_default_paths()

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Metrics file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict) or "metrics" not in data:
        raise ValueError(f"Invalid metrics file format in {file_path}")

    return MetricsConfig.model_validate(data)


def load_glossary(file_path: str | None = None) -> GlossaryConfig:
    """Load and validate schema glossary from YAML file, failing loudly on missing descriptions."""
    if file_path is None:
        _, file_path = get_default_paths()

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Glossary file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict) or "tables" not in data:
        raise ValueError(f"Invalid glossary file format in {file_path}")

    # WHY: Model validation enforces that every column in every table has a valid description
    return GlossaryConfig.model_validate(data)


def load_semantic_layer() -> tuple[MetricsConfig, GlossaryConfig]:
    """Load both metrics and glossary configurations simultaneously."""
    return load_metrics(), load_glossary()
