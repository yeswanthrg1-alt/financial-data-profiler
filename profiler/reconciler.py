from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class ReconciliationResult:
    source_count: int
    target_count: int
    matched: int
    unmatched_source: int
    unmatched_target: int
    column_discrepancies: List[Dict[str, Any]] = field(default_factory=list)
    is_reconciled: bool = False

    @property
    def match_rate(self) -> float:
        return self.matched / self.source_count if self.source_count else 0.0


def reconcile_dataframes(source, target, key_column: str, value_columns: List[str] = None, tolerance: float = 0.01) -> ReconciliationResult:
    """Reconcile two dataframes on a key column."""
    try:
        import pandas as pd
    except ImportError:
        raise RuntimeError("pandas is required")

    source_keys = set(source[key_column].dropna().astype(str))
    target_keys = set(target[key_column].dropna().astype(str))

    matched_keys = source_keys & target_keys
    unmatched_source = source_keys - target_keys
    unmatched_target = target_keys - source_keys

    result = ReconciliationResult(
        source_count=len(source),
        target_count=len(target),
        matched=len(matched_keys),
        unmatched_source=len(unmatched_source),
        unmatched_target=len(unmatched_target),
    )

    if value_columns:
        src_indexed = source.set_index(key_column)
        tgt_indexed = target.set_index(key_column)
        common_keys = list(matched_keys)[:1000]

        for col in value_columns:
            if col not in src_indexed.columns or col not in tgt_indexed.columns:
                continue
            discrepancies = []
            for k in common_keys:
                try:
                    sv = src_indexed.loc[k, col]
                    tv = tgt_indexed.loc[k, col]
                    if pd.isna(sv) and pd.isna(tv):
                        continue
                    if pd.api.types.is_numeric_dtype(type(sv)):
                        if abs(float(sv) - float(tv)) > tolerance:
                            discrepancies.append({"key": k, "source": sv, "target": tv})
                    elif str(sv) != str(tv):
                        discrepancies.append({"key": k, "source": sv, "target": tv})
                except Exception:
                    continue

            if discrepancies:
                result.column_discrepancies.append({
                    "column": col,
                    "discrepancy_count": len(discrepancies),
                    "sample": discrepancies[:5],
                })

    result.is_reconciled = (
        len(unmatched_source) == 0 and
        len(unmatched_target) == 0 and
        len(result.column_discrepancies) == 0
    )

    return result


def format_reconciliation_report(result: ReconciliationResult) -> str:
    status = "✅ RECONCILED" if result.is_reconciled else "❌ DISCREPANCIES FOUND"
    lines = [
        f"# Reconciliation Report — {status}\n",
        "| Metric | Value |", "|---|---|",
        f"| Source rows | {result.source_count:,} |",
        f"| Target rows | {result.target_count:,} |",
        f"| Matched keys | {result.matched:,} |",
        f"| Match rate | {result.match_rate:.2%} |",
        f"| Unmatched in source | {result.unmatched_source:,} |",
        f"| Unmatched in target | {result.unmatched_target:,} |",
        "",
    ]

    if result.column_discrepancies:
        lines += ["## Column Discrepancies", "| Column | Discrepancies |", "|---|---|"]
        for d in result.column_discrepancies:
            lines.append(f"| `{d['column']}` | {d['discrepancy_count']:,} rows differ |")
        lines.append("")

    return "\n".join(lines)
