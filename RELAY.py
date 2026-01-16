import re
class RELAY:
    def __init__(self, resource, channel, state):
        self.resource = resource
        self.channel = channel
        self.state = state

    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, state={self.state}"
 
def Relay_parse_364(file_name, line_number, items_list):
    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number:
                    columns = line.strip().split(', ')
                    if "cbitclose" in columns:
                        state = "CLOSED"
                        channels = [f"CBIT{channel}" for channel in columns[columns.index("cbitclose") + 1:] if channel != "-1"]
                    elif "cbitopen" in columns:
                        state = "OPEN"
                        channels = [f"CBIT{channel}" for channel in columns[columns.index("cbitopen") + 1:] if channel != "-1"]
                    else:
                        continue
                    resource = "CBIT"
                    for channel in channels:
                        existing_relay = next((relay for relay in items_list if relay.channel == channel), None)
                        if existing_relay:
                            existing_relay.state = state
                        else:
                            items_list.append(RELAY(resource, channel, state))
    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

def Relay_parse_364_2(file_name, line_number, items_list, lookup_file):
    try:
        # Load the lookup table from the file
        with open(lookup_file, 'r') as f:
            lookup_table = {}
            for line in f:
                columns = line.strip().split()
                group = columns[0]
                channels = columns[1:]
                lookup_table[group] = channels

        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number:
                    columns = line.strip().split(', ')
                    if "cbitclose" in columns:
                        state = "CLOSED"
                        channels = columns[columns.index("cbitclose") + 1:]
                        channels = [channel for channel in channels if channel != "-1"]
                        channels = [f"CBIT{channel}" for channel in channels]
                    elif "cbitopen" in columns:
                        state = "OPEN"
                        channels = columns[columns.index("cbitopen") + 1:]
                        channels = [channel for channel in channels if channel != "-1"]
                        channels = [f"CBIT{channel}" for channel in channels]
                    else:
                        continue
                    resource = "CBIT"

                    # Handle group channels
                    expanded_channels = []
                    for channel in channels:
                        if channel in lookup_table:
                            expanded_channels.extend(lookup_table[channel])
                        else:
                            expanded_channels.append(channel)

                    # Update existing channels or add new ones
                    for channel in expanded_channels:
                        existing_relay = next((relay for relay in items_list if relay.channel == channel), None)
                        if existing_relay:
                            existing_relay.state = state
                        else:
                            items_list.append(RELAY(resource, channel, state))

    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

def expand_group_channels(items_list, lookup_file):
    """
    Expand group channels in the items_list based on the lookup_file.
    
    Args:
    - items_list (list): The list of items to be expanded.
    - lookup_file (str): The path to the lookup file.
    """
    
    # Create a dictionary to store the group mappings from the lookup file
    group_mappings = {}
    
    # Load the group mappings from the lookup file
    with open(lookup_file, 'r') as f:
        for line in f:
            columns = line.strip().split()
            group = columns[0]
            channels = columns[1:]
            group_mappings[group] = channels
    
    # Initialize an empty list to store the expanded items
    expanded_items = []
    
    # Iterate through each item in the items_list
    for item in items_list:
        # Check if the item's channel is a group
        if item.channel in group_mappings:
            # If it's a group, expand it into individual channels
            for channel in group_mappings[item.channel]:
                # Create a new item for each channel and add it to the expanded_items list
                expanded_items.append(RELAY(item.resource, channel, item.state))
        else:
            # If it's not a group, add the item to the expanded_items list as is
            expanded_items.append(item)
    
    # Replace the original items_list with the expanded_items list
    items_list.clear()
    items_list.extend(expanded_items)
    
def print_cbit_rows(file_path, row_limit):
    """
    Prints rows from a txt file that contain the keyword 'CBIT' up to a specified row number.
    
    Args:
    - file_path (str): The path to the txt file.
    - row_limit (int): The maximum row number to read up to.
    """
    try:
        with open(file_path, 'r') as f:
            for i, row in enumerate(f, start=1):
                if i > row_limit:
                    break
                if 'CBIT' in row.upper():
                    print(f"Row {i}: {row.strip()}")
    except FileNotFoundError:
        print(f"File not found: {file_path}")
            
def update_channels(items_list, lookup_table_file):
    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) == 2:  # Check if the line has two columns
                channel, new_channel = columns
                lookup_table[channel] = new_channel

    # Iterate through each item in the list and update the channel
    for item in items_list:
        if item.channel in lookup_table:
            new_channel_name = lookup_table[item.channel]
            item.channel = f"{new_channel_name}"
