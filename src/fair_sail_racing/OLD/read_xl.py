import sys
import logging
from datetime import datetime, timedelta
import pandas as pd
#from typing import Optional, cast
from fair_sail_racing.main import Boat, Race, RaceResult, Event  # Adjust based on your package structure

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter(
    '%(levelname)-8s:%(name)-22s:%(lineno)4d: %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# e.g. logger.debug("var = \"{}\"".format(var), stack_info=True)
# logger.info("Array = {}".format(pformat(array)))
# ##############################################################

data_filename = "zboat_data.ods"


# Read the Excel file
def read_xl():
    # df = pd.read_excel("zboat_data01.xlsx", sheet_name="Race Data", engine="openpyxl")
    # print(df.head())  # View the first few rows
    # # Open Office Calc
    # df = pd.read_excel("boat_data.ods", engine="odf")  # ODF engine required

    df_boats = pd.read_excel(data_filename,
                             sheet_name="Boat Info",
                             engine="odf")  #
    df_races = pd.read_excel(
        data_filename, sheet_name="Race Data",
        engine="odf")  # "Boat Name", row["Race ID"], row["Finish Time"]
    df_info = pd.read_excel(
        data_filename, sheet_name="Race Info",
        engine="odf")  # Race ID, St_IDarfrom datetime import datetime

    # Convert time only column (assuming it's named 'Finish Time')
    df_races['Finish Time'] = pd.to_datetime(
        df_races['Finish Time'], format='%H:%M:%S').apply(
            lambda t: t.replace(year=2025, month=1, day=1))
    df_info['Start Time'] = pd.to_datetime(
        df_info['Start Time'], format='%H:%M:%S').apply(
            lambda t: t.replace(year=2025, month=1, day=1))

    #df_races["Finish Time"] = pd.to_datetime(df_races["Finish Time"])  # Convert to datetime
    # df_race["Handicap"] = df_race["Handicap"].astype(float)  # Ensure handicap is numeric
    #df_info["Start Time"] = pd.to_datetime(df_info["Start Time"])

    # Merge both sheets on Race ID to get Start Time for each race
    df = df_races.merge(df_info, on="Race ID", how="left")

    #logger.debug("df_boats \t= \n{}".format(df_boats))
    #logger.debug("df_races[Finish Time] \t= \n{}".format(df_races["Finish Time"]))
    print(df.head())
    print(df.dtypes)  # Check types

    unique_races = df['Race ID'].unique().tolist(
    )  # list of unique Race IDs from Race IDs column
    logger.debug("unique_races \t= \"{}\"".format(unique_races))

    # race_id_to_filter = unique_races[2]
    # # Extract all rows where 'Race ID' matches the given value
    # filtered_df = df[df['Race ID'] == race_id_to_filter]
    # logger.debug("filtered_df \t= \"{}\"".format(filtered_df))

    # result_df = filtered_df[filtered_df['Boat Name'] == "Boat A"]
    # logger.debug("result_df \t= \"{}\"".format(result_df))

    # with pd.ExcelWriter("zboat_data02.xlsx", engine="openpyxl", mode="a") as writer:
    #     df.to_excel(writer, sheet_name="Corrected Times", index=False)

    fleet: list[Boat] = []
    for name in df_boats["Boat Name"]:
        sail_number = df_boats.loc[df_boats['Boat Name'] == name,
                                   'Sail Number'].iloc[0]
        fleet.append(Boat(name, sail_number, 1.0))
    logger.debug("fleet \t= \"{}\"".format(fleet))

    # Create event with races
    event = Event("Summer Regatta")
    # races = []
    for race_id in unique_races:
        if not df_info[df_info['Race ID'] == race_id].empty:
            start_time = df_info.loc[df_info['Race ID'] == race_id,
                                     'Start Time'].iloc[0]
            # logger.debug(f"Start Time for Race ID {race_id}: {start_time}")
            race = Race(f"Race {race_id:.0f}", race_id, event,
                        start_time.strftime('%Y-%m-%d'),
                        start_time.strftime('%H:%M:%S'))
            # races.append(race)
            event.add_race(race)
        else:
            logger.error(f"No start time found for Race ID {race_id}")

    for race in event.races:
        ridfdf = df_races[df_races['Race ID'] == race.race_id]  #
        for boat in fleet:
            if not ridfdf[ridfdf['Boat Name'] == boat.name].empty:
                finish_time = ridfdf.loc[ridfdf['Boat Name'] == boat.name,
                                         'Finish Time'].iloc[0]
                race.record_result(boat, finish_time.strftime('%H:%M:%S'))
                race.calc_race_performances()
            else:
                logger.error(
                    "No finish time found for Boat Name \"{}\" in Race ID {}".
                    format(boat.name, race.race_id))

    # logger.debug("races \t= \"{}\"".format(event.races))
    # logger.debug("event.races[0].results \t= \"{}\"".format(event.races[0].results))

    dfw = event.races_to_excel_pandas()

    # This doesn't work:
    # with pd.ExcelWriter("z" + data_filename, engine="odf", mode="w") as writer:
    #     df.to_excel(writer, sheet_name="Corrected Times", index=False)
    with pd.ExcelWriter("zxl_test.xlsx", engine="openpyxl",
                        mode="w") as writer:
        dfw.to_excel(writer, sheet_name="Processed Results", index=False)


# from odf.opendocument import OpenDocumentSpreadsheet
# from odf.table import TableRow, TableCell
# from odf.text import P

# def append_to_ods(filename, new_data):
#     # Load the existing ODS file
#     doc = OpenDocumentSpreadsheet(filename=filename)

#     # Get the first sheet (you can modify to choose other sheets if needed)
#     sheet = doc.spreadsheet.getElementsByType(Table)[0]

#     # Iterate over the new data and create new rows and cells
#     for row_data in new_data:
#         row = TableRow()
#         for cell_data in row_data:
#             cell = TableCell()
#             p = P(text=str(cell_data))  # Create a paragraph inside the cell
#             cell.addElement(p)
#             row.addElement(cell)
#         sheet.addElement(row)  # Add the row to the sheet

#     # Save the updated ODS file (overwrite or save with a new name)
#     doc.save("updated_" + filename)

# # Sample new data to append
# new_data = [
#     [2, 'Boat F', '2024-02-16 15:30', 1.04],
#     [2, 'Boat G', '2024-02-16 15:40', 1.06]
# ]

# # Append to the ODS file
# append_to_ods("race_results.ods", new_data)

if __name__ == "__main__":
    read_xl()
