def create_lookup_table(header_file, lookup_file):
    # Clear the content of the lookup file
    with open(lookup_file, 'w') as f:
        pass

    # Initialize dictionaries to store number IDs and channel numbers
    number_ids = {}
    group_definitions = {}
    pin_definitions = {}

    # Parse the header file
    with open(header_file, 'r') as f:
        for line in f:
            # Remove comments and strip the line
            line = line.split('//')[0].strip()

            # Check for PIN_NOSITE_DEF and PIN_DEFINITION
            if 'PIN_NOSITE_DEF' in line or 'PIN_DEFINITION' in line:
                # Extract the number ID and channel number
                parts = line.split('(')[1].split(')')[0].split(', ')
                number_id = int(parts[1])
                channel_number = int(parts[2])
                # Add the number ID and channel number to the lookup table
                with open(lookup_file, 'a') as f:
                    f.write(f'{number_id} {channel_number}\n')
                # Store the number ID and channel number in the dictionary
                number_ids[number_id] = channel_number
                pin_definitions[parts[0]] = channel_number

            # Check for GROUP_DEFINITION
            elif 'GROUP_DEFINITION' in line:
                # Extract the group name and number ID
                parts = line.split('(')[1].split(')')[0].split(', ')
                group_name = parts[0].strip('"')
                number_id = int(parts[1])
                # Store the group name and number ID in the dictionary
                group_definitions[group_name] = number_id

            # Check for ADD_GROUP
            elif 'ADD_GROUP' in line:
                # Extract the group name and the list of arguments
                parts = line.split('(')[1].split(')')[0].split(', ')
                group_name = parts[0].strip('"')
                arguments = []
                for part in parts:
                    if part.strip('"') in pin_definitions:
                        arguments.append(part.strip('"'))
                # Get the number ID of the group
                group_number_id = group_definitions.get(group_name)
                if group_number_id:
                    # Get the channel numbers of the arguments
                    channel_numbers = [pin_definitions[arg] for arg in arguments]
                    # Add the group number ID and channel numbers to the lookup table
                    if channel_numbers:
                        with open(lookup_file, 'a') as f:
                            f.write(f'{group_number_id} {" ".join(map(str, channel_numbers))}\n')

# Example usage
#create_lookup_table('THS_pinmap.txt', 'THS_lookup.txt')


class MatchReplace:
    def __init__(self, match_string, prefix_string):
        self.match_string = match_string
        self.prefix_string = prefix_string

def annotate_ths_stim_file(file_name, match_replaces, lookup_file)  :
    # Create a dictionary to store the lookup values
    lookup_values = {}
    with open(lookup_file, 'r') as f:
        for line in f:
            parts = line.strip().split()
            lookup_values[parts[0]] = parts[1]

    # Read the original file and apply replacements
    annotated_lines = []
    with open(file_name, 'r') as f:
        for line in f:
            parts = line.strip().split(', ')
            for match_replace in match_replaces:
                if match_replace.match_string in parts:
                    index = parts.index(match_replace.match_string)
                    if index + 1 < len(parts):
                        value = parts[index + 1]
                        if value in lookup_values:
                            parts[index + 1] = match_replace.prefix_string + lookup_values[value]
            annotated_lines.append(', '.join(parts) + '\n')

    # Write the annotated lines to a new file
    filename, file_extension = file_name.split('.')
    annotated_filename = f'{filename}_annotated.{file_extension}'
    with open(annotated_filename, 'w') as f:
        for line in annotated_lines:
            f.write(line)

def annotate_ths_stim_file2(file_name, match_replaces, lookup_file):
    # Create a dictionary to store the lookup values
    lookup_values = {}
    with open(lookup_file, 'r') as f:
        for line in f:
            parts = line.strip().split()
            key = parts[0]
            values = parts[1:]  # Get all values except the key
            lookup_values[key] = values

    # Read the original file and apply replacements
    annotated_lines = []
    with open(file_name, 'r') as f:
        for line in f:
            parts = line.strip().split(', ')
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
                                annotated_lines.append(', '.join(new_parts) + '\n')
                            match_found = True
            if not match_found:
                # If no matches are found, add the original line
                annotated_lines.append(line)

    # Write the annotated lines to a new file
    filename, file_extension = file_name.split('.')
    annotated_filename = f'{filename}_annotated.{file_extension}'
    with open(annotated_filename, 'w') as f:
        for line in annotated_lines:
            f.write(line)


# Example usage
create_lookup_table('THS_pinmap.txt', 'THS_lookup.txt')
match_replaces = [MatchReplace('cbitopen', ''),MatchReplace('cbitclose', ''),MatchReplace('msgroupstat', ''),MatchReplace('qmsset', ''),MatchReplace('dpinviset', ''),MatchReplace('dpinmv', ''),MatchReplace('apu12set', ''),MatchReplace('apu12mv', ''), MatchReplace('sp100clamp', ''), MatchReplace('sp100set', ''), MatchReplace('apumi', '')]
annotate_ths_stim_file2('THS_STIM.txt', match_replaces, 'THS_lookup.txt')
