# checker/checker.py
#
# Contains all logic for monitoring URLs |making HTTP requests,
# measuring response time, and running checks concurrently.
#
# Laravel parallel:
#   Think of this as a Service class, e.g. App\Services\HealthCheckerService.
#   It does the actual "work" of the application, separate from the entry point.
#
# Go parallel: checker/checker.go

import time                                      # for measuring duration |like microtime() in PHP
import threading                                 # for running checks concurrently |explained below
import requests                                  # HTTP client |like Guzzle in Laravel
from dataclasses import dataclass, field        # field() is for default values in dataclasses
from typing import Optional                      # Optional[X] means "X or None" |like ?string in PHP


# DEFAULT_TIMEOUT is how long we wait for a single HTTP request before giving up.
# If the server doesn't respond within this time, we treat it as down.
# Module-level constant |convention is ALL_CAPS for constants in Python.
# PHP equivalent: const DEFAULT_TIMEOUT = 10;
DEFAULT_TIMEOUT = 10  # seconds


# --- Data classes ---

# Note: Target is also defined in config/config.py because config needs it too.
# In a bigger project you'd put shared data classes in a shared module.
# For this small project, config imports Target from here |we'll wire that up
# in the next step when we update config.py.

@dataclass
class Target:
    """Represents a single URL we want to monitor.

    Go parallel: the Target struct in checker/checker.go
    PHP parallel: a DTO like App\\Data\\Target
    """
    name: str  # Human-readable label, e.g. "Google"
    url: str   # The full URL to check, e.g. "https://www.google.com"


@dataclass
class Result:
    """Represents the outcome of checking a single Target.

    Go parallel: the Result struct in checker/checker.go
    PHP parallel: a DTO like App\\Data\\CheckResult
    """
    target: Target          # Which target was checked
    up: bool                # True if site returned a 2xx status code
    duration: float         # How long the request took, in seconds (float, e.g. 0.312)
    status_code: int = 0    # HTTP status code, e.g. 200. 0 means no response at all.

    # Optional[str] means the value is either a str or None.
    # PHP equivalent: ?string $error = null
    # field(default=None) sets the default |needed because dataclass requires
    # fields with defaults to come after fields without defaults.
    error: Optional[str] = field(default=None)

    def __str__(self) -> str:
        """Return a human-readable summary of this result.

        Python calls __str__ automatically when you pass an object to print().
        PHP equivalent: __toString()
        Go equivalent: the String() method on Result
        """
        # Round duration to milliseconds for display, e.g. 0.312 → "312ms"
        ms = round(self.duration * 1000)

        if self.up:
            # f-string interpolation |like "[OK] {$name} ({$url})..." in PHP
            return f"[OK]   {self.target.name} ({self.target.url}) |{self.status_code} |{ms}ms"

        if self.error:
            return f"[DOWN] {self.target.name} ({self.target.url}) |ERROR: {self.error} |{ms}ms"

        return f"[DOWN] {self.target.name} ({self.target.url}) |{self.status_code} |{ms}ms"


# --- Core check function ---

def check(target: Target) -> Result:
    """Perform an HTTP GET request to target.url and return a Result.

    Will give up and return an error Result if the server doesn't respond
    within DEFAULT_TIMEOUT seconds.

    Go parallel: the Check() method on Target in checker/checker.go
    PHP parallel: $client->get($url, ['timeout' => 10]) wrapped in a try/catch
    """

    # time.time() returns current Unix timestamp as float |like microtime(true) in PHP
    start = time.time()

    try:
        # requests.get() is like Guzzle's $client->get() in Laravel.
        # timeout= sets how long to wait before giving up |like Guzzle's 'timeout' option.
        # If the server doesn't respond in time, requests raises a Timeout exception.
        #
        # Go parallel: http.NewRequestWithContext with context.WithTimeout
        # The key difference: Go uses a "context" object to carry the timeout,
        # Python just passes timeout= directly to the request. Simpler API.
        response = requests.get(target.url, timeout=DEFAULT_TIMEOUT)

        duration = time.time() - start

        # 2xx status codes mean the site is "up"
        # response.status_code is like $response->getStatusCode() in Guzzle
        up = 200 <= response.status_code < 300

        return Result(
            target=target,
            up=up,
            duration=duration,
            status_code=response.status_code,
        )

    except requests.exceptions.Timeout:
        # The server didn't respond in time |treat as down
        # PHP equivalent: catching GuzzleHttp\Exception\ConnectException with timeout
        duration = time.time() - start
        return Result(
            target=target,
            up=False,
            duration=duration,
            error=f"Request timed out after {DEFAULT_TIMEOUT}s",
        )

    except requests.exceptions.RequestException as e:
        # Catch-all for any other network error:
        # DNS failure, connection refused, SSL error, etc.
        # PHP equivalent: catching GuzzleHttp\Exception\RequestException
        #
        # "as e" captures the exception object |like "catch (\Exception $e)" in PHP
        duration = time.time() - start
        return Result(
            target=target,
            up=False,
            duration=duration,
            error=str(e),  # str(e) converts the exception to its message |like $e->getMessage()
        )


# --- Concurrent check runner ---

def check_all(targets: list[Target]) -> list[Result]:
    """Check all targets CONCURRENTLY and return all results.

    Each check runs in its own thread and has its own independent timeout.
    If one site hangs for 10s, the others are not affected.

    Go parallel: CheckAll() using goroutines and channels in checker/checker.go

    --- Concurrency: Python threads vs Go goroutines ---

    Go uses goroutines |extremely lightweight, managed by Go's own scheduler.
    You can run thousands of them. Communication is via channels.

    Python uses threads from the `threading` module |OS-level threads managed
    by the operating system. Heavier than goroutines, but fine for I/O tasks
    like HTTP requests.

    There's a Python limitation called the GIL (Global Interpreter Lock) that
    prevents true parallel CPU execution in threads. BUT |and this is important —
    the GIL is RELEASED during I/O operations like network requests. So for our
    use case (waiting for HTTP responses), Python threads ARE truly parallel.

    For CPU-heavy tasks you'd use multiprocessing instead, but that's not our case.

    PHP parallel: there's no clean equivalent in standard PHP. You'd use
    async/curl_multi or a queue worker. Python threading is much simpler here.
    """

    # results will collect outputs from all threads.
    # We pre-fill it with None so each thread can write to its own index position.
    # This avoids needing a lock |each thread writes to a different slot.
    results: list[Optional[Result]] = [None] * len(targets)

    def run(index: int, target: Target) -> None:
        """Worker function that runs in each thread.
        Calls check() and stores the result at the correct index.
        """
        # This runs in a separate thread |like a goroutine calling t.Check()
        results[index] = check(target)

    # Create one thread per target
    # threading.Thread is like launching a goroutine with `go func() {...}()`
    threads = []
    for index, target in enumerate(targets):
        # enumerate() gives you (index, value) pairs |like PHP's foreach ($targets as $i => $target)
        thread = threading.Thread(target=run, args=(index, target))
        threads.append(thread)
        thread.start()  # start() launches the thread |like `go func()` in Go

    # Wait for all threads to finish before returning.
    # thread.join() blocks until that thread completes.
    # Go parallel: reading from the results channel `len(targets)` times
    for thread in threads:
        thread.join()

    # At this point all threads are done and results is fully populated.
    # We filter out any None values just to be safe (shouldn't happen).
    return [r for r in results if r is not None]
    # The above is a "list comprehension" |like array_filter() in PHP.
    # It builds a new list containing only elements where r is not None.
