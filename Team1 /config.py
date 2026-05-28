import json
from pathlib import Path
from datetime import datetime

DEFAULT_CONFIG_PATH = "category_rules.json"


def load_rules(config_path: str = DEFAULT_CONFIG_PATH) -> dict:
    """
    Loads and validates category rules from a JSON config file.
    Raises ValueError with a descriptive message on any issue.
    Returns the parsed config dict.
    """
    path = Path(config_path)
    if not path.exists():
        raise ValueError(f"Rules config file not found: {config_path}")

    try:
        with open(path, "r") as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in rules config: {e}")

    # --- Validate top-level structure ---
    if "categories" not in config:
        raise ValueError("Config missing required top-level key: 'categories'")

    required_category_keys = {
        "display_name", "allowed_entry_zones", "max_capacity",
        "admit_after", "admit_before", "allow_reentry"
    }

    for cat_name, cat_rules in config["categories"].items():
        missing = required_category_keys - set(cat_rules.keys())
        if missing:
            raise ValueError(
                f"Category '{cat_name}' is missing required rule keys: {missing}"
            )

        # Validate time format
        for time_key in ("admit_after", "admit_before"):
            try:
                datetime.strptime(cat_rules[time_key], "%H:%M")
            except ValueError:
                raise ValueError(
                    f"Category '{cat_name}': '{time_key}' must be in HH:MM format, "
                    f"got '{cat_rules[time_key]}'"
                )

        # Validate capacity
        if not isinstance(cat_rules["max_capacity"], int) or cat_rules["max_capacity"] < 1:
            raise ValueError(
                f"Category '{cat_name}': 'max_capacity' must be a positive integer"
            )

        # Validate zones
        if not isinstance(cat_rules["allowed_entry_zones"], list) or \
                not cat_rules["allowed_entry_zones"]:
            raise ValueError(
                f"Category '{cat_name}': 'allowed_entry_zones' must be a non-empty list"
            )

    return config


def get_category_rules(config: dict, category_name: str) -> dict:
    """Returns the rules dict for a specific category, or None if not found."""
    return config.get("categories", {}).get(category_name)


def get_allowed_categories(config: dict) -> list[str]:
    """Returns the list of category names defined in the config."""
    return list(config.get("categories", {}).keys())


def check_zone_access(config: dict, category_name: str) -> tuple[bool, str]:
    """
    Checks whether the active zone permits entry for this category.
    Returns (allowed: bool, reason: str).
    """
    active_zone = config.get("active_zone", "")
    rules = get_category_rules(config, category_name)

    if rules is None:
        return False, f"No rules defined for category '{category_name}'"

    if active_zone not in rules["allowed_entry_zones"]:
        allowed = ", ".join(rules["allowed_entry_zones"])
        return False, (
            f"Category '{category_name}' is not permitted at zone '{active_zone}'. "
            f"Allowed zones: {allowed}"
        )

    return True, ""


def check_time_window(config: dict, category_name: str, now: datetime = None) -> tuple[bool, str]:
    """
    Checks whether the current time falls within the category's admission window.
    Returns (allowed: bool, reason: str).
    """
    if not config.get("enforce_time_windows", True):
        return True, ""

    rules = get_category_rules(config, category_name)
    if rules is None:
        return False, f"No rules defined for category '{category_name}'"

    if now is None:
        now = datetime.now()

    current_time = now.strftime("%H:%M")
    admit_after = rules["admit_after"]
    admit_before = rules["admit_before"]

    if current_time < admit_after:
        return False, (
            f"Too early for category '{category_name}'. "
            f"Entry opens at {admit_after} (current time: {current_time})"
        )
    if current_time > admit_before:
        return False, (
            f"Entry closed for category '{category_name}'. "
            f"Entry closed at {admit_before} (current time: {current_time})"
        )

    return True, ""


def check_capacity(config: dict, category_name: str, current_count: int) -> tuple[bool, str]:
    """
    Checks whether the category has remaining capacity.
    Returns (allowed: bool, reason: str).
    """
    if not config.get("enforce_capacity", True):
        return True, ""

    rules = get_category_rules(config, category_name)
    if rules is None:
        return False, f"No rules defined for category '{category_name}'"

    max_cap = rules["max_capacity"]
    if current_count >= max_cap:
        return False, (
            f"Capacity reached for category '{category_name}' "
            f"({current_count}/{max_cap})"
        )

    return True, ""
