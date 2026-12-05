
import json
import zstandard as zstd
import pandas as pd

from pathlib import Path


# ==========================================
# 1. PROJECT DIRECTORIES
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "data" / "original"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# 2. READ AND EXTRACT DATASET
# ==========================================

records = []

dataset_files = sorted(RAW_DIR.glob("*.jsonl.zst"))

if not dataset_files:
    raise FileNotFoundError(
        "No .jsonl.zst files found inside data/original"
    )

print("Starting dataset processing...")
print(f"Files found: {len(dataset_files)}")


for file_path in dataset_files:

    print(f"Reading: {file_path.name}")

    with open(file_path, "rb") as compressed_file:

        decompressor = zstd.ZstdDecompressor()

        with decompressor.stream_reader(compressed_file) as reader:

            import io

            text_reader = io.TextIOWrapper(
                reader,
                encoding="utf-8"
            )

            for line in text_reader:

                if not line.strip():
                    continue

                session = json.loads(line)

                session_id = session.get("session_id")
                day = session.get("day")
                week = session.get("week")

                requests = session.get("requests", [])

                for request in requests:

                    tokens = request.get(
                        "provider_tokens", {}
                    ) or {}

                    records.append({

                        "source_file": file_path.name,
                        "session_id": session_id,
                        "day": day,
                        "week": week,

                        "step": request.get("step"),
                        "turn_index": request.get("turn_index"),
                        "step_trigger": request.get("step_trigger"),

                        "start_ms": request.get("start_ms"),
                        "end_ms": request.get("end_ms"),
                        "ttft_ms": request.get("ttft_ms"),

                        "model": request.get("model"),
                        "provider": request.get("provider"),

                        "prompt_tokens": tokens.get("prompt"),
                        "completion_tokens": tokens.get("completion"),
                        "cached_tokens": tokens.get("cached"),

                        "finish_reason": request.get("finish_reason"),
                        "stream": request.get("stream")

                    })


# ==========================================
# 3. CREATE DATAFRAME
# ==========================================

df = pd.DataFrame(records)

if df.empty:
    raise ValueError("No request records were extracted.")

print("\nDataset extraction completed.")


# ==========================================
# 4. DATA CLEANING
# ==========================================

numeric_columns = [
    "start_ms",
    "end_ms",
    "ttft_ms",
    "prompt_tokens",
    "completion_tokens",
    "cached_tokens"
]

for column in numeric_columns:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )


# Calculate request duration in milliseconds

df["request_duration_ms"] = (
    df["end_ms"] - df["start_ms"]
)


# Save all extracted records

processed_path = PROCESSED_DIR / "processed_requests.csv"

df.to_csv(processed_path, index=False)


# ==========================================
# 5. PREPARE VALID ANALYSIS DATA
# ==========================================

analysis_df = df.dropna(
    subset=[
        "request_duration_ms",
        "ttft_ms",
        "model",
        "provider"
    ]
).copy()

analysis_df = analysis_df[
    (analysis_df["request_duration_ms"] >= 0) &
    (analysis_df["ttft_ms"] >= 0)
]


# ==========================================
# 6. STATISTICAL SUMMARY BY MODEL
# ==========================================

model_summary = analysis_df.groupby("model").agg(

    request_count=("model", "count"),

    average_duration_ms=(
        "request_duration_ms", "mean"
    ),

    median_duration_ms=(
        "request_duration_ms", "median"
    ),

    p95_duration_ms=(
        "request_duration_ms",
        lambda x: x.quantile(0.95)
    ),

    average_ttft_ms=("ttft_ms", "mean"),

    median_ttft_ms=("ttft_ms", "median"),

    p95_ttft_ms=(
        "ttft_ms",
        lambda x: x.quantile(0.95)
    )

).reset_index()


model_summary.to_csv(
    PROCESSED_DIR / "summary_by_model.csv",
    index=False
)


# ==========================================
# 7. STATISTICAL SUMMARY BY PROVIDER
# ==========================================

provider_summary = analysis_df.groupby("provider").agg(

    request_count=("provider", "count"),

    average_duration_ms=(
        "request_duration_ms", "mean"
    ),

    median_duration_ms=(
        "request_duration_ms", "median"
    ),

    p95_duration_ms=(
        "request_duration_ms",
        lambda x: x.quantile(0.95)
    ),

    average_ttft_ms=("ttft_ms", "mean"),

    median_ttft_ms=("ttft_ms", "median")

).reset_index()


provider_summary.to_csv(
    PROCESSED_DIR / "summary_by_provider.csv",
    index=False
)


# ==========================================
# 8. DISPLAY RESULTS
# ==========================================

print("\n====================================")
print("DATASET PROCESSING RESULTS")
print("====================================")

print(f"Total extracted requests: {len(df)}")

print(f"Valid analysis records: {len(analysis_df)}")

print(
    f"Excluded records: {len(df) - len(analysis_df)}"
)

print("\nSUMMARY BY MODEL:")

print(model_summary.to_string(index=False))

print("\nSUMMARY BY PROVIDER:")

print(provider_summary.to_string(index=False))


print("\n====================================")
print("OUTPUT FILES")
print("====================================")

print("processed_requests.csv")
print("summary_by_model.csv")
print("summary_by_provider.csv")

print("\nDataset processing completed successfully!")
