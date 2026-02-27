# prometheus-auto-inspection

Automated infrastructure inspection tool powered by Prometheus metrics. Queries Prometheus API, evaluates results against configurable thresholds, and generates inspection reports.

## Features

- **Configurable checks via YAML** - Define all inspection checks, thresholds, and groups in a single config file
- **Multiple check types** - Supports `exists` (data presence = abnormal), `above_threshold`, and `not_equal` evaluation modes
- **Retry mechanism** - Automatic retries with configurable delay for transient failures
- **Object storage integration** - Optional object storage bucket usage reporting
- **Auto-generated reports** - Produces timestamped inspection reports with problem summaries and recommended actions
- **Grouped checks** - Organize checks into logical categories (Platform, Backend, Infrastructure, Storage)

## Installation

```bash
git clone https://github.com/854875058/prometheus-auto-inspection.git
cd prometheus-auto-inspection
pip install -r requirements.txt
```

## Configuration

1. Copy the example config:

```bash
cp config.example.yaml config.yaml
```

2. Edit `config.yaml` with your environment details:

- **prometheus** - Set your Prometheus API endpoint URL, tenant code, and authentication credentials
- **object_storage** - (Optional) Configure object storage API for bucket usage checks
- **inspector** - Your name for the inspection report
- **retry** - Max retries and delay between retries in seconds
- **check_groups** - Define named groups and which checks belong to each group
- **checks** - List of inspection checks, each with:
  - `name` - Display name (must match a name in check_groups)
  - `description` - Human-readable description
  - `query` - PromQL query string (empty string for non-query checks)
  - `abnormal_condition` - One of `exists`, `above_threshold`, `not_equal`, or `none`
  - `threshold` - (Optional) Numeric threshold for `above_threshold` checks
  - `resolve_labels` - (Optional) Whether to extract metric labels into results
  - `group` - Which check group this belongs to

## Usage

```bash
python inspection.py
```

Optionally specify a custom config path:

```bash
python inspection.py --config /path/to/config.yaml
```

The tool will output results to the console and save a timestamped report file (e.g., `inspection_report_20250101_120000.txt`) in the current directory.

## License

MIT
