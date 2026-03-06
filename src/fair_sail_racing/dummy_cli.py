# src/fair_sail_racing/dummy_cli.py
from fair_sail_racing.helpers import greet  # relative import
from fair_sail_racing import __version__  # optional, just to test import works


def main():
    print(f"FairSailRacing {__version__} dummy CLI is working!")
    message = greet("Captain")
    print(message)


if __name__ == "__main__":
    main()
