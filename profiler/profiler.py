import json
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from pathlib import Path


@dataclass
class ColumnStats:
    name: str
    dtype: str
    count: int = 0
    null_count: int = 0
    unique_count: int = 0
    min_val: Any = None
    max_val: Any = None
    mean: Optional[float] = None
    std: Optional[float] = None
    p25: Optional[float] = None
    p50: Optional[float] = None
    p75: Optional[float] = None
    top_values: List[Any] = field(default_factory=list)
    anomalies: List[str] = field(default_factory=list)

    @property
    def null_rate(self) -> float:
        return self.null_count / self.count if self.count else 0.0

    @property
    def cardinality_rate(self) -> float:
        return self.unique_count / self.count if self.count else 0.0


@dataclass
class ProfileResult:
    source: str
    row_count: int
    column_count: int
    columns: List[ColumnStats]
    schema_hash: str = ""
    profiled_at: str = ""
    anomaly_count: int = 0


def profile_csv(path: str) -> ProfileResult:
    try:
        import pandas as pd
    except ImportError:
        raise RuntimeError("pandas is required: pip install pandas")

    df = pd.read_csv(path)
    return _profile_dataframe(df, source=path)


def profile_parquet(path: str) -> ProfileResult:
    try:
        import pandas as pd
    except ImportError:
        raise RuntimeError("pandas is required: pip install pandas")

    df = pd.read_parquet(path)
    return _profile_dataframe(df, source=path)


def profile_sql(query: str, connection_string: str) -> ProfileResult:
    try:
        import pandas as pd
        import sqlalchemy
    except ImportError:
        raise RuntimeError("pandas and sqlalchemy are required")

    engine = sqlalchemy.create_engine(connection_string)
    df = pd.read_sql(query, engine)
    return _profile_dataframe(df, source=query[:60])


def _profile_dataframe(df, source: str) -> ProfileResult:
    import pandas as pd
    import hashlib
    from datetime import datetime

    schema_hash = hashlib.md5(str(df.dtypes.to_dict()).encode()).hexdigest()[:8]
    columns = []
    total_anomalies = 0

    for col in df.columns:
        series = df[col]
        stats = ColumnStats(
            name=col,
            dtype=str(series.dtype),
            count=len(series),
            null_count=int(series.isna().sum()),
            unique_count=int(series.nunique()),
        )

        if pd.api.types.is_numeric_dtype(series):
            non_null = series.dropna()
            if len(non_null) > 0:
                stats.min_val = float(non_null.min())
                stats.max_val = float(non_null.max())
                stats.mean = float(non_null.mean())
                stats.std = float(non_null.std())
                stats.p25 = float(non_null.quantile(0.25))
                stats.p50 = float(non_null.quantile(0.50))
                stats.p75 = float(non_null.quantile(0.75))

                # IQR-based outlier detection
                iqr = stats.p75 - stats.p25
                lower = stats.p25 - 1.5 * iqr
                upper = stats.p75 + 1.5 * iqr
                outliers = non_null[(non_null < lower) | (non_null > upper)]
                if len(outliers) > 0:
                    pct = len(outliers) / len(non_null) * 100
                    stats.anomalies.append(f"{len(outliers)} outliers ({pct:.1f}%) outside [{lower:.2f}, {upper:.2f}]")

        else:
            value_counts = series.value_counts()
            stats.top_values = value_counts.head(5).index.tolist()
            stats.min_val = str(value_counts.index[-1]) if len(value_counts) else None
            stats.max_val = str(value_counts.index[0]) if len(value_counts) else None

        # Common anomaly checks
        if stats.null_rate > 0.2:
            stats.anomalies.append(f"High null rate: {stats.null_rate:.0%}")
        if stats.cardinality_rate == 1.0 and stats.count > 100:
            stats.anomalies.append("All values unique — possible ID column")
        if stats.cardinality_rate < 0.01 and stats.count > 1000:
            stats.anomalies.append("Very low cardinality — possible flag/enum")

        total_anomalies += len(stats.anomalies)
        columns.append(stats)

    return ProfileResult(
        source=source,
        row_count=len(df),
        column_count=len(df.columns),
        columns=columns,
        schema_hash=schema_hash,
        profiled_at=datetime.utcnow().isoformat(),
        anomaly_count=total_anomalies,
    )
