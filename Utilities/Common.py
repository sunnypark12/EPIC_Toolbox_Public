"""Argument and saving helpers shared by the converters."""

from pathlib import Path


def add_output_arguments(parser, **kwargs):
    parser.add_argument("-o", "--output", help="CSV file to write", **kwargs)
    parser.add_argument("--overwrite", action="store_true", help="replace the output if it exists")


def check_output(output, overwrite, inputs=()):
    """Stop before any work if the output would replace an input or an existing file."""
    output = Path(output)
    if any(output.resolve() == Path(p).resolve() for p in inputs):
        raise SystemExit(f"Output is the same file as the input: {output}")
    if output.exists() and not overwrite:
        raise SystemExit(f"Output already exists: {output} (use --overwrite to replace it)")
    return output


def save_csv(df, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output, index=False)
    print(f"Saved {len(df)} rows to {output}")
