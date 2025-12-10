import json
import os
import textfsm

from dataclasses import dataclass
from netmiko import ConnectHandler


@dataclass
class DeviceConfig:
    hostname: str
    ip: str
    username: str
    password: str
    device_type: str = "cisco_ios"


@dataclass
class HsrpBaseline:
    group: int
    expected_state: str


HSRP_BASELINE = {
    "CE1": [
        HsrpBaseline(group=1, expected_state="Active"),
        HsrpBaseline(group=2, expected_state="Standby"),
    ],
    "CE2": [
        HsrpBaseline(group=1, expected_state="Standby"),
        HsrpBaseline(group=2, expected_state="Active"),
    ],
}

MOCK_DATA = {
    "CE1": """
                         P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Gi0/0/1     1    110 P Active  local           82.0.0.3        82.0.0.1
Gi0/0/1     2    105 P Standby 82.0.0.11       local           82.0.0.9
    """,
    "CE2": """
             P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Gi0/0/1     1    105 P Standby 82.0.0.2        local           82.0.0.1
Gi0/0/1     2    110 P Active  local           82.0.0.10       82.0.0.9
    """,
}


MOCK_DATA_FAILURE = {
    "CE1": """
                         P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Gi0/0/1     1    110 P Standby  82.0.0.3       local           82.0.0.1
Gi0/0/1     2    105 P Standby 82.0.0.11       local           82.0.0.9
    """,
    "CE2": """
             P indicates configured to preempt.
                     |
Interface   Grp  Pri P State   Active          Standby         Virtual IP
Gi0/0/1     1    105 P Active  local           82.0.0.1        82.0.0.1
Gi0/0/1     2    110 P Active  local           82.0.0.10       82.0.0.9
    """,
}


class HsrpChecker:
    def __init__(self, template = None):
        if template is None:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            template = os.path.join(script_dir, "templates", "standby_brief.textfsm")
        self.template = template

    def parse_standby_output(self, output):
        with open(self.template, "r") as f:
            fsm = textfsm.TextFSM(f)
            parsed = fsm.ParseText(output)

        result = []
        for entry in parsed:
            result.append(
                {
                    "interface": entry[0],
                    "group": int(entry[1]),
                    "priority": int(entry[2]),
                    "preempt": entry[3] == "P",
                    "state": entry[4],
                    "active": entry[5],
                    "standby": entry[6],
                    "virtual_ip": entry[7],
                }
            )
        return result

    def get_device_output(self, device_config, mock_output):
        if mock_output is not None:
            return mock_output

        if device_config is None:
            return ValueError("Device configuration cannot be None")

        device_params = {
            "device_type": device_config.device_type,
            "host": device_config.ip,
            "username": device_config.username,
            "password": device_config.password,
        }

        with ConnectHandler(**device_params) as conn:
            output = conn.send_command("show standvy brief")

        return output

    def check_hsrp_state(self, parsed_data, baseline):
        result = []

        for expected in baseline:
            group_data = next(
                (g for g in parsed_data if g["group"] == expected.group),
                None
            )

            if group_data is None:
                result.append(
                    {
                        "group": f"Group {expected.group}",
                        "status": f"Fail - Group {expected.group} not found",
                    }
                )
                continue

            actual_state = group_data["state"]
            expected_state = expected.expected_state

            if actual_state.lower() == expected_state.lower():
                result.append(
                    {
                        "group": f"Group {expected.group}",
                        "status": "Pass",
                    }
                )
            else:
                result.append(
                    {
                        "group": f"Group {expected.group}",
                        "status": f"Fail. Was expected {expected_state}",
                    }
                )
        return result

    def run_post_check(self, devices=None, use_mock=True, mock_data=None):
        if mock_data is None:
            mock_data = MOCK_DATA

        hsrp_results = []

        for device_name, baseline in HSRP_BASELINE.items():
            if use_mock:
                output = mock_data.get(device_name, "")
            else:
                if devices is None or device_name not in devices:
                    raise ValueError(f"Device {device_name} not provided")
                output = self.get_device_output(device_config=devices[device_name])

            parsed_data = self.parse_standby_output(output)
            check_results = self.check_hsrp_state(parsed_data, baseline)

            hsrp_results.append({device_name: check_results})
        return {"hsrp_results": hsrp_results}


def main():
    checker = HsrpChecker()

    print("SCENARIO 1: Expected state")
    result = checker.run_post_check(use_mock=True, mock_data=MOCK_DATA)
    print(json.dumps(result, indent=2))

    print("\n SCENARIO 2: Expected state \n")
    result_failure = checker.run_post_check(use_mock=True, mock_data=MOCK_DATA_FAILURE)
    print(json.dumps(result_failure, indent=2))



if __name__ == "__main__":
    main()