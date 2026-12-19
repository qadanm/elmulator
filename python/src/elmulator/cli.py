"""`elmulator` command line entry point.

Subcommands:
  elmulator serve SCENARIO [options]   host a scenario over TCP
  elmulator validate [PATHS...]        validate scenario files (or the bundled examples)
  elmulator fleet DIRECTORY            generate synthetic reader and vehicle scenarios
  elmulator self-test                  run an in-process loopback smoke test
"""

import argparse
import sys

from . import __version__, fleet, server, validate


def _port(text: str) -> int:
    try:
        value = int(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if not 0 <= value <= 65535:
        raise argparse.ArgumentTypeError("must be between 0 and 65535")
    return value


def _non_negative_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if value < 0:
        raise argparse.ArgumentTypeError("must not be negative")
    return value


def _split_list(text: str):
    try:
        sizes = [int(piece) for piece in text.split(",") if piece]
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be comma-separated integers, e.g. 1,2,5") from error
    if not sizes or any(size < 1 for size in sizes):
        raise argparse.ArgumentTypeError("sizes must be positive integers, e.g. 1,2,5")
    return sizes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="elmulator",
        description="Scriptable Bluetooth + TCP OBD2 (ELM327) adapter emulator.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    serve = sub.add_parser("serve", help="host a scenario over localhost TCP")
    serve.add_argument(
        "scenario",
        help="path to a .scenario.json file, or a bundled scenario name",
    )
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=_port, default=35000, help="0 picks a free port")
    serve.add_argument(
        "--echo", choices=["on", "off", "scenario"], default="scenario",
        help="force echo on or off, or follow the scenario (default)",
    )
    serve.add_argument(
        "--split", type=_split_list, default=None,
        help="cycled piece sizes, for example 1,2,5",
    )
    serve.add_argument("--latency-ms", type=_non_negative_int, default=0)
    serve.add_argument("--jitter-ms", type=_non_negative_int, default=0)
    serve.add_argument(
        "--seed", type=_non_negative_int, default=0, help="deterministic jitter seed",
    )

    check = sub.add_parser("validate", help="validate scenario files")
    check.add_argument(
        "paths", nargs="*",
        help="scenario files or directories (default: the bundled examples)",
    )

    generate = sub.add_parser("fleet", help="generate a reproducible fleet of synthetic scenarios")
    generate.add_argument("destination", help="a new output directory")
    generate.add_argument("--reader", choices=sorted(fleet.READERS))
    generate.add_argument("--vehicle", choices=sorted(fleet.VEHICLES))
    generate.add_argument("--fault", choices=sorted(fleet.CHALLENGES))

    sub.add_parser("self-test", help="run an in-process loopback smoke test")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return server.run_serve(args)
    if args.command == "validate":
        return validate.run(args.paths)
    if args.command == "fleet":
        try:
            count = fleet.export(args.destination, reader=args.reader, vehicle=args.vehicle, fault=args.fault)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        print(f"Wrote {count} synthetic scenario(s) to {args.destination}")
        return 0
    if args.command == "self-test":
        return server.self_test()
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
