import yaml
import requests
import os
import json
import math
import datetime
import time
import sys
import urllib3
from urllib.parse import quote

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def load_config(config_path="config.yaml"):
    """Load configuration from YAML file."""
    if not os.path.exists(config_path):
        print(f"Error: Config file not found: {config_path}")
        print("Please copy config.example.yaml to config.yaml and fill in your settings.")
        sys.exit(1)
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# Query logic definitions
QUERY_LOGIC = {
    "exists": {
        "abnormal_condition": "Any data returned is considered abnormal",
        "no_data": "Normal (no abnormal data)"
    },
    "above_threshold": {
        "abnormal_condition": "Value above threshold is abnormal",
        "no_data": "Normal (no data)"
    },
    "not_equal": {
        "abnormal_condition": "Value not equal to expected is abnormal",
        "no_data": "Normal (no data)"
    }
}


def get_current_timestamp():
    """Get current timestamp in YYYYMMDDHHMMSS format."""
    return datetime.datetime.now().strftime("%Y%m%d%H%M%S")


def run_prometheus_query(query, config, retry_count=0):
    """Execute a Prometheus query with retry mechanism."""
    max_retries = config.get("retry", {}).get("max_retries", 3)
    retry_delay = config.get("retry", {}).get("retry_delay", 5)
    prom_config = config.get("prometheus", {})

    try:
        # Calculate time range (last 5 minutes)
        end_time = get_current_timestamp()
        start_time = (datetime.datetime.now() - datetime.timedelta(minutes=5)).strftime("%Y%m%d%H%M%S")

        # Prepare request payload
        payload = {
            "tenantCode": prom_config.get("tenant_code", ""),
            "query": query,
            "startTime": start_time,
            "endTime": end_time,
            "step": "1m"
        }

        # Prepare request headers
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Accesstoken": prom_config.get("auth_token", ""),
            "Cookie": prom_config.get("cookie", ""),
            "username": prom_config.get("username", ""),
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        # Send request
        response = requests.post(
            prom_config.get("api_url", ""),
            headers=headers,
            data=json.dumps(payload),
            timeout=30,
            verify=False
        )

        # Check HTTP status
        if response.status_code != 200:
            error_msg = f"HTTP error: {response.status_code} - {response.reason}"
            if retry_count < max_retries:
                print(f"  Request failed, retrying ({retry_count + 1}/{max_retries})...")
                time.sleep(retry_delay)
                return run_prometheus_query(query, config, retry_count + 1)
            return {"status": "error", "message": error_msg}

        # Parse JSON response
        try:
            data = response.json()
        except json.JSONDecodeError:
            error_msg = "JSON parse error"
            if retry_count < max_retries:
                print(f"  JSON parse failed, retrying ({retry_count + 1}/{max_retries})...")
                time.sleep(retry_delay)
                return run_prometheus_query(query, config, retry_count + 1)
            return {"status": "error", "message": error_msg}

        # Check business status
        if data.get("result") != "0000":
            error_msg = f"API error: {data.get('msg', 'Unknown error')}"
            if retry_count < max_retries:
                print(f"  API error, retrying ({retry_count + 1}/{max_retries})...")
                time.sleep(retry_delay)
                return run_prometheus_query(query, config, retry_count + 1)
            return {"status": "error", "message": error_msg}

        # Extract result data
        result_data = data.get("obj", {}).get("data", {}).get("result", [])

        # Convert data structure (take last data point)
        converted_results = []
        for series in result_data:
            values = series.get("values", [])
            if values:
                last_value = values[-1]
                converted_results.append({
                    "metric": series.get("metric", {}),
                    "value": last_value
                })

        return {"status": "success", "data": converted_results}

    except requests.exceptions.RequestException as e:
        error_msg = f"Request exception: {str(e)}"
        if retry_count < max_retries:
            print(f"  Network error, retrying ({retry_count + 1}/{max_retries})...")
            time.sleep(retry_delay)
            return run_prometheus_query(query, config, retry_count + 1)
        return {"status": "error", "message": error_msg}
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        if retry_count < max_retries:
            print(f"  Unexpected error, retrying ({retry_count + 1}/{max_retries})...")
            time.sleep(retry_delay)
            return run_prometheus_query(query, config, retry_count + 1)
        return {"status": "error", "message": error_msg}


def get_object_storage_info(config):
    """Get object storage usage information."""
    oss_config = config.get("object_storage", {})
    if not oss_config.get("enabled", False):
        return {"status": "success", "data": {"name": "N/A", "used": "N/A", "files": "N/A"}}

    try:
        access_token = oss_config.get("access_token", "")
        authorization = oss_config.get("authorization", "")
        api_url = oss_config.get("api_url", "")
        target_bucket_name = oss_config.get("target_bucket", "")

        params = {
            'pageSize': 100,
            'pageNumber': 1,
            'create_time': 'desc',
            'current': 1,
            'cloudCode': 'wocloud'
        }

        headers = {
            'accept': 'application/json, text/plain, */*',
            'access_token': access_token,
            'authorization': authorization,
            'token': access_token,
            'login_source': 'iam-admin',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

        # Handle pagination
        all_buckets = []
        while True:
            response = requests.get(
                api_url,
                headers=headers,
                params=params,
                verify=False,
                timeout=10
            )
            response.raise_for_status()

            data = response.json()
            if data.get('code') != 200:
                raise Exception(f"API error [{data.get('code')}]: {data.get('msg', 'Unknown')}")

            all_buckets.extend(data.get('buckets', []))

            if data.get('pageNumber') * data.get('pageSize') >= data.get('total'):
                break

            params['pageNumber'] += 1
            params['current'] += 1

        # Find target bucket
        target_bucket = next(
            (bucket for bucket in all_buckets if bucket.get('instanceName') == target_bucket_name),
            None
        )

        if not target_bucket:
            raise Exception(f"Bucket '{target_bucket_name}' not found")

        # Convert to TB
        storage_usage_tb = int(target_bucket['storageUsage']) / (1024 ** 4)

        return {
            'status': 'success',
            'data': {
                'name': target_bucket['instanceName'],
                'used': f"{storage_usage_tb:.3f} TB",
                'files': target_bucket['fileNumber'],
                'capacity': int(target_bucket['capacity']) * 1024 * 1024
            }
        }

    except Exception as e:
        return {"status": "error", "message": f"Object storage check failed: {str(e)}"}


def convert_size(size_bytes):
    """Convert bytes to human-readable format (KB/MB/GB/TB/PB)."""
    if not size_bytes or size_bytes == 0:
        return "0B"

    size_name = ("B", "KB", "MB", "GB", "TB", "PB")
    i = int(math.floor(math.log(size_bytes, 1024)))
    p = math.pow(1024, i)
    s = round(size_bytes / p, 2)
    return f"{s} {size_name[i]}"


def evaluate_result(check, result):
    """Evaluate a single query result against the check criteria."""
    try:
        value_str = result["value"][1]
        if value_str == "":
            return "Abnormal", {"value": "Empty value"}, "Empty value"
        value = float(value_str)
    except (ValueError, TypeError, IndexError):
        return "Abnormal", {"value": "Invalid numeric format"}, "Invalid value"

    abnormal_condition = check["abnormal_condition"]

    if abnormal_condition == "exists":
        status = "Abnormal"
        status_detail = "Abnormal data exists"
    elif abnormal_condition == "above_threshold":
        threshold = check.get("threshold", float('inf'))
        if value > threshold:
            status = "Abnormal"
            status_detail = f"Value {value} > threshold {threshold}"
        else:
            status = "Normal"
            status_detail = f"Value {value} <= threshold {threshold}"
    elif abnormal_condition == "not_equal":
        expected_value = check.get("expected_value", 1)
        if value != expected_value:
            status = "Abnormal"
            status_detail = f"Value {value} != expected {expected_value}"
        else:
            status = "Normal"
            status_detail = f"Value {value} == expected {expected_value}"
    else:
        status = "Unknown"
        status_detail = "Undefined check condition"

    result_details = {
        "value": value,
        "value_str": f"{value:.2f}" if isinstance(value, float) else str(value),
        "status_detail": status_detail
    }

    if check.get("resolve_labels", False):
        labels = result.get("metric", {})
        result_details.update({
            f"label_{k}": v for k, v in labels.items()
        })
        result_details["instance"] = labels.get("instance", "")
        result_details["pod"] = labels.get("pod", "")
        result_details["container"] = labels.get("container", "")
        result_details["job"] = labels.get("job", "")

    return status, result_details, status_detail


def generate_inspection_report(all_results, storage_data, config):
    """Generate the inspection report."""
    inspector_name = config.get("inspector", {}).get("name", "Inspector")
    check_groups = config.get("check_groups", {})
    inspection_time = datetime.datetime.now().strftime("%Y/%m/%d %H:%M")

    report = f"Inspector: {inspector_name}, Time: {inspection_time}\n"

    problems = []
    actions = []

    # Iterate over check groups and report status
    group_index = 1
    for group_name, group_checks in check_groups.items():
        group_statuses = []
        group_has_abnormal = False

        for check_name in group_checks:
            for result in all_results:
                if result["name"] == check_name:
                    status = "Normal" if result["overall_status"] == "Normal" else "Abnormal"
                    group_statuses.append(f"{check_name}: {status}")
                    if status == "Abnormal":
                        group_has_abnormal = True
                        problems.append(f"{check_name} abnormal")
                    break

        if len(group_statuses) == 1:
            report += f"{group_index}. {group_name}: {group_statuses[0]}\n"
        elif len(group_statuses) > 1:
            report += f"{group_index}. {group_name}:\n"
            report += "\n".join(f"  {s}" for s in group_statuses) + "\n"
        else:
            overall = "Abnormal" if group_has_abnormal else "Normal"
            report += f"{group_index}. {group_name}: {overall}\n"

        group_index += 1

    # Storage info
    if storage_data.get("status") == "success":
        used = storage_data["data"]["used"]
        files = storage_data["data"]["files"]
        report += f"{group_index}. Storage: Used: {used}, Files: {files}\n"
    else:
        report += f"{group_index}. Storage: Failed to retrieve info\n"
        problems.append("Storage info retrieval failed")


    # Section: Problems found
    report += "\nI. Problems Found:\n"
    if problems:
        report += "\n".join(problems) + "\n"
    else:
        report += "None\n"

    # Section: Recommended actions
    report += "\nII. Recommended Actions:\n"
    if problems:
        for problem in problems:
            problem_lower = problem.lower()
            if "database" in problem_lower:
                actions.append("Contact DBA to check database status")
            elif "elasticsearch" in problem_lower or "es " in problem_lower:
                actions.append("Check Elasticsearch cluster node status")
            elif "redis" in problem_lower:
                actions.append("Check Redis cluster status")
            elif "storage" in problem_lower:
                actions.append("Contact storage admin to check storage system")
            else:
                actions.append(f"Contact service owner to investigate: {problem}")
        report += "\n".join(actions) + "\n"
    else:
        report += "None\n"

    # Section: Summary
    report += "\nIII. Inspection Summary:\n"
    if problems:
        report += f"Found {len(problems)} issue(s) requiring attention"
    else:
        report += "All systems operating normally"

    return report


def main(config_path="config.yaml"):
    """Main entry point."""
    config = load_config(config_path)
    checks = config.get("checks", [])
    check_groups = config.get("check_groups", {})

    print("Starting inspection...")
    start_time = time.time()

    all_results = []

    # 1. Execute Prometheus metric checks
    print("\nRunning Prometheus metric checks...")
    for idx, check in enumerate(checks):
        # Skip checks without a query
        if not check.get("query"):
            overall_status = "Normal"
            all_results.append({
                "name": check["name"],
                "description": check.get("description", ""),
                "query": check.get("query", ""),
                "abnormal_condition": check.get("abnormal_condition", ""),
                "overall_status": overall_status,
                "results": [],
                "error_message": ""
            })
            continue

        print(f"  Checking: {check['name']}...", end="")

        query_result = run_prometheus_query(check["query"], config)

        results = []
        overall_status = "Normal"
        error_message = ""

        if query_result["status"] == "success":
            query_data = query_result["data"]

            if query_data:
                for result in query_data:
                    status, result_details, status_detail = evaluate_result(check, result)
                    results.append({
                        "status": status,
                        "formatted_result": status_detail,
                        "result_details": result_details
                    })
                    if status == "Abnormal":
                        overall_status = "Abnormal"
            else:
                logic_info = QUERY_LOGIC.get(check["abnormal_condition"], {})
                no_data_status = logic_info.get("no_data", "Normal (no data)")
                results.append({
                    "status": "Normal",
                    "formatted_result": no_data_status,
                    "result_details": {"value": "No data", "status_detail": no_data_status}
                })
            print(" Done")
        else:
            overall_status = "Abnormal"
            error_message = query_result["message"]
            print(f" Failed: {error_message}")

        all_results.append({
            "name": check["name"],
            "description": check.get("description", ""),
            "query": check.get("query", ""),
            "abnormal_condition": check.get("abnormal_condition", ""),
            "overall_status": overall_status,
            "results": results,
            "error_message": error_message
        })

    # 2. Get object storage data
    print("\nRetrieving object storage info...")
    storage_result = get_object_storage_info(config)
    if storage_result["status"] == "success":
        print(f"  Storage info retrieved: {storage_result['data']['used']}, Files: {storage_result['data']['files']}")
    else:
        print(f"  Storage info failed: {storage_result['message']}")

    storage_data = storage_result

    # 3. Update platform overall status
    # Find the first check group's first item (platform status) and update based on all results
    platform_ok = True
    for result in all_results:
        if result["overall_status"] == "Abnormal":
            platform_ok = False
            break

    # Find and update the platform overall status check
    first_group = list(check_groups.keys())[0] if check_groups else None
    if first_group:
        platform_check_name = check_groups[first_group][0] if check_groups[first_group] else None
        if platform_check_name:
            for result in all_results:
                if result["name"] == platform_check_name:
                    result["overall_status"] = "Normal" if platform_ok else "Abnormal"
                    break

    # 4. Generate final report
    report = generate_inspection_report(all_results, storage_data, config)

    # 5. Output and save report
    print("\n" + "=" * 80)
    print(report)
    print("=" * 80)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"inspection_report_{timestamp}.txt"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(report)

    elapsed = time.time() - start_time
    print(f"\nReport saved to: {filename}")
    print(f"Total time: {elapsed:.2f}s")


if __name__ == "__main__":
    if sys.stdout.encoding != 'UTF-8':
        try:
            import io
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        except Exception:
            pass

    config_file = "config.yaml"
    if len(sys.argv) > 1 and sys.argv[1] == "--config" and len(sys.argv) > 2:
        config_file = sys.argv[2]

    main(config_file)
