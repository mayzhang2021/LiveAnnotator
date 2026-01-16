import re
import csv
import os
import pathlib
from typing import List, Iterable
class MatchReplace:
    def __init__(self, match_string, prefix_string):
        self.match_string = match_string
        self.prefix_string = prefix_string

match_replaces = [
    MatchReplace("msgroupstat", ""),
    MatchReplace("qmsset", ""),
    MatchReplace("qmsmv", ""),
    MatchReplace("dpinviset", ""),
    MatchReplace("dpinmv", ""),
    MatchReplace("dpinmi", ""),
    MatchReplace("apu12set", ""),
    MatchReplace("apu12mv", ""),
    MatchReplace("apuset", ""),
    MatchReplace("sp100clamp", ""),
    MatchReplace("sp100mi", ""),
    MatchReplace("sp100set", ""),
    MatchReplace("apumi", ""),
]


def _expand_token(token: str) -> List[int]:
    """
    Convert a single token such as ``APU2``, ``APU2-APU3`` or ``CBIT0-CBIT61``
    into a list of integer channel numbers.

    The function strips any alphabetic prefix, then:
        * if the token contains a hyphen, it expands the inclusive range,
        * otherwise it returns the single integer value.

    Args:
        token: The raw token from the groupset line.

    Returns:
        A list of integers (possibly empty if the token cannot be parsed).
    """
    # Remove surrounding whitespace
    token = token.strip()
    if not token:
        return []

    # Helper to pull the numeric part from something like "APU12" or "CBIT5"
    def _num(part: str) -> int:
        m = re.search(r"\d+", part)
        return int(m.group()) if m else None

    # Range case ---------------------------------------------------------
    if "-" in token:
        start_tok, end_tok = token.split("-", 1)
        start = _num(start_tok)
        end = _num(end_tok)
        if start is None or end is None:
            return []                     # malformed – just skip
        return list(range(start, end + 1))

    # Single token --------------------------------------------------------
    num = _num(token)
    return [num] if num is not None else []



def _parse_groupset_line(line: str) -> Iterable[int]:
    """
    Given a line that contains the keyword `[groupset](cci:1://file:///c:/Users/a0488620/Documents/EmergingTest/Team/AI/demoapi/tests/pytests/grto56/input/EB243500/TM_LIB/tm_subroutines.cpp:185:0-213:1)`,
    return a tuple `[(group_id, [channel_numbers])](cci:1://file:///c:/Users/a0488620/Documents/EmergingTest/Team/AI/demoapi/tests/pytests/grto56/input/EB243500/TM_LIB/tm_subroutines.cpp:185:0-213:1)`.
    The line format is CSV, e.g.:

        998, ef1986.cpp, groupset, 260, VPOS, APU0, APU8, APU16, APU24

    The third column is the literal keyword, the fourth column is the *ID*,
    the fifth column is a human‑readable name (ignored), and everything
    from the sixth column onward describes the channels.
    """
    parts = [p.strip() for p in line.split(",")]
    # Guard against malformed lines
    if len(parts) < 5 or parts[2].lower() != "groupset":
        return None

    try:
        group_id = int(parts[3])                 # the ID after the keyword
    except ValueError:
        return None

    # Everything after the name token (index 4) are channel specs
    channel_tokens = parts[5:] if len(parts) > 5 else []
    channels: List[int] = []
    for tok in channel_tokens:
        channels.extend(_expand_token(tok))

    # Remove duplicates while preserving order
    seen = set()
    uniq_channels = [c for c in channels if not (c in seen or seen.add(c))]
    return group_id, uniq_channels



def create_lookup_from_groupset(
    src_file: str,
    lookup_file: str,
    *,
    placeholder_nameset: bool = True,
    createfile: bool = True,
) -> tuple[bool, str]:
    """
    Scan ``src_file`` for *groupset* lines and optionally write a whitespace‑separated
    lookup table to ``lookup_file``.

    Parameters
    ----------
    src_file : str
        Path to the raw STIM/CSV file that contains the groupset entries.
    lookup_file : str
        Destination file that will contain the generated lookup table (only written
        when ``createfile`` is ``True``).
    placeholder_nameset : bool, optional
        If ``True`` a comment line is emitted for each ``nameset`` occurrence so you
        can later replace it with real data.
    createfile : bool, optional
        When ``False`` the function **does not** create ``lookup_file`` – it only
        returns the lookup table as a string.

    Returns
    -------
    (found_groupset, lookup_str) : tuple[bool, str]
        *found_groupset* – ``True`` if at least one `[groupset](cci:1://file:///c:/Users/a0488620/Documents/EmergingTest/Team/AI/demoapi/stimgen_parser.py:763:0-794:34)` line was found.  
        *lookup_str* – the complete lookup table (the same text that would have been
        written to ``lookup_file``).
    """
    src_path = pathlib.Path(src_file)
    out_path = pathlib.Path(lookup_file)

    found_groupset = False
    lookup_lines: list[str] = []

    # -----------------------------------------------------------------
    # Helper – parse a line that contains a groupset keyword.
    # The private helper `[parse_groupset_line](cci:1://file:///c:/Users/a0488620/Documents/EmergingTest/Team/AI/demoapi/stimgen_parser.py:763:0-794:34)` already exists in this file,
    # so we just reuse it.
    # -----------------------------------------------------------------
    def _handle_line(line: str) -> None:
        nonlocal found_groupset
        # `[_parse_groupset_line](cci:1://file:///c:/Users/a0488620/Documents/EmergingTest/Team/AI/demoapi/stimgen_parser.py:763:0-794:34)` returns ``None`` for non‑groupset lines.
        parsed = _parse_groupset_line(line)          # <- defined later in the file
        if parsed is None:
            # ``nameset`` handling (optional placeholder)
            if placeholder_nameset and "nameset" in line.lower():
                # The placeholder follows the format used by the original code.
                lookup_lines.append("# nameset (to be filled later)")
            return

        found_groupset = True
        group_id, channel_list = parsed
        # Build the line: <group_id> <chan_1> <chan_2> … <chan_N>
        lookup_lines.append(f"{group_id} {' '.join(map(str, channel_list))}")

    # -----------------------------------------------------------------
    # Read the source file line‑by‑line.
    # -----------------------------------------------------------------
    with src_path.open("r", encoding="utf-8", errors="ignore") as fin:
        for raw_line in fin:
            line = raw_line.strip()
            if not line:
                continue
            _handle_line(line)

    # -----------------------------------------------------------------
    # Assemble the final string (the same format the original code wrote).
    # -----------------------------------------------------------------
    lookup_str = "\n".join(lookup_lines) + ("\n" if lookup_lines else "")

    # -----------------------------------------------------------------
    # Optionally write file – this mirrors the old behaviour.
    # -----------------------------------------------------------------
    if createfile:
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(lookup_str, encoding="utf-8")
        except Exception as exc:
            # Preserve the original “return False” semantics for write errors.
            print(f"Error writing lookup file {lookup_file}: {exc}")
            return False, lookup_str

    return found_groupset, lookup_str 


def write_lookup_table(header_files, lookup_file):
    # Initialize dictionaries to store number IDs, channel numbers, and pin definitions
    number_ids = {}
    group_definitions = {}
    pin_definitions = {}
    add_group_info = {}  # to store ADD_GROUP information

    # Parse all the header files
    for header_file in header_files:
        with open(header_file, "r") as f:
            for line in f:
                # Remove comments and strip the line
                line = line.split("//")[0].strip()

                # Check for PIN_NOSITE_DEF and PIN_DEFINITION
                if "PIN_NOSITE_DEF" in line or "PIN_DEFINITION" in line:
                    parts = line.split("(")[1].split(")")[0].split(", ")
                    try:
                        number_id = int(parts[1])
                        channel_number = int(parts[2])
                        # Store the number ID and channel number in the dictionary
                        number_ids[number_id] = channel_number
                        pin_definitions[parts[0]] = channel_number
                    except (ValueError, IndexError):
                        # Skip lines that don't match the expected format
                        continue

                # Check for GROUP_DEFINITION
                elif "GROUP_DEFINITION" in line:
                    # Extract the group name and number ID
                    parts = line.split("(")[1].split(")")[0].split(", ")
                    group_name = parts[0].strip('"')
                    try:
                        number_id = int(parts[1])
                        # Store the group name and number ID in the dictionary
                        group_definitions[group_name] = number_id
                    except (ValueError, IndexError):
                        # Skip lines that don't match the expected format
                        continue

                # Check for ADD_GROUP
                elif "ADD_GROUP" in line:
                    # Extract the group name and the list of arguments
                    parts = line.split("(")[1].split(")")[0].split(", ")
                    group_name = parts[0].strip('"')
                    # Store the ADD_GROUP information
                    add_group_info[group_name] = parts

    # Construct the ID to channel relationships
    relationships = []
    for number_id, channel_number in number_ids.items():
        relationships.append(f"{number_id} {channel_number}")
    for pin_name, channel_number in pin_definitions.items():
        relationships.append(f"{pin_name} {channel_number}")

    # Handle ADD_GROUP information
    for group_name, parts in add_group_info.items():
        group_channel_numbers = set()
        for part in parts[
            3:
        ]:  # skip the first three parts (group name, "", and group name)
            part = part.strip('"')
            if part in pin_definitions:
                group_channel_numbers.add(pin_definitions[part])
        if group_channel_numbers:
            relationships.append(
                f"{group_name} {' '.join(map(str, sorted(group_channel_numbers)))}"
            )
        if group_name in group_definitions:
            number_id = group_definitions[group_name]
            relationships.append(
                f"{number_id} {' '.join(map(str, sorted(group_channel_numbers)))}"
            )

    # Write the constructed relationships to the lookup file
    with open(lookup_file, "w") as f:
        for relationship in relationships:
            f.write(relationship + "\n")


def write_annotated_stim_file(file_name, match_replaces, lookup_file, output_path):
    # Create a dictionary to store the lookup values
    lookup_values = {}
    with open(lookup_file, "r") as f:
        for line in f:
            parts = line.strip().split()
            key = parts[0]
            values = parts[1:]  # Get all values except the key
            lookup_values[key] = values

    # Read the original file and apply replacements
    annotated_lines = []
    with open(file_name, "r") as f:
        for line in f:
            parts = line.strip().split(", ")
            match_found = False
            for match_replace in match_replaces:
                if match_replace.match_string in parts:
                    index = parts.index(match_replace.match_string)
                    if index + 1 < len(parts):
                        value = parts[index + 1]
                        if value in lookup_values:
                            values = lookup_values[value]
                            for v in values:
                                new_parts = parts.copy()
                                new_parts[index + 1] = match_replace.prefix_string + v
                                annotated_lines.append(", ".join(new_parts) + "\n")
                            match_found = True
            if not match_found:
                # If no matches are found, add the original line
                annotated_lines.append(line)

    # Write the annotated lines to a new file
    file_name, file_extension = os.path.splitext(file_name)
    annotated_file_path = os.path.join(output_path, f"{file_name}_annotated.txt")
    
    with open(annotated_file_path, "w") as f:
        for line in annotated_lines:
            f.write(line)

