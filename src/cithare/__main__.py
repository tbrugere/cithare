from cithare import get_argument_parser, main


def run() -> None:
    """Entry point of the `cithare` command (see pyproject.toml)."""
    parser = get_argument_parser()
    arguments = parser.parse_args()
    main(arguments.output, arguments.config, arguments.leftmost)


if __name__ == "__main__":
    run()
