<div align="center">

# Prometheus Auto Inspection

**Prometheus 自动巡检系统**

*Automated infrastructure health inspection powered by Prometheus metrics with configurable thresholds and report generation*

[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python)](https://python.org/)
[![Prometheus](https://img.shields.io/badge/Prometheus-Metrics-E6522C?logo=prometheus)](https://prometheus.io/)
[![YAML](https://img.shields.io/badge/Config-YAML-CB171E)](https://yaml.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## Overview

运维团队日常巡检依赖人工逐项查看 Prometheus 面板，耗时且容易遗漏。告警规则只能覆盖已知异常，无法系统性评估整体健康度。

本工具通过 YAML 配置驱动，自动查询 Prometheus 指标、按阈值评估异常、生成带时间戳的巡检报告。内置 20+ 预定义检查项，覆盖平台、后端、基础设施、存储四大维度，一条命令完成全栈健康度诊断。

```
┌─────────────────────────────────────────────────────────────┐
│                    YAML Configuration                        │
│              (Checks, Thresholds, Groups)                     │
├─────────────────────────────────────────────────────────────┤
│              Prometheus Query Engine (Python)                  │
│           PromQL → Evaluate → Classify → Report               │
├──────────┬──────────┬──────────┬────────────────────────────┤
│ Platform │ Backend  │  Infra   │  Storage                    │
└──────────┴──────────┴──────────┴────────────────────────────┘
```

## Key Features

### YAML-Driven Configuration
全部检查项、阈值、分组通过 YAML 配置，零代码即可扩展巡检范围。支持 PromQL 表达式、标签提取、自定义异常条件。

### Multiple Check Types

| Type | Logic | Use Case |
|------|-------|----------|
| `exists` | 有数据即异常 | 错误日志、宕机实例 |
| `above_threshold` | 超过阈值即异常 | CPU、内存、延迟 |
| `not_equal` | 不等于期望值即异常 | 服务状态、副本数 |

### Grouped Health Assessment
检查项按 **Platform / Backend / Infrastructure / Storage** 四大维度分组，报告按组汇总，快速定位问题域。

### Auto-Retry Mechanism
HTTP 请求失败、JSON 解析异常、API 错误自动重试，可配置重试次数与间隔，适应不稳定网络环境。

### Timestamped Reports
生成带时间戳的巡检报告，包含问题摘要、异常详情、推荐处理建议。支持平台整体状态聚合判定。

### Object Storage Integration
可选集成对象存储桶用量统计，在巡检报告中附带存储容量与使用率数据。

## Tech Stack

```
Core                              Integration                      Output
─────────────────                 ─────────────────               ─────────────────
Python 3                          Prometheus API (PromQL)          Timestamped Report
requests (HTTP)                   Object Storage API               Problem Summary
PyYAML (Config)                   Custom Auth (Token/Cookie)       Recommended Actions
urllib3 (SSL)                     Auto-Retry Engine                Status Aggregation
```

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                      config.yaml                                  │
│            (Checks Definition + Thresholds + Groups)              │
├──────────────────────────────────────────────────────────────────┤
│                      inspection.py                                │
│                                                                    │
│  ┌─────────────┐    ┌──────────────┐    ┌────────────────────┐   │
│  │ Config      │    │  Prometheus  │    │   Evaluator        │   │
│  │ Parser      │───▶│  Query      │───▶│   (Check Types)    │   │
│  │ (YAML)      │    │  (PromQL)   │    │                    │   │
│  └─────────────┘    └──────────────┘    └────────┬───────────┘   │
│                                                   │               │
│                     ┌─────────────────────────────▼─────────┐    │
│                     │         Report Generator              │    │
│                     │  ┌──────────┐ ┌──────────┐ ┌───────┐  │    │
│                     │  │ Platform │ │ Backend  │ │ Infra │  │    │
│                     │  └──────────┘ └──────────┘ └───────┘  │    │
│                     │  ┌──────────┐ ┌──────────────────────┐ │    │
│                     │  │ Storage  │ │ Overall Status       │ │    │
│                     │  └──────────┘ └──────────────────────┘ │    │
│                     └───────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
# 1. Clone
git clone https://github.com/854875058/prometheus-auto-inspection.git
cd prometheus-auto-inspection

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure
cp config.example.yaml config.yaml
# Edit config.yaml: set Prometheus URL, auth, checks

# 4. Run inspection
python inspection.py
```

## Project Structure

```
prometheus-auto-inspection/
├── inspection.py              # Main inspection engine
├── config.example.yaml        # Configuration template (20+ checks)
├── requirements.txt           # Python dependencies
└── LICENSE
```

## Configuration

```yaml
prometheus:
  url: "http://prometheus:9090"
  auth:
    type: token              # token / basic / cookie
    value: "Bearer xxx"

checks:
  - name: "High CPU Usage"
    group: Infrastructure
    query: 'avg(rate(node_cpu_seconds_total{mode!="idle"}[5m])) by (instance) > 0.8'
    type: above_threshold
    threshold: 0.8
    severity: warning
    action: "检查高 CPU 进程，考虑扩容"

  - name: "Pod CrashLoopBackOff"
    group: Platform
    query: 'kube_pod_container_status_waiting_reason{reason="CrashLoopBackOff"}'
    type: exists
    severity: critical
    action: "检查 Pod 日志，修复启动失败原因"
```

## Usage

| Command | Description |
|---------|-------------|
| `python inspection.py` | 执行全量巡检 |
| `python inspection.py --config custom.yaml` | 使用自定义配置 |
| `python inspection.py --group Infrastructure` | 只检查基础设施组 |

## License

MIT
