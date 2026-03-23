# main.py
#
# Entry point of the application. Execution starts here.
#
# Laravel parallel: public/index.php bootstraps the app — this file does the same.
# Go parallel:      main.go
#
# To run this application:
#   python main.py
#
# To stop it:
#   Ctrl+C

import time                      # for sleep() and getting current time
from datetime import datetime    # for formatting the current time nicely

# Import our own modules — like use App\Services\... in Laravel
# Python resolves these relative to the project root (where you run python from)
from config.config import load
from checker.checker import check_all


def run_checks(targets):
    """Run all health checks and print the results.

    Go parallel: the runChecks() function in main.go
    PHP parallel: a method on a console command class, e.g. handle()
    """

    # datetime.now() gets the current date+time — like now() in PHP/Carbon
    # .strftime() formats it — like ->format() in Carbon
    # "%H:%M:%S" means hours:minutes:seconds, e.g. "14:32:05"
    now = datetime.now().strftime("%H:%M:%S")
    print(f"\n--- Checking at {now} ---")

    # Run all checks concurrently — each target checked in its own thread
    results = check_all(targets)

    # Print each result — calls __str__() on each Result object automatically
    # PHP parallel: echo $result (calls __toString())
    for result in results:
        print(result)


def main():
    """Main entry point — loads config and runs the check loop forever.

    Go parallel: the main() function in main.go
    PHP parallel: the handle() method on an Artisan command
    """

    print("Python Health Check starting...")

    # Load config from .env — raises ValueError and exits if config is invalid.
    # load_dotenv() is called inside config.py at import time, so .env is
    # already loaded by the time we call load() here.
    try:
        # try/except here is like a top-level handler — if config is broken,
        # we want a clean error message instead of a raw Python traceback.
        # PHP parallel: try {} catch (\Exception $e) { die($e->getMessage()); }
        cfg = load()
    except ValueError as e:
        # print to stderr so it stands out — sys.stderr is the error output stream
        # For simplicity we just print normally here, same as Go's log.Fatal
        print(f"Configuration error: {e}")

        # exit(1) terminates the program with error code 1 — like die() in PHP
        # or os.Exit(1) in Go. Code 1 = failure, 0 = success.
        # The OS and CI systems use this exit code to detect failures.
        exit(1)

    print(f"Monitoring {len(cfg.targets)} targets every {cfg.interval_seconds}s")

    # Run the first check immediately — before the first interval elapses.
    # Go does the same: calls runChecks() once before starting the ticker loop.
    run_checks(cfg.targets)

    # Then repeat forever on the configured interval.
    # Go uses time.NewTicker which fires on a channel — Python has no ticker,
    # so we use a simple while True loop with time.sleep().
    #
    # while True is Python's infinite loop — like while(true) in PHP.
    # It runs forever until the program is stopped (Ctrl+C).
    while True:
        # time.sleep() pauses execution for N seconds — like sleep() in PHP
        # During this pause, the process is idle — not consuming CPU.
        time.sleep(cfg.interval_seconds)
        run_checks(cfg.targets)


# --- __name__ == "__main__" guard ---
#
# This is a Python idiom you'll see in every entry point file.
# When Python runs a file directly (python main.py), it sets the special
# variable __name__ to "__main__".
# When a file is imported by another module, __name__ is set to the module name.
#
# This guard means: "only run main() if this file was run directly,
# not if it was imported by someone else (e.g. a test file)."
#
# PHP parallel: there's no equivalent because PHP files don't get
# "imported and executed" the same way. The closest concept is:
#   if (php_sapi_name() === 'cli') { main(); }
#
# Go parallel: Go doesn't need this — main() in package main is always
# the entry point and is never importable.
if __name__ == "__main__":
    main()
