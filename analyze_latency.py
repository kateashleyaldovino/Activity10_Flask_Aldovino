
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path


# ==========================================
# 1. PROJECT DIRECTORIES
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR = BASE_DIR / "outputs" / "analysis"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# 2. LOAD PROCESSED DATASET
# ==========================================

file_path = PROCESSED_DIR / "processed_requests.csv"

df = pd.read_csv(file_path)

print("Loading processed dataset...")

required_columns = [
    "model",
    "provider",
    "request_duration_ms",
    "ttft_ms"
]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

df["request_duration_ms"] = pd.to_numeric(
    df["request_duration_ms"], errors="coerce"
)

df["ttft_ms"] = pd.to_numeric(
    df["ttft_ms"], errors="coerce"
)

df = df.dropna(
    subset=[
        "model",
        "request_duration_ms",
        "ttft_ms"
    ]
).copy()

df = df[
    (df["request_duration_ms"] >= 0) &
    (df["ttft_ms"] >= 0)
].copy()


# ==========================================
# 3. CALCULATE P95 THRESHOLDS
# ==========================================

model_thresholds = (
    df.groupby("model")["request_duration_ms"]
    .quantile(0.95)
    .to_dict()
)

df["model_p95_threshold_ms"] = (
    df["model"].map(model_thresholds)
)


# Identify unusually high request durations

df["is_latency_spike"] = (
    df["request_duration_ms"] >
    df["model_p95_threshold_ms"]
)


# Separate TTFT analysis

ttft_thresholds = (
    df.groupby("model")["ttft_ms"]
    .quantile(0.95)
    .to_dict()
)

df["model_ttft_p95_ms"] = (
    df["model"].map(ttft_thresholds)
)

df["is_ttft_spike"] = (
    df["ttft_ms"] > df["model_ttft_p95_ms"]
)


# ==========================================
# 4. SAVE LATENCY SPIKE RECORDS
# ==========================================

spikes = df[df["is_latency_spike"]].copy()

spikes = spikes.sort_values(
    "request_duration_ms",
    ascending=False
)

spikes.to_csv(
    OUTPUT_DIR / "latency_spikes.csv",
    index=False
)


# ==========================================
# 5. MODEL LATENCY ANALYSIS
# ==========================================

model_analysis = df.groupby("model").agg(

    total_requests=("model", "count"),

    average_latency_ms=(
        "request_duration_ms", "mean"
    ),

    median_latency_ms=(
        "request_duration_ms", "median"
    ),

    p95_latency_ms=(
        "request_duration_ms",
        lambda x: x.quantile(0.95)
    ),

    average_ttft_ms=("ttft_ms", "mean"),

    p95_ttft_ms=(
        "ttft_ms",
        lambda x: x.quantile(0.95)
    ),

    latency_spikes=("is_latency_spike", "sum"),

    ttft_spikes=("is_ttft_spike", "sum")

).reset_index()


model_analysis.to_csv(
    OUTPUT_DIR / "latency_analysis_by_model.csv",
    index=False
)


# ==========================================
# 6. VISUALIZATION 1: LATENCY DISTRIBUTION
# ==========================================

plt.figure(figsize=(10, 6))

plt.hist(
    df["request_duration_ms"],
    bins=30,
    edgecolor="black"
)

plt.title("LLM Request Latency Distribution")
plt.xlabel("Request Duration (ms)")
plt.ylabel("Number of Requests")

plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "latency_distribution.png",
    dpi=300
)

plt.close()


# ==========================================
# 7. VISUALIZATION 2: MODEL COMPARISON
# ==========================================

models = sorted(df["model"].unique())

latency_data = [
    df.loc[
        df["model"] == model,
        "request_duration_ms"
    ].values
    for model in models
]

plt.figure(figsize=(11, 6))

plt.boxplot(
    latency_data,
    tick_labels=models,
    showfliers=True
)

plt.title("Request Latency Comparison by Model")
plt.xlabel("Model")
plt.ylabel("Request Duration (ms)")

plt.xticks(rotation=20)

plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "model_latency_comparison.png",
    dpi=300
)

plt.close()


# ==========================================
# 8. VISUALIZATION 3: TTFT DISTRIBUTION
# ==========================================

plt.figure(figsize=(10, 6))

plt.hist(
    df["ttft_ms"],
    bins=30,
    edgecolor="black"
)

plt.title("Time to First Token Distribution")
plt.xlabel("TTFT (ms)")
plt.ylabel("Number of Requests")

plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "ttft_distribution.png",
    dpi=300
)

plt.close()


# ==========================================
# 9. DISPLAY RESEARCH RESULTS
# ==========================================

print("\n====================================")
print("LATENCY SPIKE ANALYSIS")
print("====================================")

print(f"Total valid requests: {len(df)}")

print(f"Detected latency spikes: {len(spikes)}")

print(
    f"Latency spike percentage: "
    f"{len(spikes) / len(df) * 100:.2f}%"
)

print("\nMODEL LATENCY ANALYSIS:")

print(model_analysis.to_string(index=False))


# ==========================================
# 10. OUTPUT FILES
# ==========================================

print("\n====================================")
print("GENERATED RESEARCH FILES")
print("====================================")

print("latency_spikes.csv")
print("latency_analysis_by_model.csv")
print("latency_distribution.png")
print("model_latency_comparison.png")
print("ttft_distribution.png")

print("\nLatency analysis completed successfully!")
