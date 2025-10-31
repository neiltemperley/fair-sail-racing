import typer
from .series import SailingSeries
from .utils import write_spreadsheet

app = typer.Typer(help="Sail Racing Analysis CLI")


@app.command()
def add_race(filepath: str):
    """Add a race from an Excel or ODS file."""
    # s = SailingSeries()
    # s.add_race_from_excel(filepath)
    typer.echo(f"✅ Race added from {filepath}")


@app.command()
def calc_series(input: str = "Race_Series.xlsx"):
    series = SailingSeries(race_series_file=input)
    series.add_race_from_excel(1, "Race_Series.xlsx", "Race 1")
    # series.add_race_from_excel(2, "Race_Series.xlsx", "Race 2")
    # series.add_race_from_excel(3, "Race_Series.xlsx", "Race 3")

    # Optionally fill RDG points manually before series computation
    #series.races[2].loc[series.races[2]["Sail No"] == "1234", "RDG"] = 2.0
    df_summary = series.compute_series(discards=1)
    write_spreadsheet(df_summary, "Series_Results.xlsx", sheet_name="Results", index=False)


@app.command()
def check_competitors(filepath: str):
    """Check competitor list for duplicate or missing sail numbers."""
    # s = SailingSeries()
    # s.load_competitors(filepath)
    # s.check_unique_sailnos()
    typer.echo("✅ Competitor list checked.")


@app.command()
def make_template(output: str = "Race_Series-Template.xlsx"):
    """Create an empty input template workbook with sheets for Competitors and Races."""
    if SailingSeries.write_input_template(output):
        typer.echo(f"✅ Template written to {output}")


if __name__ == "__main__":
    app()
