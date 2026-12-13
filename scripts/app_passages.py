"""Apply reviewed display corrections without editing frozen training or evaluation inputs."""


def app_text(row):
    text = row["text"]
    # DailyMed Table 3: a stray replacement character occupies the last empty
    # cell on the Respiratory System heading row, before the first data row.
    # https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=9a74ea97-1c00-4d96-a06f-81c183943dc6
    if (row["set_id"] == "9a74ea97-1c00-4d96-a06f-81c183943dc6"
            and row["medicine_id"] == "clonazepam" and row["section"] == "side_effects"
            and row["chunk_index"] == 5 and "table" in row["flags"]):
        text = text.replace("Respiratory System \ufffd Upper Respiratory Tract Infection†",
                            "Respiratory System Upper Respiratory Tract Infection†", 1)
    if "\ufffd" in text:
        raise ValueError(f"Review damaged source text in {row['id']} before packaging")
    return text
