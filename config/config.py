# config/config.py
#
# Handles loading and parsing of application configuration from .env file.
#
# Laravel parallel:
#   This is like your config/services.php file that reads values from .env
#   using env() and returns structured config arrays/objects.
#   Except here we do the .env loading ourselves in one place.

import os                      # os.getenv() reads environment variables — like $_ENV in PHP
from dataclasses import dataclass  # dataclass is explained below
from dotenv import load_dotenv  # python-dotenv — loads .env file into os.environ

# Import Target from checker — it's defined there, we reuse it here.
# This way there's only one definition of Target in the whole project.
#
# "from checker.checker import Target" means:
#   checker  — the folder (package)
#   .checker — the checker.py file inside it
#   Target   — the class to import
#
# PHP parallel: use App\Checker\Target;
from checker.checker import Target


# load_dotenv() reads your .env file and pushes all the key=value pairs
# into the process's environment variables (os.environ).
# After this call, os.getenv("CHECK_INTERVAL_SECONDS") works.
#
# Laravel does this automatically at bootstrap. In Python you call it yourself.
# Calling it here at module level means it runs the moment config.py is imported.
load_dotenv()


# --- Data classes ---

@dataclass
class Config:
    """Holds all configuration for the application.

    Laravel parallel: the array returned by a config file, e.g. config/health.php
    Go parallel: the Config struct in config/config.go
    """
    interval_seconds: int      # How often to run checks
    targets: list[Target]      # List of Target objects to monitor


# --- Config loader ---
#
# This function reads environment variables and returns a Config object.
# It raises an exception if configuration is invalid.
#
# Laravel parallel: a ServiceProvider that reads config and binds a typed
# config object into the container. Or simply: config('health.targets').
#
# Go parallel: the Load() function in config/config.go
#
# In Python, functions that can fail either:
#   - return None on failure (weak — loses error info)
#   - raise an Exception (strong — like throwing in PHP)
# We raise exceptions here, and let main.py handle them.

def load() -> Config:
    """Load and return application config from environment variables.

    Returns a Config object on success.
    Raises ValueError if the configuration is invalid or incomplete.

    The -> Config part is a type hint — Python doesn't enforce it at runtime,
    but IDEs and type checkers (like mypy) use it. Think of it like PHP's
    return type declarations: public function load(): Config
    """

    # --- Interval ---

    interval_seconds = 10  # default value, same as Go version

    interval_str = os.getenv("CHECK_INTERVAL_SECONDS", "")  # "" if not set
    if interval_str:
        try:
            # int() converts string to integer — like (int) cast or intval() in PHP.
            # If the string is not a valid number, int() raises a ValueError.
            # try/except is Python's try/catch — like try {} catch (\Exception $e) {} in PHP.
            val = int(interval_str)
            if val <= 0:
                # raise creates an exception — like throw new \ValueError(...) in PHP
                raise ValueError("must be positive")
            interval_seconds = val
        except ValueError:
            # Don't crash — just warn and use the default, same as Go version
            print("Warning: invalid CHECK_INTERVAL_SECONDS, using default of 10s")

    # --- Targets ---

    targets_str = os.getenv("TARGETS", "")
    if not targets_str:
        # raise ValueError is like throw new \InvalidArgumentException() in PHP
        raise ValueError("No targets configured — set the TARGETS env variable")

    targets = _parse_targets(targets_str)

    # Construct and return the Config object.
    # In PHP: return new Config($intervalSeconds, $targets)
    return Config(
        interval_seconds=interval_seconds,
        targets=targets,
    )


# --- Private helper ---
#
# The leading underscore (_parse_targets) is a Python convention for "private".
# Python doesn't enforce access modifiers like PHP's private keyword,
# but the underscore signals to other developers: "don't call this from outside."
#
# Go parallel: the unexported parseTargets() function (lowercase = private in Go)
# PHP parallel: private function parseTargets(): array

def _parse_targets(raw: str) -> list[Target]:
    """Parse a comma-separated string of 'Name=URL' pairs into a list of Targets.

    Example input:  "Google=https://google.com,GitHub=https://github.com"
    Example output: [Target(name='Google', url='https://google.com'), ...]

    Raises ValueError if any entry is malformed.
    """

    targets = []  # empty list — like $targets = [] in PHP

    # raw.split(",") splits by comma — exactly like explode(",", $raw) in PHP
    parts = raw.split(",")

    for part in parts:
        # str.strip() removes leading/trailing whitespace — like trim() in PHP
        part = part.strip()

        if not part:
            continue  # skip empty entries (e.g. trailing comma)

        # str.split("=", 1) splits on the FIRST "=" only, max 2 parts.
        # The second argument (1) is the max number of splits — not the number of parts.
        # So "My Site=https://example.com?q=hello" → ["My Site", "https://example.com?q=hello"]
        # This is the same trick as strings.SplitN(part, "=", 2) in Go.
        #
        # PHP equivalent: explode("=", $part, 2)
        kv = part.split("=", 1)

        if len(kv) != 2:
            raise ValueError(f'Invalid target format "{part}" — expected Name=URL')
            # f"..." is an f-string — like "Invalid target {$part}" in PHP.
            # The f prefix enables variable interpolation inside {}.

        name = kv[0].strip()
        url = kv[1].strip()

        if not name or not url:
            raise ValueError(f'Invalid target "{part}" — name and URL must not be empty')

        # Append a new Target to the list — like $targets[] = new Target(...) in PHP
        targets.append(Target(name=name, url=url))

    if not targets:
        raise ValueError("No valid targets found in TARGETS env variable")

    return targets
