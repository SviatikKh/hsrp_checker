# HSRP Checker

## Instalation

```bash
pip install -r requirements.txt
```

## Start
```bash
python3 hsrp_checker.py
```

## Example
```python
from hsrp_checker import DeviceConfig, HsrpChecker

checker = HsrpChecker()

devices = {
    "CE1": DeviceConfig(
        hostname="CE1",
        ip="192.168.1.10",
        username="admin",
        password="password",
    ),
    "CE2": DeviceConfig(
        hostname="CE2",
        ip="192.168.1.11",
        username="admin",
        password="password",
    )
}

result = checker.run_post_check(devices=devices, use_mock=False)
print(result)
```