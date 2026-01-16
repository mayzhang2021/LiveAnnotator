import re


class UPD:
    def __init__(self, resource, channel, mode, force_value, vrange, irange, connection):
        self.resource = resource
        self.channel = channel
        self.mode = mode
        self.force_value = force_value
        self.vrange = vrange
        self.irange = irange
        self.connection = connection

    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, mode={self.mode}, force_value={self.force_value}, vrange={self.vrange}, irange={self.irange}, connection={self.connection}"
class HSD:
    def __init__(self, resource, channel, mode, force_value, vrange, irange):
        self.resource = resource
        self.channel = channel
        self.mode = mode
        self.force_value = force_value
        self.vrange = vrange
        self.irange = irange

    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, mode={self.mode}, force_value={self.force_value}, vrange={self.vrange}, irange={self.irange}"

class RELAY:
    def __init__(self, resource, channel, state):
        self.resource = resource
        self.channel = channel
        self.state = state

    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, state={self.state}"
class SPMB:
    def __init__(self, resource, channel, subchannel, mode, connection):
        self.resource = resource
        self.channel = channel
        self.subchannel = subchannel
        self.mode = mode
        self.connection = connection
    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, subchannel={self.subchannel}, mode={self.mode}, connection={self.connection}"
class APU:
    def __init__(self, resource, channel, mode, force_value, vrange, irange, connection):
        self.resource = resource
        self.channel = channel
        self.mode = mode
        self.force_value = force_value
        self.vrange = vrange
        self.irange = irange
        self.connection = connection
    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, mode={self.mode}, force_value={self.force_value}, vrange={self.vrange}, irange={self.irange}, connection={self.connection}"
class SPU:
    def __init__(self, resource, channel, mode, force_value, vrange, irange, connection, output):
        self.resource = resource
        self.channel = channel
        self.mode = mode
        self.force_value = force_value
        self.vrange = vrange
        self.irange = irange
        self.connection = connection
        self.output = output
    def __str__(self):
        return f"resource={self.resource}, channel={self.channel}, mode={self.mode}, force_value={self.force_value}, vrange={self.vrange}, irange={self.irange}, connection={self.connection}, output={self.output}"

def remove_after_underscore(s):
    return s.split("_")[0]
 
def check_aliases(channel_name, lookup_table_file, items_list):
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) == 2:  # Check if the line has two columns
                channel, new_channel = columns
                lookup_table[channel] = new_channel
    channel_number = int(lookup_table[channel_name])

    # if channel_name == "UP_REFHP": #debug
    #     print("UP_REFHP")
    for item in items_list:
            existing_channel_number = int(lookup_table[item.channel])
            if existing_channel_number == channel_number: #UP_REFHP -> 34 as well
                alias = item.channel #for debug
                return item.channel
    
    else:
        return channel_name
    
def upd64_parse(file_name, line_number, lookup_table_file):
    items_list = []

    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) > 1:  # Check if the line has more than one column
                group_name = columns[0]
                channel_names = columns[1:]
                lookup_table[group_name] = channel_names
            else:
                channel_name = columns[0]
                channel_number = None  # You can add the channel number if needed
                lookup_table[channel_name] = [channel_name]  # Map individual channel name to itself

    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number and "upd64viset" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        # Extract the values after the channels
                        #values = re.findall(r'([a-zA-Z0-9_]+)', line[match.end():])
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "UPD64"
                        mode = values[0]
                        force_value = int(values[1]) if values[1].isdigit() else values[1]
                        vrange = values[2]
                        irange = values[3]
                        connection = values[4]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_upd = next((upd for upd in items_list if upd.channel == channel_name), None)
                                        if existing_upd:
                                            existing_upd.mode = mode
                                            existing_upd.force_value = force_value
                                            existing_upd.vrange = vrange
                                            existing_upd.irange = irange
                                            existing_upd.connection = connection
                                        else:
                                            items_list.append(UPD(resource, channel_name, mode, force_value, vrange, irange, connection))
                                else:
                                    channel = check_aliases(channel, lookup_table_file, items_list) #check for aliases
                                    # Add or update individual channel name
                                    existing_upd = next((upd for upd in items_list if upd.channel == channel), None)
                                    if existing_upd:
                                        existing_upd.mode = mode
                                        existing_upd.force_value = force_value
                                        existing_upd.vrange = vrange
                                        existing_upd.irange = irange
                                        existing_upd.connection = connection
                                    else:
                                        items_list.append(UPD(resource, channel, mode, force_value, vrange, irange, connection))
                if i <= line_number and "upd64mv" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "UPD64"
                        mode = "MV"
                        vrange = values[0]
                        irange = values[1]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_upd = next((upd for upd in items_list if upd.channel == channel_name), None)
                                        if existing_upd:
                                            existing_upd.mode = mode
                                            existing_upd.force_value = None
                                            existing_upd.vrange = vrange
                                            existing_upd.irange = None
                                        else:
                                            items_list.append(UPD(resource, channel_name, mode, force_value, vrange, irange))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_upd = next((upd for upd in items_list if upd.channel == channel), None)
                                    if existing_upd:
                                        existing_upd.mode = mode
                                        existing_upd.force_value = None
                                        existing_upd.vrange = vrange
                                        existing_upd.irange = irange
                                    else:
                                        items_list.append(UPD(resource, channel, mode, force_value, vrange, irange))
                if i <= line_number and "upd64mi" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "UPD64"
                        mode = "MI"
                        vrange = values[0]
                        irange = values[1]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_upd = next((upd for upd in items_list if upd.channel == channel_name), None)
                                        if existing_upd:
                                            existing_upd.mode = mode
                                            existing_upd.force_value = None
                                            existing_upd.vrange = vrange
                                            existing_upd.irange = None
                                        else:
                                            items_list.append(UPD(resource, channel_name, mode, force_value, vrange, irange))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_upd = next((upd for upd in items_list if upd.channel == channel), None)
                                    if existing_upd:
                                        existing_upd.mode = mode
                                        existing_upd.force_value = None
                                        existing_upd.vrange = vrange
                                        existing_upd.irange = irange
                                    else:
                                        items_list.append(UPD(resource, channel, mode, force_value, vrange, irange))
    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

    return items_list

def hsd32_parse(file_name, line_number, lookup_table_file):
    items_list = []

    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) > 1:  # Check if the line has more than one column
                group_name = columns[0]
                channel_names = columns[1:]
                lookup_table[group_name] = channel_names
            else:
                channel_name = columns[0]
                channel_number = None  # You can add the channel number if needed
                lookup_table[channel_name] = [channel_name]  # Map individual channel name to itself

    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number and "hsd32viset" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        # Extract the values after the channels
                        #values = re.findall(r'([a-zA-Z0-9_]+)', line[match.end():])
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "HSD32"
                        mode = values[0]
                        force_value = int(values[1]) if values[1].isdigit() else values[1]
                        vrange = values[2]
                        irange = values[3]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_hsd = next((hsd for hsd in items_list if hsd.channel == channel_name), None)
                                        if existing_hsd:
                                            existing_hsd.mode = mode
                                            existing_hsd.force_value = force_value
                                            existing_hsd.vrange = vrange
                                            existing_hsd.irange = irange
                                        else:
                                            items_list.append(HSD(resource, channel_name, mode, force_value, vrange, irange))
                                else:
                                    channel = check_aliases(channel, lookup_table_file, items_list) #check for aliases
                                    # Add or update individual channel name
                                    existing_hsd = next((hsd for hsd in items_list if hsd.channel == channel), None)
                                    if existing_hsd:
                                        existing_hsd.mode = mode
                                        existing_hsd.force_value = force_value
                                        existing_hsd.vrange = vrange
                                        existing_hsd.irange = irange
                                    else:
                                        items_list.append(HSD(resource, channel, mode, force_value, vrange, irange))
                if i <= line_number and "hsd32mv" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "HSD32"
                        mode = "MV"
                        vrange = values[0]
                        irange = values[1]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_hsd = next((hsd for hsd in items_list if hsd.channel == channel_name), None)
                                        if existing_hsd:
                                            existing_hsd.mode = mode
                                            existing_hsd.force_value = None
                                            existing_hsd.vrange = vrange
                                            existing_hsd.irange = None
                                        else:
                                            items_list.append(HSD(resource, channel_name, mode, force_value, vrange, irange))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_hsd = next((hsd for hsd in items_list if hsd.channel == channel), None)
                                    if existing_hsd:
                                        existing_hsd.mode = mode
                                        existing_hsd.force_value = None
                                        existing_hsd.vrange = vrange
                                        existing_hsd.irange = irange
                                    else:
                                        items_list.append(HSD(resource, channel, mode, force_value, vrange, irange))
                if i <= line_number and "hsd32mi" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "HSD32"
                        mode = "MI"
                        vrange = values[0]
                        irange = values[1]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_hsd = next((hsd for hsd in items_list if hsd.channel == channel_name), None)
                                        if existing_hsd:
                                            existing_hsd.mode = mode
                                            existing_hsd.force_value = None
                                            existing_hsd.vrange = vrange
                                            existing_hsd.irange = None
                                        else:
                                            items_list.append(HSD(resource, channel_name, mode, force_value, vrange, irange))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_hsd = next((hsd for hsd in items_list if hsd.channel == channel), None)
                                    if existing_hsd:
                                        existing_hsd.mode = mode
                                        existing_hsd.force_value = None
                                        existing_hsd.vrange = vrange
                                        existing_hsd.irange = irange
                                    else:
                                        items_list.append(HSD(resource, channel, mode, force_value, vrange, irange))
    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

    return items_list

def relay_parse(file_name, line_number, lookup_table_file):
    items_list = []
    ExtCbit = 0
    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) > 1:  # Check if the line has more than one column
                group_name = columns[0]
                channel_names = columns[1:]
                lookup_table[group_name] = channel_names
            else:
                channel_name = columns[0]
                lookup_table[channel_name] = [channel_name]  # Map individual channel name to itself

    # Iterate through each line in the file
    with open(file_name, 'r') as file:
        for i, line in enumerate(file, start=1):
            if i <= line_number:
                # Check for cbuclose and cbuopen keywords
                if "cbuclose" in line:
                    state, ExtCbit = "CLOSED", 0
                elif "cbuopen" in line:
                    state, ExtCbit = "OPEN", 0
                elif "CBit.Open" in line:
                    state, ExtCbit = "OPEN", 1
                elif "CBit.Close" in line:
                    state, ExtCbit = "CLOSED", 1
                else:
                    continue

                # Extract the channel name from the line
                match = re.search(r'"([^"]+)"', line)
                if match:
                    channel = match.group(1)

                    # Check if the channel is a group or an individual channel
                    if channel in lookup_table:
                        if len(lookup_table[channel]) > 1:  # Check if it's a group name
                            # Add or update individual channel names
                            for channel_name in lookup_table[channel]:
                                channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                existing_relay = next((relay for relay in items_list if relay.channel == channel_name), None)
                                if existing_relay:
                                    existing_relay.state = state
                                else:
                                    items_list.append(RELAY("CBU", channel_name, state))
                        else:
                            # Add or update individual channel name
                            channel = check_aliases(channel, lookup_table_file, items_list)
                            existing_relay = next((relay for relay in items_list if relay.channel == channel), None)
                            if existing_relay:
                                existing_relay.state = state
                            else:
                                items_list.append(RELAY("CBU", channel, state))
                    elif ExtCbit ==1:
                        existing_relay = next((relay for relay in items_list if relay.channel == channel), None)
                        if existing_relay:
                            existing_relay.state = state
                        else:
                            items_list.append(RELAY("ExtCbit", channel, state))
                        

    return items_list

def spmb2112_parse(file_name, line_number, lookup_table_file):
    items_list = []
    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) > 1:  # Check if the line has more than one column
                group_name = columns[0]
                channel_names = columns[1:]
                lookup_table[group_name] = channel_names
            else:
                channel_name = columns[0]
                channel_number = None  # You can add the channel number if needed
                lookup_table[channel_name] = [channel_name]  # Map individual channel name to itself

    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number and "spmb2112on" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        # Extract the values after the channels
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "SPMB"
                        mode = "ON"
                        subchannel = re.search(r'\d+$', values[0]).group()
                        connection = values[0]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_spmb = next((spmb for spmb in items_list if spmb.channel == channel_name), None)
                                        if existing_spmb:
                                            existing_spmb.mode = mode
                                            existing_spmb.connection = connection
                                            existing_spmb.subchannel = subchannel
                                        else:
                                            items_list.append(SPMB(resource, channel_name, subchannel, mode, connection))
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_spmb = next((spmb for spmb in items_list if spmb.channel == channel), None)
                                    if existing_spmb:
                                        existing_spmb.mode = mode
                                        existing_spmb.connection = connection
                                        existing_spmb.subchannel = subchannel
                                    else:
                                        items_list.append(SPMB(resource, channel, subchannel, mode, connection))               
                if i <= line_number and "spmb2112off" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        # Extract the values after the channels
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "SPMB"
                        mode = "OFF"
                        subchannel = re.search(r'\d+$', values[0]).group()
                        connection = values[0]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_spmb = next((spmb for spmb in items_list if spmb.channel == channel_name), None)
                                        if existing_spmb:
                                            existing_spmb.mode = mode
                                            existing_spmb.connection = connection
                                            existing_spmb.subchannel = subchannel
                                        else:
                                            items_list.append(SPMB(resource, channel_name, subchannel, mode, connection))
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_spmb = next((spmb for spmb in items_list if spmb.channel == channel), None)
                                    if existing_spmb:
                                        existing_spmb.mode = mode
                                        existing_spmb.connection = connection
                                        existing_spmb.subchannel = subchannel
                                    else:
                                        items_list.append(SPMB(resource, channel, subchannel, mode, connection))               

    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

    return items_list                
 
def apu32_parse(file_name, line_number, lookup_table_file):
    items_list = []

    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) > 1:  # Check if the line has more than one column
                group_name = columns[0]
                channel_names = columns[1:]
                lookup_table[group_name] = channel_names
            else:
                channel_name = columns[0]
                channel_number = None  # You can add the channel number if needed
                lookup_table[channel_name] = [channel_name]  # Map individual channel name to itself

    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number and "apu32set" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        # Extract the values after the channels
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "APU32"
                        mode = values[0]
                        force_value = values[1]
                        vrange = values[2]
                        irange = values[3]
                        connection = values[4]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_apu = next((apu for apu in items_list if apu.channel == channel_name), None)
                                        if existing_apu:
                                            existing_apu.mode = mode
                                            existing_apu.force_value = force_value
                                            existing_apu.vrange = vrange
                                            existing_apu.irange = irange
                                            existing_apu.connection = connection
                                        else:
                                            items_list.append(APU(resource, channel_name, mode, force_value, vrange, irange, connection))
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_apu = next((apu for apu in items_list if apu.channel == channel), None)
                                    if existing_apu:
                                        existing_apu.mode = mode
                                        existing_apu.force_value = force_value
                                        existing_apu.vrange = vrange
                                        existing_apu.irange = irange
                                        existing_apu.connection = connection
                                    else:
                                        items_list.append(APU(resource, channel, mode, force_value, vrange, irange, connection))
                if i <= line_number and "apu32mv" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "APU32"
                        mode = "MV"
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_apu = next((apu for apu in items_list if apu.channel == channel_name), None)
                                        if existing_apu:
                                            existing_apu.mode = mode
                                            existing_apu.force_value = None
                                            existing_apu.vrange = None
                                            existing_apu.irange = None
                                            existing_apu.connection = None
                                        else:
                                            items_list.append(APU(resource, channel_name, mode, force_value, vrange, irange, connection))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_apu = next((apu for apu in items_list if apu.channel == channel), None)
                                    if existing_apu:
                                        existing_apu.mode = mode
                                        existing_apu.force_value = None
                                        existing_apu.vrange = None
                                        existing_apu.irange = None
                                        existing_apu.connection = None
                                    else:
                                        items_list.append(APU(resource, channel, mode, force_value, vrange, irange, connection))
                if i <= line_number and "apu32mi" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "APU32"
                        mode = "MI"
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_apu = next((apu for apu in items_list if apu.channel == channel_name), None)
                                        if existing_apu:
                                            existing_apu.mode = mode
                                            existing_apu.force_value = None
                                            existing_apu.vrange = None
                                            existing_apu.irange = None
                                            existing_apu.connection = None
                                        else:
                                            items_list.append(APU(resource, channel_name, mode, force_value, vrange, irange, connection))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_apu = next((apu for apu in items_list if apu.channel == channel), None)
                                    if existing_apu:
                                        existing_apu.mode = mode
                                        existing_apu.force_value = None
                                        existing_apu.vrange = None
                                        existing_apu.irange = None
                                        existing_apu.connection = None
                                    else:
                                        items_list.append(APU(resource, channel, mode, force_value, vrange, irange, connection))
    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

    return items_list

def spu2112_parse(file_name, line_number, lookup_table_file):
    items_list = []

    # Load the lookup table from the file
    with open(lookup_table_file, 'r') as f:
        lookup_table = {}
        for line in f:
            columns = line.strip().split()
            if len(columns) > 1:  # Check if the line has more than one column
                group_name = columns[0]
                channel_names = columns[1:]
                lookup_table[group_name] = channel_names
            else:
                channel_name = columns[0]
                channel_number = None  # You can add the channel number if needed
                lookup_table[channel_name] = [channel_name]  # Map individual channel name to itself

    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i <= line_number and "spu2112set" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        # Extract the values after the channels
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "SPU2112"
                        mode = values[0]
                        force_value = values[1]
                        vrange = values[2]
                        irange = values[3]
                        connection = values[4]
                        output = values[5]
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_spu = next((spu for spu in items_list if spu.channel == channel_name), None)
                                        if existing_spu:
                                            existing_spu.mode = mode
                                            existing_spu.force_value = force_value
                                            existing_spu.vrange = vrange
                                            existing_spu.irange = irange
                                            existing_spu.connection = connection
                                            existing_spu.output = output
                                        else:
                                            items_list.append(SPU(resource, channel_name, mode, force_value, vrange, irange, connection, output))
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_spu = next((spu for spu in items_list if spu.channel == channel), None)
                                    if existing_spu:
                                        existing_spu.mode = mode
                                        existing_spu.force_value = force_value
                                        existing_spu.vrange = vrange
                                        existing_spu.irange = irange
                                        existing_spu.connection = connection
                                        existing_spu.output = output
                                    else:
                                        items_list.append(SPU(resource, channel, mode, force_value, vrange, irange, connection, output))
                if i <= line_number and "spu2112mv" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "SPU2112"
                        mode = "MV"
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_spu = next((spu for spu in items_list if spu.channel == channel_name), None)
                                        if existing_spu:
                                            existing_spu.mode = mode
                                            existing_spu.force_value = None
                                            existing_spu.vrange = None
                                            existing_spu.irange = None
                                            existing_spu.connection = None
                                            existing_spu.output = None
                                        else:
                                            items_list.append(SPU(resource, channel_name, mode, force_value, vrange, irange, connection, output))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_spu = next((spu for spu in items_list if spu.channel == channel), None)
                                    if existing_spu:
                                        existing_spu.mode = mode
                                        existing_spu.force_value = None
                                        existing_spu.vrange = None
                                        existing_spu.irange = None
                                        existing_spu.connection = None
                                        existing_spu.output = None
                                    else:
                                        items_list.append(SPU(resource, channel, mode, force_value, vrange, irange, connection, output))
                if i <= line_number and "spu2112mi" in line:
                    match = re.search(r'"([^"]+)"', line)
                    if match:
                        channels = match.group(1).split(',')
                        values = re.findall(r'([a-zA-Z0-9_.+-]+)', line[match.end():])
                        resource = "SPU2112"
                        mode = "MI"
                        for channel in channels:
                            channel = channel.strip()
                            if channel in lookup_table:
                                if len(lookup_table[channel]) > 1:  # Check if it's a group name
                                    # Add or update individual channel names
                                    for channel_name in lookup_table[channel]:
                                        channel_name = check_aliases(channel_name, lookup_table_file, items_list) #check for aliases
                                        existing_spu = next((spu for spu in items_list if spu.channel == channel_name), None)
                                        if existing_spu:
                                            existing_spu.mode = mode
                                            existing_spu.force_value = None
                                            existing_spu.vrange = None
                                            existing_spu.irange = None
                                            existing_spu.connection = None
                                            existing_spu.output = None
                                        else:
                                            items_list.append(SPU(resource, channel_name, mode, force_value, vrange, irange, connection, output))                                       
                                else:
                                    # Add or update individual channel name
                                    channel = check_aliases(channel, lookup_table_file, items_list)
                                    existing_spu = next((spu for spu in items_list if spu.channel == channel), None)
                                    if existing_spu:
                                        existing_spu.mode = mode
                                        existing_spu.force_value = None
                                        existing_spu.vrange = None
                                        existing_spu.irange = None
                                        existing_spu.connection = None
                                        existing_spu.output = None
                                    else:
                                        items_list.append(SPU(resource, channel, mode, force_value, vrange, irange, connection, output))
    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")

    return items_list               
                
def update_channels(items_list, lookup_table_file, underscore_enable, sitenb):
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
            if item.resource == "UPD64":
                new_channel_nb = int(lookup_table[item.channel])
                if 0 <= new_channel_nb <= 63:
                    item.channel = f"UPD64_2_FH{new_channel_nb}"
                elif 64 <= new_channel_nb <= 127:
                    item.channel = f"UPD64_9_FH{new_channel_nb}"
                elif 128 <= new_channel_nb <= 191:
                    item.channel = f"UPD64_10_FH{new_channel_nb}"
            if item.resource == "HSD32":
                new_channel_nb = int(lookup_table[item.channel])
                if 0 <= new_channel_nb <= 31:
                    item.channel = f"HSD32_0_IO{new_channel_nb}"
            if item.resource == "CBU" and underscore_enable == 0:
                new_channel_nb = int(lookup_table[item.channel])
                if 0 <= new_channel_nb <= 64:
                    item.channel = f"SIU/UCU_7_CB{new_channel_nb}" 
            if item.resource == "CBU" and underscore_enable == 1:
                item.channel = remove_after_underscore(item.channel) + "_" + str(sitenb)
            if item.resource == "SPMB":
                new_channel_nb = int(lookup_table[item.channel])
                item.channel = f"SPMB_6_FMUX{new_channel_nb}"
                item.subchannel = f"SPMB_6_FMUX{new_channel_nb}_{item.subchannel}"
            if item.resource == "APU32":
                new_channel_nb = int(lookup_table[item.channel])
                if 0 <= new_channel_nb <= 31:
                    item.channel = f"APU32_4_FH{new_channel_nb}"
            if item.resource == "SPU2112":
                new_channel_nb = int(lookup_table[item.channel])
                if 4 <= new_channel_nb <= 7:
                    if item.output is not None:
                        if "OUTA" in item.output:
                            item.channel = f"SPU2112_8_FH{new_channel_nb}A"
                        elif "OUTB" in item.output:
                            item.channel = f"SPU2112_8_FH{new_channel_nb}B"
                    else:
                        item.channel = f"SPU2112_8_FH{new_channel_nb}A"     #not sure how to handle for spu2112mv since it doesn't have OUT                    
        elif item.resource == "ExtCbit" and underscore_enable == 1:
                item.channel = remove_after_underscore(item.channel) + "_" + str(sitenb)
