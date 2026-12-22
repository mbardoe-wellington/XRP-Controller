"""Launch the Wellington XRP Driver Station on the laptop."""

import argparse
from pathlib import Path
import sys

APP_VERSION = '0.1.3'


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Wellington XRP Controller')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--legacy', dest='communication_demo', action='store_false',
                       help='use the original fixed-format telemetry dashboard')
    modes.add_argument('--communication-demo', dest='communication_demo', action='store_true',
                       help=argparse.SUPPRESS)
    parser.set_defaults(communication_demo=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    laptop_dir = Path(__file__).resolve().parent / "laptop"
    sys.path.insert(0, str(laptop_dir))
    import xrp_environment as environment

    root, tk_versions = environment.start(APP_VERSION)

    # The controller imports Tkinter and Bleak, so validate them first.
    from xrp_controller import Controller

    controller = Controller(root, app_version=APP_VERSION, tk_versions=tk_versions,
                            communication_demo=args.communication_demo)
    controller.root.mainloop()


if __name__ == "__main__":
    main()
