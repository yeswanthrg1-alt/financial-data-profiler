from typing import List, Dict, Tuple
from dataclasses import dataclass
from .profiler import ProfileResult, ColumnStats


@dataclass
class DriftReport:
    added_columns: List[str]
    removed_columns: List[str]
    type_changes: List[Tuple[str, str, str]]
    null_rate_changes: List[Tuple[str, float, float]]
    distribution_shifts: List[Tuple[str, str]]
    schema_changed: bool

    @property
    def has_drift(self) -> bool:
        return bool(self.added_columns or self.removed_columns or self.type_changes or
                    self.null_rate_changes or self.distribution_shifts)


def detect_drift(baseline: ProfileResult, current: ProfileResult, null_rate_threshold: float = 0.05) -> DriftReport:
    baseline_cols = {c.name: c for c in baseline.columns}
    current_cols = {c.name: c for c in current.columns}

    added = [c for c in current_cols if c not in baseline_cols]
    removed = [c for c in baseline_cols if c not in current_cols]
    type_changes = []
    null_changes = []
    dist_shifts = []

    for name in set(baseline_cols) & set(current_cols):
        b = baseline_cols[name]
        c = current_cols[name]

        if b.dtype != c.dtype:
            type_changes.append((name, b.dtype, c.dtype))

        null_delta = abs(c.null_rate - b.null_rate)
        if null_delta > null_rate_threshold:
            null_changes.append((name, b.null_rate, c.null_rate))

        if b.mean is not None and c.mean is not None and b.std and b.std > 0:
            z_score = abs(c.mean - b.mean) / b.std
            if z_score > 3:
                dist_shifts.append((name, f"Mean shifted by {z_score:.1f} std-devs ({b.mean:.2f} → {c.mean:.2f})"))

    return DriftReport(
        added_columns=added,
        removed_columns=removed,
        type_changes=type_changes,
        null_rate_changes=null_changes,
        distribution_shifts=dist_shifts,
        schema_changed=baseline.schema_hash != current.schema_hash,
    )


def format_drift_report(drift: DriftReport, baseline_source: str, current_source: str) -> str:
    lines = [
        "# Schema Drift Report",
        f"**Baseline:** `{baseline_source}`  →  **Current:** `{current_source}`\n",
        f"**Drift Detected:** {'🔴 YES' if drift.has_drift else '🟢 NO'}  |  "
        f"**Schema Changed:** {'Yes' if drift.schema_changed else 'No'}\n",
    ]

    if drift.added_columns:
        lines += ["## ➕ Added Columns", "| Column |", "|---|"]
        for c in drift.added_columns:
            lines.append(f"| `{c}` |")
        lines.append("")

    if drift.removed_columns:
        lines += ["## ➖ Removed Columns", "| Column |", "|---|"]
        for c in drift.removed_columns:
            lines.append(f"| `{c}` |")
        lines.append("")

    if drift.type_changes:
        lines += ["## 🔄 Type Changes", "| Column | Before | After |", "|---|---|---|"]
        for name, before, after in drift.type_changes:
            lines.append(f"| `{name}` | `{before}` | `{after}` |")
        lines.append("")

    if drift.null_rate_changes:
        lines += ["## ⚠️ Null Rate Changes", "| Column | Before | After | Delta |", "|---|---|---|---|"]
        for name, before, after in drift.null_rate_changes:
            delta = after - before
            sign = "+" if delta > 0 else ""
            lines.append(f"| `{name}` | {before:.1%} | {after:.1%} | {sign}{delta:.1%} |")
        lines.append("")

    if drift.distribution_shifts:
        lines += ["## 📊 Distribution Shifts", "| Column | Change |", "|---|---|"]
        for name, msg in drift.distribution_shifts:
            lines.append(f"| `{name}` | {msg} |")
        lines.append("")

    if not drift.has_drift:
        lines.append("✅ No significant drift detected between baseline and current dataset.")

    return "\n".join(lines)
