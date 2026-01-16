import xml.etree.ElementTree as ET
import os

def create_lookup_table2(input_file, output_path):
    # Parse the input file to extract the pin information
    tree = ET.parse(input_file)
    root = tree.getroot()
    pins = {}
    for pin in root.findall('.//Pin'):
        name = pin.find('Name').text
        resource_ids = [int(i.text) for i in pin.find('ResourceIDs').findall('ResourceID')]
        non_negative_ids = [i for i in resource_ids if i >= 0]
        if non_negative_ids:
            pins[name] = non_negative_ids[0]
        else:
            pins[name] = None

    # Parse the input file again to extract the group information
    groups = {}
    for group in root.findall('.//Group'):
        name = group.find('Name').text
        item_ids = [int(i.text) for i in group.find('ItemIDs').findall('ItemID')]
        groups[name] = item_ids

    # Create the lookup table
    lookup_table = {}
    for pin, resource_id in pins.items():
        if resource_id is not None:
            lookup_table[pin] = [resource_id]

    for group, item_ids in groups.items():
        resource_ids = []
        for item_id in item_ids:
            for pin, resource_id in pins.items():
                if resource_id is not None:
                    position = int(root.find('.//Pin[Name="{}"]'.format(pin)).find('Position').text)
                    if position == item_id:
                        resource_ids.append(resource_id)
        lookup_table[group] = resource_ids

    # Write the lookup table to a file
    output_file = os.path.join(output_path, 'lookup_table.txt')
    with open(output_file, 'w') as f:
        for name, resource_ids in lookup_table.items():
            f.write('{} {}\n'.format(name, ' '.join(map(str, resource_ids))))

def create_lookup_table(input_file, output_path):
    # Parse the input file to extract the pin information
    tree = ET.parse(input_file)
    root = tree.getroot()
    pins = {}
    for pin in root.findall('.//Pin'):
        name = pin.find('Name').text
        resource_ids = [int(i.text) for i in pin.find('ResourceIDs').findall('ResourceID')]
        non_negative_ids = [i for i in resource_ids if i >= 0]
        if non_negative_ids:
            pins[name] = non_negative_ids[0]
        else:
            pins[name] = None

    # Parse the input file again to extract the group information
    groups = {}
    for group in root.findall('.//Group'):
        name = group.find('Name').text
        item_ids = [int(i.text) for i in group.find('ItemIDs').findall('ItemID')]
        pin_names = []
        for item_id in item_ids:
            for pin in root.findall('.//Pin'):
                position = int(pin.find('Position').text)
                if position == item_id:
                    pin_names.append(pin.find('Name').text)
        groups[name] = pin_names

    # Create the lookup table
    lookup_table = {}
    for pin, resource_id in pins.items():
        if resource_id is not None:
            lookup_table[pin] = [resource_id]

    for group, pin_names in groups.items():
        lookup_table[group] = pin_names

    # Post-processing step to remove aliases
    alias_map = {}
    for name, values in lookup_table.items():
        if len(values) == 1 and values[0] in lookup_table:
            alias_map[name] = lookup_table[values[0]]
        else:
            alias_map[name] = values

    # Write the lookup table to a file
    output_file = os.path.join(output_path, 'lookup_table.txt')
    with open(output_file, 'w') as f:
        for name, values in alias_map.items():
            f.write('{} {}\n'.format(name, ' '.join(map(str, values))))
# Example usage:
#create_lookup_table('EB613968.pmf', '/path/to/output/directory')